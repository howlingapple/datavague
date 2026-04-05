#!/usr/bin/env python3
"""
桥接层 (Bridge Layer)

负责 Gateway 层与 Agent Dispatcher 层之间的桥接。
"""

from .gateway_agent import GatewayAgentBridge

__all__ = ["GatewayAgentBridge"]
