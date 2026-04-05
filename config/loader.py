#!/usr/bin/env python3
"""
配置加载器

统一加载配置文件，支持优先级：
1. 环境变量 CONFIG_PATH
2. ./config/local.yaml (本地覆盖)
3. ./config/default.yaml (默认配置)
"""

import os
import yaml
from pathlib import Path
from typing import Dict, Any, Optional

from .schemas import AppConfig
from .parser import parse_config


def load_config(config_path: str = None) -> AppConfig:
    """
    加载配置文件，返回结构化 AppConfig 对象

    支持从多个源加载配置：
    1. 主配置文件（default.yaml 或指定的 config_path）
    2. agents/ 目录下的独立 agent 配置文件

    Args:
        config_path: 指定配置文件路径，如果为None则按优先级查找

    Returns:
        AppConfig 结构化配置对象

    Raises:
        FileNotFoundError: 找不到配置文件
    """
    # 1. 加载主配置
    config_dict = _load_raw_config_dict(config_path)

    # 2. 确定 agents 目录（与主配置文件同目录下的 agents/ 子目录）
    main_config_path = _resolve_main_config_path(config_path)
    agents_dir = main_config_path.parent / "agents" if main_config_path else Path("./config/agents")

    # 3. 从 agents/ 目录加载独立 agent 配置
    agent_configs = _load_agent_files(agents_dir)

    # 4. 合并配置（agents/ 目录的配置优先，因为排在后面）
    if agent_configs:
        if "agents" not in config_dict:
            config_dict["agents"] = {}
        if "list" not in config_dict["agents"]:
            config_dict["agents"]["list"] = []

        # 将独立 agent 配置添加到列表末尾（后加载的覆盖先加载的）
        config_dict["agents"]["list"].extend(agent_configs)

    return parse_config(config_dict)


def _resolve_main_config_path(config_path: str = None) -> Optional[Path]:
    """
    解析最终使用的主配置文件路径

    Args:
        config_path: 用户指定的配置文件路径

    Returns:
        实际使用的主配置文件 Path，如果找不到则返回 None
    """
    if config_path:
        path = Path(config_path)
        if path.exists():
            return path
        return None

    for path in [
        os.getenv("CONFIG_PATH"),
        "./config/local.yaml",
        "./config/default.yaml",
    ]:
        if path and Path(path).exists():
            return Path(path)

    return None


def _load_raw_config_dict(config_path: str = None) -> Dict[str, Any]:
    """
    加载原始配置字典（YAML 解析后）
    
    Args:
        config_path: 指定配置文件路径
        
    Returns:
        配置字典
    """
    if config_path:
        path = Path(config_path)
        if path.exists():
            with open(path, 'r', encoding='utf-8') as f:
                return yaml.safe_load(f) or {}
        raise FileNotFoundError(f"Config file not found: {config_path}")
    
    # 按优先级查找配置
    for path in [
        os.getenv("CONFIG_PATH"),
        "./config/local.yaml",      # 本地覆盖
        "./config/default.yaml",    # 默认配置
    ]:
        if path and Path(path).exists():
            with open(path, 'r', encoding='utf-8') as f:
                return yaml.safe_load(f) or {}
    
    # 返回空字典（将使用默认配置）
    return {}


def load_raw_config(config_path: str = None) -> Dict[str, Any]:
    """
    加载原始配置字典（向后兼容）

    Returns:
        配置字典
    """
    return _load_raw_config_dict(config_path)


def _load_agent_files(agents_dir: Path) -> list:
    """
    从 agents/ 目录加载独立的 agent 配置文件

    Args:
        agents_dir: agent 配置文件所在目录

    Returns:
        agent 配置字典列表
    """
    agents = []

    if not agents_dir.exists():
        return agents

    for yaml_file in sorted(agents_dir.glob("*.yaml")):
        try:
            with open(yaml_file, 'r', encoding='utf-8') as f:
                data = yaml.safe_load(f)

            if data and 'agent' in data:
                agent_data = data['agent']
                if agent_data.get('id'):
                    agents.append(agent_data)
                    print(f"[ConfigLoader] Loaded agent config: {agent_data['id']} from {yaml_file.name}")

        except Exception as e:
            print(f"[ConfigLoader] Warning: Failed to load agent config from {yaml_file}: {e}")

    return agents


class Config:
    """
    兼容旧版的 Config 类
    支持通过点号访问配置项
    """
    
    def __init__(self, config_dict: Dict[str, Any]):
        self._config = config_dict
    
    def get(self, key: str, default=None):
        """获取配置项"""
        keys = key.split('.')
        value = self._config
        for k in keys:
            if isinstance(value, dict):
                value = value.get(k)
            else:
                return default
        return value if value is not None else default
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return self._config
