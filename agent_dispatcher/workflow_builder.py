#!/usr/bin/env python3
"""
工作流构建器兼容入口

旧 WorkflowBuilder / HandlerRegistry / 自定义 dataclass 已彻底移除。
统一使用 config.workflow_loader + graph_builder.GraphBuilder。
"""

from typing import Any, Optional

from config.workflow_loader import (
    WorkflowConfig,
    WorkflowNode,
    WorkflowEdge,
    load_workflow,
)

from .graph_builder import GraphBuilder


def build_workflow(
    workflow_name: Optional[str] = None,
    config: Optional[Any] = None,
    checkpointer: Optional[Any] = None,
    runtime_manager: Optional[Any] = None,
) -> Any:
    """
    便捷函数：按名称加载配置并构建编译后的 StateGraph。

    Args:
        workflow_name: 工作流名称（必填）。
        config: 旧版兼容参数（已忽略，保留签名）。
        checkpointer: 状态持久化存储（可选）。
        runtime_manager: 旧版兼容参数（已忽略，保留签名）。
    """
    if workflow_name is None:
        raise ValueError("workflow_name is required")
    wf_config = load_workflow(workflow_name)
    return GraphBuilder(wf_config).build(checkpointer=checkpointer)
