#!/usr/bin/env python3
"""
统一的 Debug 工具

控制 debug 信息的输出级别和内容
"""

import os
from typing import Optional

# 从环境变量读取 debug 级别
# DEBUG_LEVEL: none, error, warn, info, debug
DEBUG_LEVEL = os.environ.get("DEBUG_LEVEL", "info").lower()

# 特定的 debug 开关
DEBUG_LANGGRAPH = os.environ.get("DEBUG_LANGGRAPH", "false").lower() == "true"
DEBUG_STATE_MACHINE = os.environ.get("DEBUG_STATE_MACHINE", "false").lower() == "true"
DEBUG_MODEL_PROMPT = os.environ.get("DEBUG_MODEL_PROMPT", "false").lower() == "true"
DEBUG_MODEL_RESPONSE = os.environ.get("DEBUG_MODEL_RESPONSE", "false").lower() == "true"

_LEVELS = {
    "none": 0,
    "error": 1,
    "warn": 2,
    "info": 3,
    "debug": 4,
}

_current_level = _LEVELS.get(DEBUG_LEVEL, 3)


def _should_log(level: str) -> bool:
    """检查是否应该输出该级别的日志"""
    return _LEVELS.get(level, 0) <= _current_level


def log_error(msg: str):
    """错误日志"""
    if _should_log("error"):
        print(f"[ERROR] {msg}")


def log_warn(msg: str):
    """警告日志"""
    if _should_log("warn"):
        print(f"[WARN] {msg}")


def log_info(msg: str):
    """信息日志"""
    if _should_log("info"):
        print(f"[INFO] {msg}")


def log_debug(msg: str):
    """调试日志"""
    if _should_log("debug"):
        print(f"[DEBUG] {msg}")


def log_state_machine(event: str, details: Optional[dict] = None):
    """
    状态机 debug 日志
    
    Args:
        event: 事件名称
        details: 详细信息字典
    """
    if DEBUG_STATE_MACHINE:
        if details:
            detail_str = ", ".join(f"{k}={v}" for k, v in details.items())
            print(f"[STATE] {event} | {detail_str}")
        else:
            print(f"[STATE] {event}")


def log_model_prompt(prompt: str, max_length: int = 200, full: bool = False):
    """
    模型调用 prompt 日志
    
    Args:
        prompt: 完整的 prompt
        max_length: 简略显示的最大长度
        full: 是否显示完整内容
    """
    if DEBUG_MODEL_PROMPT:
        if full:
            print(f"[PROMPT_FULL] {prompt}")
        else:
            preview = prompt[:max_length] + "..." if len(prompt) > max_length else prompt
            print(f"[PROMPT] {preview}")


def log_model_response(response: str, max_length: int = 200, full: bool = False):
    """
    模型响应日志
    
    Args:
        response: 完整的响应
        max_length: 简略显示的最大长度
        full: 是否显示完整内容
    """
    if DEBUG_MODEL_RESPONSE:
        if full:
            print(f"[RESPONSE_FULL] {response}")
        else:
            preview = response[:max_length] + "..." if len(response) > max_length else response
            print(f"[RESPONSE] {preview}")


def log_langgraph(msg: str):
    """LangGraph debug 日志"""
    if DEBUG_LANGGRAPH:
        print(f"[LANGGRAPH] {msg}")
