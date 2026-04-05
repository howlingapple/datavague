#!/usr/bin/env python3
"""
模型预加载器 / 工厂

按配置名称自动创建对应的模型后端实例。
支持本地模型（LocalModelBackend）和在线 API 模型（APIModelBackend）。
"""

import asyncio
import sys
from pathlib import Path
from typing import Optional, Dict, Any, List
from dataclasses import dataclass

sys.path.insert(0, str(Path(__file__).parent.parent))

from model.backends.base import ModelBackend


@dataclass
class ModelLoadResult:
    """模型加载结果"""
    success: bool
    model_manager: Optional[ModelBackend] = None
    error: Optional[str] = None


class ModelPreloader:
    """
    模型预加载器 / 工厂

    职责:
    1. 根据配置 provider 自动创建对应后端（LocalModelBackend 或 APIModelBackend）
    2. 对本地模型使用 Promise 缓存模式防止并发重复加载
    3. 多 Agent 共享同一本地模型实例
    """

    _load_promise: Optional[asyncio.Future] = None
    _loaded_result: Optional[ModelLoadResult] = None
    _has_logged_error = False

    _model_cache: Dict[str, ModelBackend] = {}
    _model_cache_lock = False

    @classmethod
    def should_eager_load(cls) -> bool:
        """检查是否应该预加载"""
        try:
            from config.loader import load_config
            config = load_config()
            if config.models and config.models.preload:
                return config.models.preload.get("enabled", True)
            return True
        except Exception as e:
            print(f"[ModelPreloader] should_eager_load 错误: {e}")
            return True

    @classmethod
    def get_preload_models(cls) -> List[str]:
        """获取需要预加载的模型 name 列表"""
        try:
            from config.loader import load_config
            config = load_config()
            if config.models and config.models.preload:
                return config.models.preload.get("models", [])
        except Exception as e:
            print(f"[ModelPreloader] get_preload_models 错误: {e}")
        return []

    @classmethod
    async def preload(cls, force: bool = False) -> ModelLoadResult:
        if force:
            cls._load_promise = None
            cls._loaded_result = None

        if cls._loaded_result is not None:
            return cls._loaded_result

        if cls._load_promise is not None:
            return await cls._load_promise

        cls._load_promise = asyncio.Future()

        try:
            result = await cls._do_load()
            cls._loaded_result = result
            cls._load_promise.set_result(result)
            return result

        except Exception as e:
            error_msg = f"模型预加载失败: {e}"
            if not cls._has_logged_error:
                cls._has_logged_error = True
                print(f"[ModelPreloader] {error_msg}")

            cls._load_promise = None
            result = ModelLoadResult(success=False, error=error_msg)
            return result

    @classmethod
    async def _do_load(cls) -> ModelLoadResult:
        if not cls.should_eager_load():
            print("[ModelPreloader] 跳过预加载 (preload.enabled=false)")
            return ModelLoadResult(success=True)

        try:
            from config.loader import load_config
            config = load_config()
            preload_model_names = cls.get_preload_models()

            if not preload_model_names:
                print("[ModelPreloader] 未配置预加载模型列表，跳过预加载")
                return ModelLoadResult(success=True)

            loaded_count = 0
            failed_models = []

            for model_name in preload_model_names:
                try:
                    backend = cls.get_or_load_model(model_name)
                    if backend:
                        loaded_count += 1
                except Exception as e:
                    print(f"[ModelPreloader] 模型 '{model_name}' 预加载失败: {e}")
                    failed_models.append(model_name)

            if failed_models:
                return ModelLoadResult(
                    success=loaded_count > 0,
                    error=f"部分模型加载失败: {', '.join(failed_models)}"
                )

            print(f"[ModelPreloader] 所有模型预加载完成 (共 {loaded_count} 个)")
            return ModelLoadResult(success=True)

        except Exception as e:
            raise e

    @classmethod
    def get_model_manager(cls) -> Optional[ModelBackend]:
        """获取已加载的后端（向后兼容）"""
        if cls._loaded_result and cls._loaded_result.success:
            return cls._loaded_result.model_manager
        return None

    @classmethod
    def is_loaded(cls) -> bool:
        return cls._loaded_result is not None and cls._loaded_result.success

    @classmethod
    def get_or_load_model(cls, model_name: str) -> ModelBackend:
        """
        工厂方法：根据配置名称获取或创建对应的后端实例

        Args:
            model_name: 配置中 models.list[].name

        Returns:
            ModelBackend 实例
        """
        from config.loader import load_config
        config = load_config()
        model_info = config.get_model_info(model_name)

        if not model_info:
            raise RuntimeError(f"模型 '{model_name}' 在配置中未找到")

        # API 模型：每次新建实例（无状态，无需缓存）
        if model_info.provider == "api":
            from model.backends.api import APIModelBackend

            api_key = model_info.api_key
            if api_key.startswith("${") and api_key.endswith("}"):
                env_var = api_key[2:-1]
                import os
                api_key = os.getenv(env_var, api_key)

            print(f"[ModelPreloader] 创建 API 后端: {model_name} ({model_info.api_model_id})")
            return APIModelBackend(
                base_url=model_info.api_base_url,
                api_key=api_key,
                model_id=model_info.api_model_id,
                enable_thinking=getattr(model_info, 'enable_thinking', False),
            )

        # 本地模型：走全局缓存
        model_path = model_info.path
        model_device = model_info.device

        if model_path in cls._model_cache:
            print(f"[ModelPreloader] 使用全局缓存模型: {model_name}")
            return cls._model_cache[model_path]

        if cls._model_cache_lock:
            print(f"[ModelPreloader] 等待模型加载: {model_name}")
            import time
            while cls._model_cache_lock and model_path not in cls._model_cache:
                time.sleep(0.1)
            cached = cls._model_cache.get(model_path)
            if cached:
                return cached

        cls._model_cache_lock = True
        try:
            print(f"[ModelPreloader] 全局加载本地模型: {model_name} ({model_path}, 设备: {model_device})")
            from model.manager import LocalModelBackend
            model_manager = LocalModelBackend()
            model_manager.load(model_path, device=model_device)
            cls._model_cache[model_path] = model_manager
            print(f"[ModelPreloader] 本地模型已加入全局缓存")
            return model_manager
        finally:
            cls._model_cache_lock = False

    @classmethod
    def get_cached_model(cls, model_path: str) -> Optional[ModelBackend]:
        """获取已缓存的模型（不触发加载）"""
        return cls._model_cache.get(model_path)

    @classmethod
    def reset_cache(cls):
        """重置缓存（测试用）"""
        cls._load_promise = None
        cls._loaded_result = None
        cls._has_logged_error = False
        cls._model_cache.clear()
        cls._model_cache_lock = False
