#!/usr/bin/env python3
"""
工具模块

参考 OpenClaw 设计，实现工具的注册、创建和执行
"""

from .base import BaseTool, ToolDefinition, ToolParameter, ToolParameterType, ToolResult, ToolContext
from .factory import ToolFactory, ToolFactoryRegistry
from .registry import ToolRegistry, get_tool_registry
from .executor import ToolExecutor, ToolCall, ToolCallResult

__all__ = [
    # 基础类型
    "BaseTool",
    "ToolDefinition",
    "ToolParameter",
    "ToolParameterType",
    "ToolResult",
    "ToolContext",
    # 工厂
    "ToolFactory",
    "ToolFactoryRegistry",
    # 注册表
    "ToolRegistry",
    "get_tool_registry",
    # 执行器
    "ToolExecutor",
    "ToolCall",
    "ToolCallResult",
]
