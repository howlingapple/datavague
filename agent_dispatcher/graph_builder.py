#!/usr/bin/env python3
"""
统一图构建器（Unified Graph Builder）

参考 enterprise_langgraph 设计，完全基于原生 LangGraph API：
- 从 WorkflowConfig 动态构建 StateGraph
- 支持动态节点注册、条件边、Runtime[Context] 注入
- 彻底替代旧 WorkflowBuilder / ConfigurableWorkflowBuilder
"""

import importlib
from typing import Any, Callable, Dict, Optional
from pathlib import Path

from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import MemorySaver

from config.workflow_loader import WorkflowConfig, WorkflowNode, WorkflowEdge
from .runtime_context import AgentContext


class GraphBuilder:
    """统一图构建器"""

    def __init__(self, workflow_config: WorkflowConfig):
        self.config = workflow_config
        self.state_type = self._resolve_state_type(workflow_config.state_type)
        self.context_type = self._resolve_context_type(workflow_config.context_type)

    def build(self, checkpointer: Optional[Any] = None) -> Any:
        """
        编译工作流为 CompiledStateGraph。
        """
        workflow = StateGraph(self.state_type, context_schema=self.context_type)

        # 1. 注册节点
        for node in self.config.nodes:
            handler = self._load_handler(node)
            workflow.add_node(node.id, handler)

        # 2. 注册边
        for edge in self.config.edges:
            from_node = edge.from_node
            to_node = edge.to_node

            if edge.condition:
                condition_func = self._load_condition(edge.condition)
                if edge.targets:
                    workflow.add_conditional_edges(from_node, condition_func, path_map=edge.targets)
                else:
                    workflow.add_conditional_edges(from_node, condition_func)
            else:
                if from_node == "START":
                    workflow.set_entry_point(to_node)
                elif to_node == "END":
                    workflow.add_edge(from_node, END)
                else:
                    workflow.add_edge(from_node, to_node)

        # 3. 编译（默认带 MemorySaver checkpoint）
        compile_kwargs: Dict[str, Any] = {
            "checkpointer": checkpointer or MemorySaver(),
        }
        # 将 workflow 配置中的 compilation 选项合并到编译参数中
        # 支持 debug、interrupt_before、interrupt_after 等 LangGraph 原生参数
        if self.config.compilation:
            compile_kwargs.update(self.config.compilation)
            print(f"[GraphBuilder] compilation config: {self.config.compilation}")
        return workflow.compile(**compile_kwargs)



    def _load_handler(self, node: WorkflowNode) -> Callable:
        """加载节点 handler 函数。支持 'module.path:function_name' 格式。"""
        handler_name = node.handler or node.id
        if ":" in handler_name:
            return self._import_callable(handler_name)
        # fallback: 尝试从已知 modules 导入（后续可扩展）
        raise ValueError(f"不支持的 handler 格式: {handler_name}")

    def _load_condition(self, condition_name: str) -> Callable:
        """加载条件函数。"""
        if ":" in condition_name:
            return self._import_callable(condition_name)
        raise ValueError(f"不支持的条件函数格式: {condition_name}")

    @staticmethod
    def _import_callable(path: str) -> Callable:
        module_path, func_name = path.rsplit(":", 1)
        module = importlib.import_module(module_path)
        return getattr(module, func_name)

    def _resolve_state_type(self, state_type_name: str) -> type:
        if state_type_name == "DeIdentificationState":
            from .models import DeIdentificationState
            return DeIdentificationState
        if state_type_name == "WorkflowState":
            from .models import WorkflowState
            return WorkflowState
        raise ValueError(f"未知的 State 类型: {state_type_name}")

    def _resolve_context_type(self, context_type_name: str) -> type:
        if context_type_name == "AgentContext":
            from .runtime_context import AgentContext
            return AgentContext
        raise ValueError(f"未知的 Context 类型: {context_type_name}")


def build_workflow(workflow_name: str, checkpointer: Optional[Any] = None) -> Any:
    """便捷函数：按名称加载配置并构建图。"""
    from config.workflow_loader import load_workflow
    config = load_workflow(workflow_name)
    return GraphBuilder(config).build(checkpointer=checkpointer)
