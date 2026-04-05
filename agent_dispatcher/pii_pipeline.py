#!/usr/bin/env python3
"""
PII 脱敏业务流程（LangGraph）

分离检测和转换职责，单一会话完成完整流程
"""

import sys
from pathlib import Path
from typing import Dict, Any, List, Optional, Literal, TypedDict
from dataclasses import dataclass, field

sys.path.insert(0, str(Path(__file__).parent.parent))

from langgraph.graph import StateGraph, END

from config import AppConfig, load_config, AgentEntry
from agent_runtime import AgentRuntime, AgentConfig
from checkpoint import create_checkpointer, LangGraphCheckpointAdapter


# ==================== 状态定义 ====================

class EntityInfo(TypedDict):
    """识别的实体信息"""
    type: str
    value: str
    position: Dict[str, Any]
    confidence: float
    modality: str


class MaskingPlanItem(TypedDict):
    """脱敏计划项"""
    entity: EntityInfo
    strategy: str
    config: Dict[str, Any]


class DeIdentificationState(TypedDict):
    """脱敏业务流程状态"""
    # 输入
    session_id: str
    input_message: str
    input_metadata: Dict[str, Any]
    
    # 检测层
    detection_status: Literal["pending", "processing", "completed", "skipped"]
    entity_list: List[EntityInfo]
    detection_metadata: Dict[str, Any]
    
    # 策略层
    policy_status: Literal["pending", "completed", "skipped"]
    masking_plan: List[MaskingPlanItem]
    
    # 转换层
    transformation_status: Literal["pending", "processing", "completed", "skipped"]
    output_message: Optional[str]
    
    # 审计
    audit_log: Dict[str, Any]
    
    # 全局
    error: Optional[str]
    completed: bool


# ==================== Agent 运行时管理 ====================

class AgentRuntimeManager:
    """
    Agent 运行时管理器
    
    从配置创建和管理 detector/transformer Runtime
    """
    
    def __init__(self, config: AppConfig):
        self.config = config
        self._runtimes: Dict[str, AgentRuntime] = {}
        self._init_runtimes()
    
    def _init_runtimes(self):
        """初始化所有配置的 Runtime"""
        for entry in self.config.agents.list:
            runtime = self._create_runtime(entry)
            self._runtimes[entry.id] = runtime
            print(f"[PIIPipeline] 初始化 Agent: {entry.id} (role={entry.role})")
    
    def _create_runtime(self, entry: AgentEntry) -> AgentRuntime:
        """根据配置创建 Runtime"""
        config = AgentConfig(
            agent_id=entry.id,
            identity=entry.identity,
            enable_tools=entry.enable_tools,
            enable_memory=entry.enable_memory,
            enable_skills=entry.enable_skills,
            skills_dirs=entry.skills_dirs,
            skills_allow=entry.skills_allow or [],
            model=entry.model if isinstance(entry.model, str) else "Qwen3.5-0.8B",
            temperature=entry.temperature,
            max_tokens=entry.max_tokens,
        )
        return AgentRuntime(config)
    
    def get_runtime(self, agent_id: str) -> Optional[AgentRuntime]:
        """获取指定 Runtime"""
        return self._runtimes.get(agent_id)
    
    def get_by_role(self, role: str) -> Optional[AgentRuntime]:
        """根据角色获取 Runtime"""
        entry = self.config.agents.get_agents_by_role(role)
        if entry:
            return self._runtimes.get(entry[0].id)
        return None


# ==================== 业务节点 ====================

class PIIPipelineNodes:
    """PII 处理流水线节点"""
    
    def __init__(self, runtime_manager: AgentRuntimeManager, config: AppConfig):
        self.runtime_manager = runtime_manager
        self.config = config
        
        # 获取 detector 和 transformer
        self.detector = runtime_manager.get_by_role("detection")
        self.transformer = runtime_manager.get_by_role("transformation")
    
    async def input_node(self, state: DeIdentificationState) -> DeIdentificationState:
        """输入节点 - 初始化状态"""
        state["detection_status"] = "pending"
        state["policy_status"] = "pending"
        state["transformation_status"] = "pending"
        state["entity_list"] = []
        state["masking_plan"] = []
        state["output_message"] = None
        state["error"] = None
        state["completed"] = False
        return state
    
    async def detect_node(self, state: DeIdentificationState) -> DeIdentificationState:
        """检测节点 - 调用 detector agent"""
        if not self.detector:
            state["error"] = "Detector agent not found"
            return state
        
        state["detection_status"] = "processing"
        
        try:
            # 调用 detector
            result = await self.detector.run(
                f"检测以下文本中的敏感信息，只返回实体列表，不要修改文本:\n\n{state['input_message']}"
            )
            
            # 解析结果（简化版，实际需要解析结构化输出）
            # 这里假设 agent 返回 JSON 格式的实体列表
            import json
            try:
                content = result.content
                # 尝试解析 JSON
                if "entities" in content:
                    # 提取 JSON 部分
                    start = content.find("{")
                    end = content.rfind("}") + 1
                    if start >= 0 and end > start:
                        parsed = json.loads(content[start:end])
                        state["entity_list"] = parsed.get("entities", [])
                else:
                    # 简单文本解析（示例）
                    state["entity_list"] = self._simple_parse_entities(content)
            except:
                state["entity_list"] = []
            
            state["detection_status"] = "completed"
            state["detection_metadata"] = {
                "raw_output": result.content,
                "entity_count": len(state["entity_list"]),
            }
            
        except Exception as e:
            state["error"] = f"Detection failed: {str(e)}"
            state["detection_status"] = "skipped"
        
        return state
    
    def _simple_parse_entities(self, text: str) -> List[EntityInfo]:
        """简单解析实体（示例实现）"""
        entities = []
        # 这里可以实现简单的正则提取作为 fallback
        import re
        
        # 手机号
        for match in re.finditer(r"1[3-9]\d{9}", text):
            entities.append({
                "type": "phone",
                "value": match.group(),
                "position": {"start": match.start(), "end": match.end()},
                "confidence": 0.9,
                "modality": "text",
            })
        
        return entities
    
    async def policy_node(self, state: DeIdentificationState) -> DeIdentificationState:
        """策略节点 - 为每个实体匹配脱敏策略"""
        if not state["entity_list"]:
            state["policy_status"] = "skipped"
            return state
        
        # 获取 transformer 的配置
        transformer_entry = self.config.agents.get_agent("transformer")
        if not transformer_entry:
            # 使用默认策略
            policies = {}
        else:
            policies = {p.entity_type: p for p in transformer_entry.masking_policies}
        
        # 为每个实体匹配策略
        masking_plan = []
        for entity in state["entity_list"]:
            entity_type = entity.get("type", "default")
            policy = policies.get(entity_type, policies.get("default"))
            
            if policy:
                masking_plan.append({
                    "entity": entity,
                    "strategy": policy.default_strategy,
                    "config": policy.config,
                })
            else:
                # 默认策略
                masking_plan.append({
                    "entity": entity,
                    "strategy": "replacement",
                    "config": {"template": f"[{entity_type}]"},
                })
        
        state["masking_plan"] = masking_plan
        state["policy_status"] = "completed"
        return state
    
    async def transform_node(self, state: DeIdentificationState) -> DeIdentificationState:
        """转换节点 - 调用 transformer agent"""
        if not self.transformer:
            state["error"] = "Transformer agent not found"
            return state
        
        if not state["masking_plan"]:
            state["transformation_status"] = "skipped"
            state["output_message"] = state["input_message"]
            return state
        
        state["transformation_status"] = "processing"
        
        try:
            # 构造提示词
            plan_desc = self._format_masking_plan(state["masking_plan"])
            prompt = f"""对以下文本进行脱敏处理。

原始文本：
{state['input_message']}

脱敏计划：
{plan_desc}

要求：
1. 严格按照脱敏计划处理
2. 保持文本其他部分不变
3. 返回完整的脱敏后文本
"""
            
            result = await self.transformer.run(prompt)
            state["output_message"] = result.content
            state["transformation_status"] = "completed"
            
        except Exception as e:
            state["error"] = f"Transformation failed: {str(e)}"
            state["transformation_status"] = "skipped"
        
        return state
    
    def _format_masking_plan(self, plan: List[MaskingPlanItem]) -> str:
        """格式化脱敏计划"""
        lines = []
        for item in plan:
            entity = item["entity"]
            lines.append(f"- {entity['type']}: '{entity['value']}' -> {item['strategy']}")
        return "\n".join(lines)
    
    async def audit_node(self, state: DeIdentificationState) -> DeIdentificationState:
        """审计节点 - 记录处理日志"""
        state["audit_log"] = {
            "session_id": state["session_id"],
            "input_preview": state["input_message"][:100] + "..." if len(state["input_message"]) > 100 else state["input_message"],
            "entity_count": len(state["entity_list"]),
            "entities": [{"type": e["type"], "value": e["value"]} for e in state["entity_list"]],
            "masking_applied": len(state["masking_plan"]) > 0,
            "output_preview": state["output_message"][:100] + "..." if state["output_message"] and len(state["output_message"]) > 100 else state["output_message"],
        }
        return state
    
    async def output_node(self, state: DeIdentificationState) -> DeIdentificationState:
        """输出节点 - 标记完成"""
        state["completed"] = True
        return state


# ==================== 条件函数 ====================

def has_entities_condition(state: DeIdentificationState) -> str:
    """
    条件：是否有实体需要脱敏
    
    Returns:
        "transform" - 有实体，继续脱敏
        "audit" - 无实体，跳过脱敏
    """
    if state.get("entity_list") and len(state["entity_list"]) > 0:
        return "transform"
    return "audit"


def no_entities_condition(state: DeIdentificationState) -> str:
    """条件：无实体"""
    if not state.get("entity_list") or len(state["entity_list"]) == 0:
        return "audit"
    return "transform"


# ==================== 构建图 ====================

def build_pii_pipeline(
    config: Optional[AppConfig] = None,
    checkpointer = None
) -> Any:
    """
    构建 PII 处理流水线
    
    Args:
        config: 应用配置
        checkpointer: 状态持久化存储（可选）
    
    Returns:
        编译后的 StateGraph
    """
    if config is None:
        config = load_config()
    
    # 初始化 Runtime 管理器
    runtime_manager = AgentRuntimeManager(config)
    nodes = PIIPipelineNodes(runtime_manager, config)
    
    # 构建图
    workflow = StateGraph(DeIdentificationState)
    
    # 添加节点
    workflow.add_node("input", nodes.input_node)
    workflow.add_node("detect", nodes.detect_node)
    workflow.add_node("policy", nodes.policy_node)
    workflow.add_node("transform", nodes.transform_node)
    workflow.add_node("audit", nodes.audit_node)
    workflow.add_node("output", nodes.output_node)
    
    # 定义流程
    workflow.set_entry_point("input")
    workflow.add_edge("input", "detect")
    workflow.add_edge("detect", "policy")
    workflow.add_edge("policy", "transform")
    workflow.add_edge("transform", "audit")
    workflow.add_edge("audit", "output")
    workflow.add_edge("output", END)
    
    # 条件：如果有错误，直接到输出
    # （可以添加更复杂的错误处理）
    
    # 编译时注入 checkpointer（支持持久化）
    if checkpointer:
        return workflow.compile(checkpointer=checkpointer)
    else:
        return workflow.compile()


# ==================== 便捷函数 ====================

async def process_pii(
    message: str,
    session_id: str = None,
    config: Optional[AppConfig] = None,
    checkpointer = None,
    resume: bool = False
) -> Dict[str, Any]:
    """
    处理 PII 的便捷函数（支持持久化）
    
    Args:
        message: 输入消息
        session_id: 会话ID（可选，不传则自动生成）
        config: 配置（可选）
        checkpointer: 状态持久化存储（可选）
        resume: 是否从检查点恢复（可选）
    
    Returns:
        处理结果
    """
    import uuid
    
    if config is None:
        config = load_config()
    
    if session_id is None:
        session_id = str(uuid.uuid4())
    
    # 构建流水线（带持久化）
    pipeline = build_pii_pipeline(config, checkpointer=checkpointer)
    
    # LangGraph 配置
    invoke_config = {
        "configurable": {
            "thread_id": session_id,
        }
    }
    
    if resume and checkpointer:
        # 从检查点恢复，不传 initial_state
        result = await pipeline.ainvoke(None, config=invoke_config)
    else:
        # 新会话，传入初始状态
        initial_state: DeIdentificationState = {
            "session_id": session_id,
            "input_message": message,
            "input_metadata": {},
            "detection_status": "pending",
            "entity_list": [],
            "detection_metadata": {},
            "policy_status": "pending",
            "masking_plan": [],
            "transformation_status": "pending",
            "output_message": None,
            "audit_log": {},
            "error": None,
            "completed": False,
        }
        result = await pipeline.ainvoke(initial_state, config=invoke_config)
    
    return {
        "session_id": result["session_id"],
        "output": result["output_message"],
        "entities": result["entity_list"],
        "masking_plan": result["masking_plan"],
        "audit_log": result["audit_log"],
        "error": result["error"],
        "completed": result["completed"],
    }


# ==================== 流式处理和状态查询 ====================

async def stream_pii(
    message: str,
    session_id: str = None,
    config: Optional[AppConfig] = None,
    checkpointer = None,
    stream_mode: str = "updates"
):
    """
    流式处理 PII（实时显示进度）
    
    Args:
        message: 输入消息
        session_id: 会话ID
        config: 配置
        checkpointer: 持久化存储
        stream_mode: 流式模式 (updates | values | debug)
    
    Yields:
        状态更新
    """
    import uuid
    
    if config is None:
        config = load_config()
    
    if session_id is None:
        session_id = str(uuid.uuid4())
    
    # 使用 WorkflowBuilder 构建
    from .workflow_builder import build_workflow
    pipeline = build_workflow("pii", config, checkpointer)
    
    invoke_config = {
        "configurable": {
            "thread_id": session_id,
        }
    }
    
    initial_state: DeIdentificationState = {
        "session_id": session_id,
        "input_message": message,
        "input_metadata": {},
        "detection_status": "pending",
        "entity_list": [],
        "detection_metadata": {},
        "policy_status": "pending",
        "masking_plan": [],
        "transformation_status": "pending",
        "output_message": None,
        "audit_log": {},
        "error": None,
        "completed": False,
    }
    
    # 流式执行
    async for chunk in pipeline.astream(
        initial_state,
        config=invoke_config,
        stream_mode=stream_mode
    ):
        yield chunk


def get_session_status(
    session_id: str,
    pipeline = None,
    checkpointer = None
) -> Optional[Dict[str, Any]]:
    """
    查询会话状态（使用 LangGraph 官方 API）
    
    Args:
        session_id: 会话ID
        pipeline: 已构建的 pipeline（可选）
        checkpointer: 持久化存储（可选）
    
    Returns:
        状态快照
    """
    if pipeline is None:
        from .workflow_builder import build_workflow
        from config import load_config
        pipeline = build_workflow("pii", load_config(), checkpointer)
    
    config = {"configurable": {"thread_id": session_id}}
    
    try:
        snapshot = pipeline.get_state(config)
        if snapshot:
            return {
                "session_id": session_id,
                "values": snapshot.values,
                "next": snapshot.next,
                "metadata": snapshot.metadata,
                "created_at": snapshot.created_at,
                "parent_config": snapshot.parent_config,
                "tasks": [
                    {
                        "id": task.id,
                        "name": task.name,
                        "error": str(task.error) if task.error else None,
                    }
                    for task in snapshot.tasks
                ] if snapshot.tasks else [],
            }
    except Exception as e:
        print(f"[get_session_status] 获取状态失败: {e}")
    
    return None


def get_session_history(
    session_id: str,
    pipeline = None,
    checkpointer = None,
    limit: int = 10
) -> List[Dict[str, Any]]:
    """
    获取会话执行历史（时间旅行）
    
    Args:
        session_id: 会话ID
        pipeline: 已构建的 pipeline（可选）
        checkpointer: 持久化存储（可选）
        limit: 返回数量限制
    
    Returns:
        历史状态快照列表
    """
    if pipeline is None:
        from .workflow_builder import build_workflow
        from config import load_config
        pipeline = build_workflow("pii", load_config(), checkpointer)
    
    config = {"configurable": {"thread_id": session_id}}
    
    history = []
    try:
        for snapshot in pipeline.get_state_history(config):
            history.append({
                "checkpoint_id": snapshot.config.get("configurable", {}).get("checkpoint_id"),
                "values": snapshot.values,
                "next": snapshot.next,
                "metadata": snapshot.metadata,
                "created_at": snapshot.created_at,
            })
            if len(history) >= limit:
                break
    except Exception as e:
        print(f"[get_session_history] 获取历史失败: {e}")
    
    return history


async def resume_session(
    session_id: str,
    checkpoint_id: Optional[str] = None,
    pipeline = None,
    checkpointer = None
) -> Dict[str, Any]:
    """
    从检查点恢复执行
    
    Args:
        session_id: 会话ID
        checkpoint_id: 指定检查点ID（可选，默认最新）
        pipeline: 已构建的 pipeline（可选）
        checkpointer: 持久化存储（可选）
    
    Returns:
        执行结果
    """
    if pipeline is None:
        from .workflow_builder import build_workflow
        from config import load_config
        pipeline = build_workflow("pii", load_config(), checkpointer)
    
    config = {"configurable": {"thread_id": session_id}}
    if checkpoint_id:
        config["configurable"]["checkpoint_id"] = checkpoint_id
    
    # 恢复执行
    result = await pipeline.ainvoke(None, config=config)
    
    return {
        "session_id": result["session_id"],
        "output": result["output_message"],
        "entities": result["entity_list"],
        "completed": result["completed"],
        "error": result["error"],
    }
