#!/usr/bin/env python3
"""
Agent Dispatcher - LangGraph 版本

基于 LangGraph 的 Agent 编排层
"""

# 注册中心
from .registry import AgentRegistry, AgentInfo, AgentStatus

# Session 管理
from .session import SessionManager, SessionEntry

# 通道
from .channels import MessageChannel, ChannelRouter, DeliveryPlan

# LangGraph Handlers (新版)
from .graph_handlers import (
    GraphAgentHandlers,
    AgentGraphOrchestrator,
    AgentRequest,
    AgentIdentity,
    ErrorCodes,
    error_shape,
)

# 统一状态模型
from .models import WorkflowState, DeIdentificationState

# 兼容旧版导入
AgentHandlers = GraphAgentHandlers

# PII 处理流水线
from .pii_pipeline import (
    build_pii_pipeline,
    process_pii,
    stream_pii,
    get_session_status,
    get_session_history,
    resume_session,
    route_after_validate_detect,
    route_after_validate_transform,
)

# 工作流构建器
from .graph_builder import GraphBuilder, build_workflow

__all__ = [
    # 注册中心
    "AgentRegistry",
    "AgentInfo",
    "AgentStatus",

    # Session
    "SessionManager",
    "SessionEntry",

    # 通道
    "MessageChannel",
    "ChannelRouter",
    "DeliveryPlan",

    # Handlers (LangGraph 版本)
    "GraphAgentHandlers",
    "AgentHandlers",
    "AgentGraphOrchestrator",
    "AgentRequest",
    "AgentIdentity",
    "ErrorCodes",
    "error_shape",

    # 状态模型
    "WorkflowState",
    "DeIdentificationState",

    # PII 处理流水线
    "build_pii_pipeline",
    "process_pii",
    "stream_pii",
    "get_session_status",
    "get_session_history",
    "resume_session",
    "route_after_validate_detect",
    "route_after_validate_transform",

    # 工作流构建器
    "GraphBuilder",
    "build_workflow",
]
