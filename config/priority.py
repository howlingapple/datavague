#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
配置优先级解析器

实现配置优先级体系：
运行时传参 > 环境变量 > local.yaml > agent文件 > default.yaml > 硬编码默认
"""

import os
import sys
from pathlib import Path
from typing import Any, Dict, Optional

from .loader import load_config
from .schemas import AgentEntry

# Add parent directory to path for importing AgentConfig
sys.path.insert(0, str(Path(__file__).parent.parent))
from agent_runtime.agent import AgentConfig


class ConfigPriorityResolver:
    """
    配置优先级解析器

    实现：运行时 > 环境变量 > local.yaml > agent文件 > default.yaml > 硬编码
    """

    # 配置优先级（从高到低）
    PRIORITY_ORDER = [
        "runtime_args",      # 运行时参数
        "environment",       # 环境变量
        "local_file",        # local.yaml
        "agent_files",       # agents/*.yaml
        "default_file",      # default.yaml
        "hardcoded",         # 硬编码默认
    ]

    def __init__(self):
        self._cache: Dict[str, AgentConfig] = {}

    def resolve_agent_config(
        self,
        agent_id: str,
        config_path: str = None,
        runtime_overrides: Optional[Dict[str, Any]] = None,
    ) -> AgentConfig:
        """
        按优先级解析 agent 配置

        Args:
            agent_id: Agent 标识符
            config_path: 配置文件路径（可选）
            runtime_overrides: 运行时参数覆盖（最高优先级）

        Returns:
            AgentConfig 实例
        """
        # Level 0 & 1: 从配置加载器获取基础配置
        app_config = load_config(config_path)
        agent_entry = app_config.agents.get_agent(agent_id)

        if agent_entry is None:
            # 创建默认 entry
            agent_entry = self._create_default_entry(agent_id)

        # Level 2: Agent 独立文件（已在 load_config 中合并）

        # Level 3: local.yaml（已在 load_config 中合并）

        # Level 4: 环境变量覆盖
        agent_entry = self._apply_env_overrides(agent_entry)

        # 转换为 AgentConfig
        config = AgentConfig.from_agent_entry(agent_entry)

        # Level 5: 运行时参数覆盖（最高优先级）
        if runtime_overrides:
            config = self._apply_runtime_overrides(config, runtime_overrides)

        return config

    def _apply_env_overrides(self, entry: AgentEntry) -> AgentEntry:
        """
        应用环境变量覆盖

        环境变量命名规范: DATAVAGUE_AGENT_<AGENT_ID>_<FIELD>
        例如: DATAVAGUE_AGENT_DETECTOR_TEMPERATURE=0.5
        """
        prefix = f"DATAVAGUE_AGENT_{entry.id.upper()}_"

        # Temperature override
        temp_env = os.getenv(f"{prefix}TEMPERATURE")
        if temp_env is not None:
            try:
                entry.temperature = float(temp_env)
                print(f"[ConfigPriority] Applied env override: {prefix}TEMPERATURE = {temp_env}")
            except ValueError:
                print(f"[ConfigPriority] Warning: Invalid temperature value in env: {temp_env}")

        # Model override
        model_env = os.getenv(f"{prefix}MODEL")
        if model_env is not None:
            entry.model = model_env
            print(f"[ConfigPriority] Applied env override: {prefix}MODEL = {model_env}")

        # Max tokens override
        max_tokens_env = os.getenv(f"{prefix}MAX_TOKENS")
        if max_tokens_env is not None:
            try:
                entry.max_tokens = int(max_tokens_env)
                print(f"[ConfigPriority] Applied env override: {prefix}MAX_TOKENS = {max_tokens_env}")
            except ValueError:
                print(f"[ConfigPriority] Warning: Invalid max_tokens value in env: {max_tokens_env}")

        # Enable/disable features
        enable_tools_env = os.getenv(f"{prefix}ENABLE_TOOLS")
        if enable_tools_env is not None:
            entry.enable_tools = enable_tools_env.lower() in ("true", "1", "yes")
            print(f"[ConfigPriority] Applied env override: {prefix}ENABLE_TOOLS = {enable_tools_env}")

        enable_memory_env = os.getenv(f"{prefix}ENABLE_MEMORY")
        if enable_memory_env is not None:
            entry.enable_memory = enable_memory_env.lower() in ("true", "1", "yes")
            print(f"[ConfigPriority] Applied env override: {prefix}ENABLE_MEMORY = {enable_memory_env}")

        return entry

    def _apply_runtime_overrides(
        self,
        config: AgentConfig,
        overrides: Dict[str, Any]
    ) -> AgentConfig:
        """应用运行时参数覆盖（最高优先级）"""
        for key, value in overrides.items():
            if hasattr(config, key) and not key.startswith('_'):
                setattr(config, key, value)
                print(f"[ConfigPriority] Applied runtime override: {key} = {value}")
            else:
                print(f"[ConfigPriority] Warning: Unknown config field '{key}'")
        return config

    @staticmethod
    def _create_default_entry(agent_id: str) -> AgentEntry:
        """创建默认 AgentEntry"""
        return AgentEntry(
            id=agent_id,
            name=f"Agent {agent_id}",
            identity="You are a helpful assistant",
        )


# 全局解析器实例
_priority_resolver = ConfigPriorityResolver()


def resolve_agent_config(
    agent_id: str,
    config_path: str = None,
    runtime_overrides: Optional[Dict[str, Any]] = None,
) -> AgentConfig:
    """便捷函数：解析 agent 配置"""
    return _priority_resolver.resolve_agent_config(agent_id, config_path, runtime_overrides)
