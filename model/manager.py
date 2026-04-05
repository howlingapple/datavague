#!/usr/bin/env python3
"""
本地模型后端 (LocalModelBackend)

封装 Qwen3.5-0.8B 等本地 Transformer 模型，实现统一的 ModelBackend 接口。
纯 CPU 环境，轻量级封装。
"""

import threading
import torch
from typing import Iterator, Optional, Dict, Any, List
from enum import Enum
from transformers import AutoModelForCausalLM, AutoTokenizer, TextIteratorStreamer
from threading import Thread

from model.backends.base import ModelBackend


class ModelState(Enum):
    """模型状态"""
    UNLOADED = "unloaded"
    LOADING = "loading"
    READY = "ready"


class LocalModelBackend(ModelBackend):
    """
    本地模型后端 - 单例模式
    负责 Qwen3.5-0.8B 等本地模型的加载、推理、卸载
    """
    _instance: Optional['LocalModelBackend'] = None
    _lock = threading.Lock()

    def __new__(cls) -> 'LocalModelBackend':
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if getattr(self, '_initialized', False):
            return

        self._initialized = True
        self._state = ModelState.UNLOADED
        self._model: Optional[AutoModelForCausalLM] = None
        self._tokenizer: Optional[AutoTokenizer] = None
        self._model_path: Optional[str] = None
        self._config: Dict[str, Any] = {}
        self._load_lock = threading.Lock()

    @property
    def state(self) -> ModelState:
        """获取当前状态"""
        return self._state

    @property
    def is_ready(self) -> bool:
        """模型是否已加载可用"""
        return self._state == ModelState.READY

    @property
    def model_name(self) -> str:
        """当前加载的模型名称"""
        return self._model_path or "unknown"

    def load(self, model_path: str, **kwargs) -> None:
        """
        加载模型

        Args:
            model_path: 模型本地路径
            **kwargs: 可选配置
                - max_length: 最大上下文长度 (默认2048)
                - device: 设备 (默认cpu)
        """
        if self._state == ModelState.READY:
            print(f"[LocalModelBackend] 模型已加载，路径: {self._model_path}")
            return

        if self._state == ModelState.LOADING:
            print("[LocalModelBackend] 模型正在加载中...")
            return

        with self._load_lock:
            if self._state == ModelState.READY:
                return

            self._state = ModelState.LOADING
            self._model_path = model_path
            self._config = {
                "max_length": kwargs.get("max_length", 2048),
                "device": kwargs.get("device", "cpu"),
            }

            try:
                print(f"[LocalModelBackend] 开始加载模型: {model_path}")

                device = self._config.get("device", "cpu")
                print(f"[LocalModelBackend] 使用设备: {device}")

                # 加载 tokenizer
                self._tokenizer = AutoTokenizer.from_pretrained(
                    model_path,
                    trust_remote_code=True
                )

                # 设置默认 chat_template 参数，关闭思考模式
                self._tokenizer.chat_template_kwargs = {"enable_thinking": False}
                print("[LocalModelBackend] 已关闭思考模式 (enable_thinking=False)")

                # 根据设备加载模型
                if device == "cpu":
                    print("[LocalModelBackend] 加载到 CPU...")
                    self._model = AutoModelForCausalLM.from_pretrained(
                        model_path,
                        trust_remote_code=True,
                        torch_dtype="auto",
                        device_map="cpu"
                    )
                elif device == "directml":
                    print("[LocalModelBackend] 加载到 DirectML (AMD GPU)...")
                    import torch_directml
                    self._model = AutoModelForCausalLM.from_pretrained(
                        model_path,
                        trust_remote_code=True,
                        dtype=torch.float16,
                    )
                    dml_device = torch_directml.device()
                    self._model = self._model.to(dml_device)
                    print(f"[LocalModelBackend] 模型已转移到: {dml_device}")
                else:
                    raise ValueError(f"不支持的设备类型: {device}")

                self._model.eval()
                self._state = ModelState.READY
                print(f"[LocalModelBackend] 模型加载完成，状态: {self._state.value}")

            except Exception as e:
                self._state = ModelState.UNLOADED
                raise RuntimeError(f"模型加载失败: {e}")

    def unload(self) -> None:
        """卸载模型，释放内存"""
        if self._state == ModelState.UNLOADED:
            return

        with self._load_lock:
            print("[LocalModelBackend] 正在卸载模型...")

            self._model = None
            self._tokenizer = None

            import gc
            gc.collect()

            self._state = ModelState.UNLOADED
            print("[LocalModelBackend] 模型已卸载")

    def _build_prompt(self, messages: List[Dict[str, str]]) -> str:
        """使用 tokenizer 的 apply_chat_template 构建 prompt"""
        text = self._tokenizer.apply_chat_template(
            messages,
            tokenize=False,
            add_generation_prompt=True,
        )
        return text

    def generate(
        self,
        messages: List[Dict[str, str]],
        max_new_tokens: int = 512,
        temperature: float = 0.7,
        top_p: float = 0.9,
        **kwargs
    ) -> str:
        if not self.is_ready:
            raise RuntimeError("模型未加载，请先调用 load()")

        prompt = self._build_prompt(messages)
        inputs = self._tokenizer(prompt, return_tensors="pt")
        inputs = {k: v.to(self._model.device) for k, v in inputs.items()}

        device = self._config.get("device", "cpu")

        with torch.no_grad():
            gen_kwargs = {
                **inputs,
                "max_new_tokens": max_new_tokens,
                "pad_token_id": self._tokenizer.eos_token_id,
            }

            if device == "directml":
                gen_kwargs["do_sample"] = False
            else:
                gen_kwargs["temperature"] = temperature
                gen_kwargs["top_p"] = top_p
                gen_kwargs["do_sample"] = True if temperature > 0 else False
                gen_kwargs["use_cache"] = True

            outputs = self._model.generate(**gen_kwargs, **kwargs)

        generated_ids = outputs[0][inputs['input_ids'].shape[1]:]
        response = self._tokenizer.decode(generated_ids, skip_special_tokens=True)
        return response

    def stream_generate(
        self,
        messages: List[Dict[str, str]],
        max_new_tokens: int = 512,
        temperature: float = 0.7,
        top_p: float = 0.9,
        **kwargs
    ) -> Iterator[str]:
        if not self.is_ready:
            raise RuntimeError("模型未加载，请先调用 load()")

        prompt = self._build_prompt(messages)
        inputs = self._tokenizer(prompt, return_tensors="pt")
        inputs = {k: v.to(self._model.device) for k, v in inputs.items()}

        streamer = TextIteratorStreamer(
            self._tokenizer,
            skip_prompt=True,
            skip_special_tokens=True
        )

        device = self._config.get("device", "cpu")

        generation_kwargs = {
            **inputs,
            "max_new_tokens": max_new_tokens,
            "pad_token_id": self._tokenizer.eos_token_id,
            "streamer": streamer,
        }

        if device == "directml":
            generation_kwargs["do_sample"] = False
        else:
            generation_kwargs["temperature"] = temperature
            generation_kwargs["top_p"] = top_p
            generation_kwargs["do_sample"] = True if temperature > 0 else False
            generation_kwargs["use_cache"] = True

        generation_kwargs.update(kwargs)

        thread = Thread(target=self._model.generate, kwargs=generation_kwargs)
        thread.start()

        for text in streamer:
            yield text

        thread.join()

    def memory_usage(self) -> Dict[str, float]:
        if not self.is_ready:
            return {"model_loaded": 0, "memory_mb": 0}

        param_size = sum(p.nelement() * p.element_size() for p in self._model.parameters())
        buffer_size = sum(b.nelement() * b.element_size() for b in self._model.buffers())
        total_size = (param_size + buffer_size) / 1024 / 1024

        return {
            "model_loaded": 1 if self.is_ready else 0,
            "memory_mb": round(total_size, 2)
        }

    def get_status(self) -> Dict[str, Any]:
        return {
            "state": self._state.value,
            "model_path": self._model_path,
            "config": self._config,
            "memory": self.memory_usage()
        }


# 向后兼容别名
ModelManager = LocalModelBackend


def get_model_manager() -> LocalModelBackend:
    """获取模型管理器实例（向后兼容）"""
    return LocalModelBackend()


if __name__ == "__main__":
    MODEL_PATH = r"F:\学习资料\qwen3.5\Qwen3.5-0.8B"
    backend = LocalModelBackend()
    backend.load(MODEL_PATH, device="cpu")
    print(f"\n状态: {backend.get_status()}")

    test_messages = [{"role": "user", "content": "你好，请介绍一下自己。"}]
    print("\n输入:", test_messages)
    print("输出: ", end="", flush=True)
    for chunk in backend.stream_generate(test_messages, max_new_tokens=100):
        print(chunk, end="", flush=True)
    print()
