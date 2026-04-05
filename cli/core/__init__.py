#!/usr/bin/env python3
"""
CLI 核心模块

提供与后端交互的客户端实现
支持动态导入，处理可选依赖
"""

from .runtime_client import RuntimeClient
from .history import HistoryManager

# BridgeClient 动态导入
# 如果 FastAPI 等依赖不可用，使用 Stub 实现
BridgeClient = None
try:
    from .bridge_client import BridgeClient
except ImportError as e:
    # 检查是否是 FastAPI 相关导入错误
    if "fastapi" in str(e).lower() or "starlette" in str(e).lower():
        from .bridge_client_stub import BridgeClient
    else:
        raise  # 其他导入错误继续抛出

__all__ = [
    "RuntimeClient",
    "BridgeClient",
    "HistoryManager",
]
