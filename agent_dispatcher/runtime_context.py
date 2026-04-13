#!/usr/bin/env python3
"""
LangGraph Runtime Context 定义

用于原生 Runtime[Context] 注入，存放请求级、节点工作环境数据，不进入 State checkpoint。
"""

from dataclasses import dataclass, field
from typing import Dict, Any, Optional


@dataclass
class AgentContext:
    """
    LangGraph Runtime[Context] 的类型定义。
    通过 graph.invoke(..., context=AgentContext(...)) 传递。
    仅保留轻量身份和预留字段，不存放动态业务对象。
    """
    session_id: str = ""
    external_request_info: Dict[str, Any] = field(default_factory=dict)
