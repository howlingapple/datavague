#!/usr/bin/env python3
"""
工作流构建器

从 YAML 配置动态构建 LangGraph StateGraph
"""

import sys
import yaml
from pathlib import Path
from typing import Dict, Any, Optional, Callable, List
from dataclasses import dataclass, field

from langgraph.graph import StateGraph, END

sys.path.insert(0, str(Path(__file__).parent.parent))

from config import AppConfig, load_config


@dataclass
class NodeConfig:
    """节点配置"""
    id: str
    type: str  # entry | agent | process | exit
    handler: str  # 函数路径
    agent_id: Optional[str] = None
    description: str = ""
    on_error: Optional[str] = None


@dataclass
class EdgeConfig:
    """边配置"""
    from_: str
    to: str
    condition: Optional[str] = None


@dataclass
class WorkflowConfig:
    """工作流配置"""
    name: str
    description: str
    state_type: str
    entry_node: Optional[str] = None
    exit_node: Optional[str] = None
    nodes: List[NodeConfig] = field(default_factory=list)
    edges: List[EdgeConfig] = field(default_factory=list)


class HandlerRegistry:
    """Handler 注册表"""
    
    def __init__(self):
        self._handlers: Dict[str, Callable] = {}
        self._conditions: Dict[str, Callable] = {}
    
    def register(self, name: str, handler: Callable):
        """注册 Handler"""
        self._handlers[name] = handler
    
    def register_condition(self, name: str, condition: Callable):
        """注册条件函数"""
        self._conditions[name] = condition
    
    def get(self, name: str) -> Optional[Callable]:
        """获取 Handler"""
        # 尝试从已注册获取
        if name in self._handlers:
            return self._handlers[name]
        
        # 尝试动态导入
        if ":" in name:
            return self._import_handler(name)
        
        return None
    
    def get_condition(self, name: str) -> Optional[Callable]:
        """获取条件函数"""
        if name in self._conditions:
            return self._conditions[name]
        
        if ":" in name:
            return self._import_handler(name)
        
        return None
    
    def _import_handler(self, path: str) -> Optional[Callable]:
        """动态导入 Handler"""
        try:
            module_path, func_name = path.rsplit(":", 1)
            module = __import__(module_path, fromlist=[func_name])
            return getattr(module, func_name)
        except Exception as e:
            print(f"[HandlerRegistry] 导入失败 {path}: {e}")
            return None


class WorkflowBuilder:
    """工作流构建器"""
    
    def __init__(self, config: Optional[AppConfig] = None):
        self.config = config or load_config()
        self.handler_registry = HandlerRegistry()
        self._register_default_handlers()
    
    def _register_default_handlers(self):
        """注册默认 Handler"""
        # 从 pii_pipeline 导入
        from .pii_pipeline import (
            PIIPipelineNodes,
            route_after_validate_detect,
            route_after_validate_transform,
        )
        
        # 创建节点实例
        # 注意：这里需要 AgentRuntimeManager，在 build 时传入
        self._pipeline_nodes_class = PIIPipelineNodes
        self._default_conditions = {
            "route_after_validate_detect": route_after_validate_detect,
            "route_after_validate_transform": route_after_validate_transform,
        }
    
    def load_workflow_config(self, workflow_name: str) -> Optional[WorkflowConfig]:
        """加载工作流配置"""
        # 查找工作流文件
        dispatcher_config = self._load_dispatcher_config()
        workflows = dispatcher_config.get("dispatcher", {}).get("workflows", [])
        
        workflow_file = None
        for wf in workflows:
            if wf.get("name") == workflow_name and wf.get("enabled", True):
                workflow_file = wf.get("file")
                break
        
        if not workflow_file:
            return None
        
        # 加载 YAML
        # 支持两种路径格式: "pii.yaml" 或 "workflows/pii.yaml"
        workflow_filename = workflow_file.replace("workflows/", "").replace("workflows\\", "")
        config_path = Path(__file__).parent.parent / "config" / "workflows" / workflow_filename
        if not config_path.exists():
            return None
        
        with open(config_path, 'r', encoding='utf-8') as f:
            data = yaml.safe_load(f)
        
        return self._parse_workflow_config(data.get("workflow", {}))
    
    def _load_dispatcher_config(self) -> Dict:
        """加载调度器配置"""
        config_path = Path(__file__).parent.parent / "config" / "dispatcher.yaml"
        if not config_path.exists():
            return {}
        
        with open(config_path, 'r', encoding='utf-8') as f:
            return yaml.safe_load(f) or {}
    
    def _parse_workflow_config(self, data: Dict) -> WorkflowConfig:
        """解析工作流配置"""
        nodes = []
        for node_data in data.get("nodes", []):
            nodes.append(NodeConfig(
                id=node_data["id"],
                type=node_data["type"],
                handler=node_data["handler"],
                agent_id=node_data.get("agent_id"),
                description=node_data.get("description", ""),
                on_error=node_data.get("on_error"),
            ))
        
        edges = []
        for edge_data in data.get("edges", []):
            edges.append(EdgeConfig(
                from_=edge_data["from"],
                to=edge_data["to"],
                condition=edge_data.get("condition"),
            ))
        
        return WorkflowConfig(
            name=data["name"],
            description=data.get("description", ""),
            state_type=data["state_type"],
            entry_node=data.get("entry_node"),
            exit_node=data.get("exit_node"),
            nodes=nodes,
            edges=edges,
        )
    
    def build(
        self,
        workflow_name: Optional[str] = None,
        checkpointer = None,
        runtime_manager = None
    ) -> Any:
        """
        构建工作流
        
        Args:
            workflow_name: 工作流名称，默认使用 dispatcher.default_workflow
            checkpointer: 状态持久化
            runtime_manager: Agent Runtime 管理器
        
        Returns:
            编译后的 StateGraph
        """
        # 确定工作流名称
        if workflow_name is None:
            dispatcher_config = self._load_dispatcher_config()
            workflow_name = dispatcher_config.get("dispatcher", {}).get("default_workflow", "pii")
        
        # 加载配置
        workflow_config = self.load_workflow_config(workflow_name)
        if not workflow_config:
            raise ValueError(f"工作流未找到: {workflow_name}")
        
        print(f"[WorkflowBuilder] 构建工作流: {workflow_config.name}")
        
        # 获取 State 类型
        state_type = self._get_state_type(workflow_config.state_type)
        
        # 创建节点实例
        if runtime_manager is None:
            from .pii_pipeline import AgentRuntimeManager
            runtime_manager = AgentRuntimeManager(self.config)
        
        nodes_instance = self._pipeline_nodes_class(runtime_manager, self.config)
        
        # 注册节点 handlers
        for node_config in workflow_config.nodes:
            handler = getattr(nodes_instance, node_config.handler, None)
            if handler:
                self.handler_registry.register(node_config.handler, handler)
        
        # 注册条件函数
        for name, func in self._default_conditions.items():
            self.handler_registry.register_condition(name, func)
        
        # 构建图
        workflow = StateGraph(state_type)
        
        # 添加节点
        entry_point = None
        for node_config in workflow_config.nodes:
            handler = self.handler_registry.get(node_config.handler)
            if not handler:
                raise ValueError(f"Handler 未找到: {node_config.handler}")
            
            workflow.add_node(node_config.id, handler)
            
            # 记录入口点
            if node_config.type == "entry":
                entry_point = node_config.id
        
        # 收集条件边并按 from_ 聚合（LangGraph 中一个节点只能有一组条件边）
        conditional_edges = {}
        for edge_config in workflow_config.edges:
            if edge_config.condition:
                conditional_edges.setdefault(edge_config.from_, []).append(edge_config)
        
        # 添加普通边（非条件边）
        normal_edges = [e for e in workflow_config.edges if not e.condition]
        for edge_config in normal_edges:
            workflow.add_edge(edge_config.from_, edge_config.to)
        
        # 添加条件边
        for from_node, edges in conditional_edges.items():
            # 同一组条件边应使用同一个 condition 函数
            condition_name = edges[0].condition
            condition = self.handler_registry.get_condition(condition_name)
            if condition:
                # mapping: 条件函数返回值 -> 目标节点名
                mapping = {edge.to: edge.to for edge in edges}
                workflow.add_conditional_edges(from_node, condition, mapping)
            else:
                # fallback：直接连到第一个目标
                workflow.add_edge(from_node, edges[0].to)
        
        # 设置入口点（配置优先）
        if workflow_config.entry_node:
            workflow.set_entry_point(workflow_config.entry_node)
        elif entry_point:
            workflow.set_entry_point(entry_point)
        
        # 自动添加 exit 节点到 END 的边
        if workflow_config.exit_node:
            workflow.add_edge(workflow_config.exit_node, END)
        
        # 编译
        if checkpointer:
            return workflow.compile(checkpointer=checkpointer)
        return workflow.compile()
    
    def _get_state_type(self, state_type_name: str) -> type:
        """获取 State 类型"""
        if state_type_name == "DeIdentificationState":
            from .pii_pipeline import DeIdentificationState
            return DeIdentificationState
        # 可扩展其他类型
        raise ValueError(f"未知的 State 类型: {state_type_name}")


# ==================== 便捷函数 ====================

def build_workflow(
    workflow_name: Optional[str] = None,
    config: Optional[AppConfig] = None,
    checkpointer = None,
    runtime_manager = None
):
    """便捷函数：构建工作流"""
    builder = WorkflowBuilder(config)
    return builder.build(workflow_name, checkpointer, runtime_manager)
