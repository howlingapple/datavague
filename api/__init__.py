#!/usr/bin/env python3
"""
API 入口层

提供 FastAPI 应用实例。
"""

from .server import create_app, get_app, app

__all__ = ["create_app", "get_app", "app"]
