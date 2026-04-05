#!/usr/bin/env python3
"""
网关接口层 (Gateway Interface Layer)

负责接收 HTTP/WebSocket 请求，进行初步处理后转发给 Agent 调度层。
参考 OpenClaw 网关设计，实现阶段式请求处理管道。
"""

from .server import GatewayServer, GatewayConfig
from .router import RequestRouter

__all__ = ["GatewayServer", "GatewayConfig", "RequestRouter"]
