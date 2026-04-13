#!/usr/bin/env python3
"""
Workflow 配置加载器

从 YAML 文件加载工作流配置
"""

import os
import yaml
from pathlib import Path
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field


@dataclass
class WorkflowNode:
    """工作流节点配置"""
    id: str
    type: str  # skill, process, entry, exit
    description: str = ""
    # skill 类型专用
    skill: Optional[str] = None
    output_key: Optional[str] = None
    input_map: Optional[Dict[str, str]] = None
    # 通用
    handler: Optional[str] = None
    on_error: Optional[str] = None
    condition: Optional[str] = None


@dataclass
class WorkflowEdge:
    """工作流边配置"""
    from_node: str
    to_node: Optional[str] = None
    condition: Optional[str] = None
    targets: Optional[List[str]] = None


@dataclass
class WorkflowConfig:
    """工作流配置"""
    name: str
    description: str
    state_type: str
    context_type: str
    nodes: List[WorkflowNode]
    edges: List[WorkflowEdge]
    entry_node: str = "input"
    exit_node: str = "output"
    compilation: Dict[str, Any] = field(default_factory=dict)


class WorkflowLoader:
    """工作流配置加载器"""
    
    def __init__(self, workflows_dir: str = None):
        if workflows_dir is None:
            # 默认在 config/workflows/ 目录
            self.workflows_dir = Path(__file__).parent / "workflows"
        else:
            self.workflows_dir = Path(workflows_dir)
    
    def load(self, workflow_name: str) -> WorkflowConfig:
        """
        加载指定名称的工作流配置
        
        Args:
            workflow_name: 工作流名称（不含扩展名）
            
        Returns:
            WorkflowConfig 对象
            
        Raises:
            FileNotFoundError: 找不到配置文件
            ValueError: 配置格式错误
        """
        config_path = self.workflows_dir / f"{workflow_name}.yaml"
        
        if not config_path.exists():
            raise FileNotFoundError(f"Workflow config not found: {config_path}")
        
        with open(config_path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f)
        
        return self._parse_config(data)
    
    def _parse_config(self, data: Dict[str, Any]) -> WorkflowConfig:
        """解析配置数据"""
        if "workflow" not in data:
            raise ValueError("Missing 'workflow' key in config")
        
        wf = data["workflow"]
        
        # 解析节点
        nodes = []
        for node_data in wf.get("nodes", []):
            nodes.append(WorkflowNode(
                id=node_data["id"],
                type=node_data["type"],
                description=node_data.get("description", ""),
                skill=node_data.get("skill"),
                output_key=node_data.get("output_key"),
                input_map=node_data.get("input_map"),
                handler=node_data.get("handler"),
                on_error=node_data.get("on_error"),
                condition=node_data.get("condition"),
            ))
        
        # 解析边
        edges = []
        for edge_data in wf.get("edges", []):
            edges.append(WorkflowEdge(
                from_node=edge_data["from"],
                to_node=edge_data.get("to"),
                condition=edge_data.get("condition"),
                targets=edge_data.get("targets"),
            ))
        
        return WorkflowConfig(
            name=wf["name"],
            description=wf.get("description", ""),
            state_type=wf.get("state_type", "AgentGraphState"),
            context_type=wf.get("context_type", "AgentContext"),
            nodes=nodes,
            edges=edges,
            entry_node=wf.get("entry_node", "input"),
            exit_node=wf.get("exit_node", "output"),
            compilation=wf.get("compilation", {}),
        )
    
    def list_workflows(self) -> List[str]:
        """列出所有可用的工作流名称"""
        workflows = []
        if self.workflows_dir.exists():
            for f in self.workflows_dir.glob("*.yaml"):
                workflows.append(f.stem)
        return workflows


# 全局加载器实例
_default_loader: Optional[WorkflowLoader] = None


def get_workflow_loader(workflows_dir: str = None) -> WorkflowLoader:
    """获取全局工作流加载器实例"""
    global _default_loader
    if _default_loader is None or workflows_dir is not None:
        _default_loader = WorkflowLoader(workflows_dir)
    return _default_loader


def load_workflow(workflow_name: str) -> WorkflowConfig:
    """便捷函数：加载工作流配置"""
    return get_workflow_loader().load(workflow_name)
