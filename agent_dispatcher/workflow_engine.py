#!/usr/bin/env python3
"""
Workflow 执行引擎

基于 LangGraph 的配置驱动工作流执行
"""

import sys
import re
from pathlib import Path
from typing import Dict, Any, Optional, Callable, List
from dataclasses import dataclass, field

sys.path.insert(0, str(Path(__file__).parent.parent))

try:
    from langgraph.graph import StateGraph, END
    from langgraph.checkpoint.memory import MemorySaver
    LANGGRAPH_AVAILABLE = True
except ImportError:
    LANGGRAPH_AVAILABLE = False
    print("[Warning] LangGraph not installed")

from config.workflow_loader import WorkflowConfig, WorkflowNode, WorkflowEdge
from agent_runtime.skills.registry import SkillsRegistry
from agent_runtime.tools.executor import ToolExecutor


class ExpressionEvaluator:
    """表达式求值器"""
    
    @staticmethod
    def evaluate(condition: str, state: Dict[str, Any]) -> bool:
        """
        评估条件表达式
        
        支持的语法：
        - {{steps.detect.output.entities|length > 0}}
        - {{input}}
        - has_entities
        - no_entities
        """
        if not condition:
            return True
        
        # 内置条件
        if condition == "has_entities":
            # 检查 detect 步骤的 entities 字段
            detect_step = state.get("steps", {}).get("detect", {})
            entities = detect_step.get("entities", [])
            return len(entities) > 0
        
        if condition == "no_entities":
            # 检查 detect 步骤的 entities 字段
            detect_step = state.get("steps", {}).get("detect", {})
            entities = detect_step.get("entities", [])
            return len(entities) == 0
        
        if condition == "has_output":
            current_step = state.get("current_step")
            if current_step:
                step_output = state.get("steps", {}).get(current_step, {}).get("output")
                return step_output is not None
            return False
        
        # 工作流条件判断
        if condition == "completed":
            return state.get("completed", False)
        
        if condition == "should_retry":
            return state.get("should_retry", False)
        
        if condition == "can_retry":
            retry_count = state.get("steps", {}).get("retry", {}).get("count", 0)
            return retry_count < 3 and not state.get("completed", False)
        
        if condition == "max_retries_exceeded":
            retry_count = state.get("steps", {}).get("retry", {}).get("count", 0)
            return retry_count >= 3
        
        # 解析 {{...}} 表达式
        if condition.startswith("{{") and condition.endswith("}}"):
            expr = condition[2:-2].strip()
            return ExpressionEvaluator._eval_jinja_like(expr, state)
        
        # 默认返回 True
        return True
    
    @staticmethod
    def _eval_jinja_like(expr: str, state: Dict[str, Any]) -> Any:
        """评估类 Jinja2 表达式"""
        # 简单实现：支持 steps.xxx.output.yyy|length
        parts = expr.split("|")
        base_expr = parts[0].strip()
        
        # 获取值
        value = ExpressionEvaluator._get_nested_value(base_expr, state)
        
        # 应用过滤器
        for filter_expr in parts[1:]:
            filter_name = filter_expr.strip()
            if filter_name == "length":
                value = len(value) if hasattr(value, "__len__") else 0
            elif ">" in filter_name:
                # 简单比较: > 0
                match = re.match(r"(>|>=|<|<=|==|!=)\s*(.+)", filter_name)
                if match:
                    op, right = match.groups()
                    right_val = int(right) if right.isdigit() else right
                    if op == ">":
                        value = value > right_val
                    elif op == ">=":
                        value = value >= right_val
                    elif op == "<":
                        value = value < right_val
                    elif op == "<=":
                        value = value <= right_val
                    elif op == "==":
                        value = value == right_val
                    elif op == "!=":
                        value = value != right_val
        
        return value
    
    @staticmethod
    def _get_nested_value(expr: str, state: Dict[str, Any]) -> Any:
        """获取嵌套值"""
        parts = expr.split(".")
        value = state
        
        for part in parts:
            if isinstance(value, dict):
                value = value.get(part)
            else:
                return None
        
        return value
    
    @staticmethod
    def resolve_template(template: str, state: Dict[str, Any]) -> Any:
        """
        解析模板字符串
        
        例如："{{input}}" -> 实际值
              "{{steps.detect.output.entities}}" -> 实体列表
        """
        if not isinstance(template, str):
            return template
        
        if template.startswith("{{") and template.endswith("}}"):
            expr = template[2:-2].strip()
            return ExpressionEvaluator._get_nested_value(expr, state)
        
        return template


@dataclass
class WorkflowState:
    """工作流状态"""
    input: str = ""
    output: str = ""
    steps: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    current_step: str = ""
    error: Optional[str] = None
    completed: bool = False
    session_id: Optional[str] = None
    agent_id: Optional[str] = None
    should_retry: bool = False
    request: Dict[str, Any] = field(default_factory=dict)


class ProcessNodeHandler:
    """处理节点处理器"""
    
    def __init__(self, handler_name: str):
        self.handler_name = handler_name
    
    async def __call__(self, state: WorkflowState) -> WorkflowState:
        """执行处理"""
        print(f"[ProcessNodeHandler] Executing: {self.handler_name}")
        
        # 记录当前步骤
        state.current_step = self.handler_name
        
        # 根据 handler_name 执行不同逻辑
        if self.handler_name == "input_node":
            state.steps["input"] = {"status": "initialized"}
            
        elif self.handler_name == "output_node":
            state.output = state.input  # 默认输出
            state.completed = True
            
        elif self.handler_name == "audit_node":
            state.steps["audit"] = {"status": "logged"}
            
        elif self.handler_name == "validate_request":
            # 验证请求 - 简化处理，直接通过
            state.steps["validate"] = {"status": "validated", "ok": True}
            
        elif self.handler_name == "check_idempotency":
            # 幂等性检查 - 简化处理
            state.steps["idempotency"] = {"status": "checked", "duplicate": False}
            
        elif self.handler_name == "resolve_session":
            # 解析会话 - 简化处理
            import uuid
            if not state.session_id:
                state.session_id = str(uuid.uuid4())
            state.steps["resolve_session"] = {"status": "resolved", "session_id": state.session_id}
            
        elif self.handler_name == "handle_reset_command":
            # 处理重置命令 - 简化处理
            state.steps["handle_reset"] = {"status": "handled", "reset": False}
            
        elif self.handler_name == "detect_agent":
            # 检测 Agent 类型 - 简化处理
            state.agent_id = state.agent_id or "default"
            state.steps["detect_agent"] = {"status": "detected", "agent_id": state.agent_id}
            
        elif self.handler_name == "execute_agent":
            # 执行 Agent - 这里应该调用实际的 Agent 执行逻辑
            # 简化处理：标记为需要执行，实际执行由外部处理
            state.steps["execute"] = {"status": "executing"}
            # 标记为已完成（简化版本）
            state.completed = True
            state.output = f"[执行结果] 输入: {state.input[:50]}..."
            
        elif self.handler_name == "handle_retry":
            # 处理重试 - 简化处理
            retry_count = state.steps.get("retry", {}).get("count", 0) + 1
            state.steps["retry"] = {"status": "retrying", "count": retry_count}
            state.should_retry = retry_count < 3  # 最多重试3次
            
        elif self.handler_name == "finalize":
            # 完成处理
            if not state.output:
                state.output = state.input  # 默认输出为输入
            state.completed = True
            state.steps["finalize"] = {"status": "finalized"}
            
        elif self.handler_name == "detect_pii":
            # PII 检测 - 简化处理
            import re
            entities = []
            # 简单规则检测手机号
            phone_pattern = r'1[3-9]\d{9}'
            for match in re.finditer(phone_pattern, state.input):
                entities.append({
                    "start": match.start(),
                    "end": match.end(),
                    "type": "phone",
                    "confidence": 0.95
                })
            state.steps["detect"] = {"status": "completed", "entities": entities}
            
        elif self.handler_name == "policy_node":
            # 脱敏策略匹配
            entities = state.steps.get("detect", {}).get("entities", [])
            state.steps["policy"] = {"status": "matched", "has_entities": len(entities) > 0}
            
        elif self.handler_name == "transform_pii":
            # PII 脱敏转换
            entities = state.steps.get("detect", {}).get("entities", [])
            result = state.input
            # 按位置倒序处理，避免位置偏移
            for entity in sorted(entities, key=lambda x: x["start"], reverse=True):
                start = entity["start"]
                end = entity["end"]
                entity_type = entity["type"]
                original = state.input[start:end]
                
                if entity_type == "phone":
                    masked = original[:3] + "****" + original[-4:]
                else:
                    masked = "*" * len(original)
                
                result = result[:start] + masked + result[end:]
            
            state.output = result
            state.steps["transform"] = {"status": "completed", "masked": True}
        
        return state


class ConfigurableWorkflowBuilder:
    """可配置工作流构建器"""
    
    def __init__(
        self,
        skills_registry: Optional[SkillsRegistry] = None,
    ):
        self.skills_registry = skills_registry
        self.expression_evaluator = ExpressionEvaluator()
    
    def build(self, config: WorkflowConfig) -> Any:
        """
        从配置构建 LangGraph
        
        Args:
            config: 工作流配置
            
        Returns:
            编译后的 StateGraph
        """
        if not LANGGRAPH_AVAILABLE:
            raise RuntimeError("LangGraph not available")
        
        print(f"[ConfigurableWorkflowBuilder] Building workflow: {config.name}")
        
        # 创建状态图
        workflow = StateGraph(WorkflowState)
        
        # 1. 添加节点
        node_handlers = {}
        for node_config in config.nodes:
            handler = self._create_node_handler(node_config)
            node_handlers[node_config.id] = handler
            workflow.add_node(node_config.id, handler)
            print(f"  Added node: {node_config.id} ({node_config.type})")
        
        # 2. 添加边
        conditional_edges = {}  # 收集条件边
        
        for edge_config in config.edges:
            if edge_config.condition:
                # 条件边稍后处理
                if edge_config.from_node not in conditional_edges:
                    conditional_edges[edge_config.from_node] = []
                conditional_edges[edge_config.from_node].append(edge_config)
            else:
                # 无条件边
                workflow.add_edge(edge_config.from_node, edge_config.to_node)
                print(f"  Added edge: {edge_config.from_node} -> {edge_config.to_node}")
        
        # 3. 添加条件边
        for from_node, edges in conditional_edges.items():
            workflow.add_conditional_edges(
                from_node,
                lambda state, edges=edges: self._evaluate_conditions(state, edges),
                {edge.to_node: edge.to_node for edge in edges}
            )
            print(f"  Added conditional edges from: {from_node}")
        
        # 4. 设置入口点
        workflow.set_entry_point(config.entry_node)
        print(f"  Entry point: {config.entry_node}")
        
        # 5. 编译
        checkpointer = MemorySaver()
        compiled = workflow.compile(checkpointer=checkpointer)
        print(f"[ConfigurableWorkflowBuilder] Workflow compiled successfully")
        
        return compiled
    
    def _create_node_handler(self, node_config: WorkflowNode) -> Callable:
        """创建节点处理器"""
        # 调度层只支持 process/entry/exit 类型节点
        # skill 类型节点由 AgentRuntime 层处理，避免跨层调用
        if node_config.type in ["process", "entry", "exit"]:
            return ProcessNodeHandler(
                handler_name=node_config.handler or node_config.id
            )
        else:
            raise ValueError(f"调度层不支持节点类型: {node_config.type}，请使用 process/entry/exit 类型")
    
    def _evaluate_conditions(self, state: WorkflowState, edges: List[WorkflowEdge]) -> str:
        """评估条件，返回目标节点"""
        for edge in edges:
            if self.expression_evaluator.evaluate(edge.condition, state.__dict__):
                return edge.to_node
        
        # 默认返回第一个目标
        return edges[0].to_node if edges else END


# 便捷函数
def build_workflow_from_config(config: WorkflowConfig) -> Any:
    """从配置构建工作流"""
    builder = ConfigurableWorkflowBuilder()
    return builder.build(config)
