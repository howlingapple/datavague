#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
配置验证器

验证配置值的合法性
"""

from typing import Any, Dict, List


class ConfigValidator:
    """配置验证器"""

    def validate_agent_config(self, config: Dict[str, Any]) -> List[str]:
        """
        验证 agent 配置

        Args:
            config: 配置字典

        Returns:
            错误信息列表（空列表表示验证通过）
        """
        errors = []

        # Validate temperature
        if "temperature" in config:
            temp = config["temperature"]
            if not isinstance(temp, (int, float)):
                errors.append(f"temperature must be a number, got {type(temp).__name__}")
            elif not 0 <= temp <= 1:
                errors.append(f"temperature must be between 0 and 1, got {temp}")

        # Validate max_tokens
        if "max_tokens" in config:
            max_tokens = config["max_tokens"]
            if not isinstance(max_tokens, int):
                errors.append(f"max_tokens must be an integer, got {type(max_tokens).__name__}")
            elif max_tokens <= 0:
                errors.append(f"max_tokens must be positive, got {max_tokens}")
            elif max_tokens > 8192:
                errors.append(f"max_tokens exceeds maximum allowed value (8192), got {max_tokens}")

        # Validate top_p
        if "top_p" in config:
            top_p = config["top_p"]
            if not isinstance(top_p, (int, float)):
                errors.append(f"top_p must be a number, got {type(top_p).__name__}")
            elif not 0 <= top_p <= 1:
                errors.append(f"top_p must be between 0 and 1, got {top_p}")

        # Validate max_context_length
        if "max_context_length" in config:
            max_context = config["max_context_length"]
            if not isinstance(max_context, int):
                errors.append(f"max_context_length must be an integer, got {type(max_context).__name__}")
            elif max_context <= 0:
                errors.append(f"max_context_length must be positive, got {max_context}")

        # Validate max_history
        if "max_history" in config:
            max_history = config["max_history"]
            if not isinstance(max_history, int):
                errors.append(f"max_history must be an integer, got {type(max_history).__name__}")
            elif max_history < 0:
                errors.append(f"max_history must be non-negative, got {max_history}")

        # Validate agent_id
        if "agent_id" in config:
            agent_id = config["agent_id"]
            if not isinstance(agent_id, str):
                errors.append(f"agent_id must be a string, got {type(agent_id).__name__}")
            elif not agent_id.strip():
                errors.append("agent_id cannot be empty")

        # Validate identity
        if "identity" in config:
            identity = config["identity"]
            if not isinstance(identity, str):
                errors.append(f"identity must be a string, got {type(identity).__name__}")

        # Validate model
        if "model" in config:
            model = config["model"]
            if not isinstance(model, str):
                errors.append(f"model must be a string, got {type(model).__name__}")
            elif not model.strip():
                errors.append("model cannot be empty")

        # Validate skills_dirs
        if "skills_dirs" in config:
            skills_dirs = config["skills_dirs"]
            if not isinstance(skills_dirs, list):
                errors.append(f"skills_dirs must be a list, got {type(skills_dirs).__name__}")
            else:
                for i, path in enumerate(skills_dirs):
                    if not isinstance(path, str):
                        errors.append(f"skills_dirs[{i}] must be a string, got {type(path).__name__}")

        # Validate enable flags
        for flag in ["enable_tools", "enable_memory", "enable_skills"]:
            if flag in config:
                value = config[flag]
                if not isinstance(value, bool):
                    errors.append(f"{flag} must be a boolean, got {type(value).__name__}")

        return errors

    def validate_and_raise(self, config: Dict[str, Any]) -> None:
        """
        验证配置，如果有错误则抛出异常

        Args:
            config: 配置字典

        Raises:
            ValueError: 如果配置无效
        """
        errors = self.validate_agent_config(config)
        if errors:
            raise ValueError(f"Config validation failed:\n" + "\n".join(f"  - {e}" for e in errors))


# 全局验证器实例
_validator = ConfigValidator()


def validate_agent_config(config: Dict[str, Any]) -> List[str]:
    """便捷函数：验证 agent 配置"""
    return _validator.validate_agent_config(config)


def validate_and_raise(config: Dict[str, Any]) -> None:
    """便捷函数：验证配置并抛出异常"""
    return _validator.validate_and_raise(config)
