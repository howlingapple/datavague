#!/usr/bin/env python3
"""
Hooks 处理模块

处理 Webhook 请求，支持：
- wake: 唤醒 Agent
- agent: 调用 Agent 执行任务
"""

from .handler import HooksHandler
from .dedupe import DedupeCache

__all__ = ["HooksHandler", "DedupeCache"]
