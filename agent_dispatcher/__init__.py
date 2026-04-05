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
    AgentGraphState,
    AgentRequest,
    AgentIdentity,
    ErrorCodes,
    error_shape
)

# 兼容旧版导入
AgentHandlers = GraphAgentHandlers

# PII 处理流水线（新架构）
from .pii_pipeline import (
    build_pii_pipeline,
    process_pii,
    stream_pii,
    get_session_status,
    get_session_history,
    resume_session,
    DeIdentificationState,
    PIIPipelineNodes,
    AgentRuntimeManager,
    has_entities_condition,
    no_entities_condition,
)

# 工作流构建器
from .workflow_builder import (
    WorkflowBuilder,
    build_workflow,
    HandlerRegistry,
    WorkflowConfig,
    NodeConfig,
    EdgeConfig,
)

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
    "AgentHandlers",  # 兼容旧版
    "AgentGraphOrchestrator",
    "AgentGraphState",
    "AgentRequest",
    "AgentIdentity",
    "ErrorCodes",
    "error_shape",
    
    # PII 处理流水线
    "build_pii_pipeline",
    "process_pii",
    "stream_pii",
    "get_session_status",
    "get_session_history",
    "resume_session",
    "DeIdentificationState",
    "PIIPipelineNodes",
    "AgentRuntimeManager",
    "has_entities_condition",
    "no_entities_condition",
    
    # 工作流构建器
    "WorkflowBuilder",
    "build_workflow",
    "HandlerRegistry",
    "WorkflowConfig",
    "NodeConfig",
    "EdgeConfig",
]
