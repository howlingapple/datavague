#!/usr/bin/env python3
"""
Workflow 执行引擎（精简兼容层）

旧 ProcessNodeHandler / ConfigurableWorkflowBuilder 已彻底移除，
全部委托给 graph_builder.GraphBuilder。
"""

from typing import Any

from config.workflow_loader import WorkflowConfig


def build_workflow_from_config(config: WorkflowConfig) -> Any:
    """从配置构建工作流（委托给统一 GraphBuilder）"""
    from .graph_builder import GraphBuilder
    return GraphBuilder(config).build()
