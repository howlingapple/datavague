#!/usr/bin/env python3
"""
PII 脱敏业务流程（LangGraph）

分离检测和转换职责，单一会话完成完整流程
"""

import sys
import json
import re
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
    
    # 策略层（已弃用，保留以兼容旧检查点）
    policy_status: Literal["pending", "completed", "skipped"]
    masking_plan: List[MaskingPlanItem]
    
    # 转换层
    transformation_status: Literal["pending", "processing", "completed", "skipped"]
    transformation_metadata: Dict[str, Any]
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
            # 直接传入原始消息，让 detector 基于自身 identity + pii-detector skill 工作
            result = await self.detector.run(state["input_message"])
            
            # 解析 pii-detector 的输出：匹配 {"markers": [...]} 格式
            content = result.content
            entity_list = []
            
            json_match = re.search(r'\{.*\}', content, re.DOTALL)
            if json_match:
                try:
                    parsed = json.loads(json_match.group())
                    markers = parsed.get("markers", [])
                    for m in markers:
                        pos = m.get("position", [0, 0])
                        entity_list.append({
                            "type": m.get("type", "unknown"),
                            "value": m.get("value", ""),
                            "position": {"start": pos[0], "end": pos[1]},
                            "confidence": m.get("confidence", 0.0),
                            "modality": "text",
                        })
                except json.JSONDecodeError:
                    pass
            
            # fallback：正则兜底
            if not entity_list:
                entity_list = self._simple_parse_entities(content)
            
            state["entity_list"] = entity_list
            state["detection_status"] = "completed"
            state["detection_metadata"] = {
                "raw_output": result.content,
                "entity_count": len(entity_list),
            }
            
        except Exception as e:
            state["error"] = f"Detection failed: {str(e)}"
            state["detection_status"] = "skipped"
        
        return state
    
    def _simple_parse_entities(self, text: str) -> List[EntityInfo]:
        """简单解析实体（示例实现）"""
        entities = []
        # 这里可以实现简单的正则提取作为 fallback
        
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
    
    async def validate_detect_node(self, state: DeIdentificationState) -> DeIdentificationState:
        """校验检测节点 - 验证 detector 输出是否有效"""
        entities = state.get("entity_list", [])
        is_valid = False
        if entities and len(entities) > 0:
            is_valid = all(
                isinstance(e, dict) and "type" in e and "value" in e and "position" in e
                for e in entities
            )
        
        meta = state.get("detection_metadata", {})
        meta["valid"] = is_valid
        state["detection_metadata"] = meta
        return state
    
    async def transform_node(self, state: DeIdentificationState) -> DeIdentificationState:
        """转换节点 - 调用 transformer agent"""
        if not self.transformer:
            state["error"] = "Transformer agent not found"
            return state
        
        if not state["entity_list"]:
            state["transformation_status"] = "skipped"
            state["output_message"] = state["input_message"]
            return state
        
        state["transformation_status"] = "processing"
        
        try:
            # 将 entity_list 转回 pii-masker 要求的 markers 格式
            markers = []
            for e in state["entity_list"]:
                pos = e.get("position", {})
                markers.append({
                    "type": e.get("type", "unknown"),
                    "value": e.get("value", ""),
                    "position": [pos.get("start", 0), pos.get("end", 0)],
                    "confidence": e.get("confidence", 0.0),
                })
            
            # 构造 pii-masker 要求的 JSON 输入（不再传 strategy，由 agent 内部决定）
            skill_input = json.dumps({
                "text": state["input_message"],
                "markers": markers,
            }, ensure_ascii=False)
            
            # 让 transformer 基于自身 identity + pii-masker skill 工作
            result = await self.transformer.run(skill_input)
            
            # 解析输出：优先取 masked_text
            content = result.content
            output_text = content
            json_match = re.search(r'\{.*\}', content, re.DOTALL)
            if json_match:
                try:
                    parsed = json.loads(json_match.group())
                    output_text = parsed.get("masked_text", content)
                except json.JSONDecodeError:
                    pass
            
            state["output_message"] = output_text
            state["transformation_status"] = "completed"
            
        except Exception as e:
            state["error"] = f"Transformation failed: {str(e)}"
            state["transformation_status"] = "skipped"
        
        return state
    
    async def validate_transform_node(self, state: DeIdentificationState) -> DeIdentificationState:
        """校验转换节点 - 验证 transformer 输出是否有效"""
        output = state.get("output_message", "")
        input_msg = state.get("input_message", "")
        
        is_valid = False
        if output and isinstance(output, str):
            if output.strip() and output.strip() != input_msg.strip():
                is_valid = True
                # 检查原始敏感值是否仍存在于输出中
                for e in state.get("entity_list", []):
                    val = e.get("value", "")
                    if val and val in output:
                        is_valid = False
                        state["error"] = f"Transform validation failed: raw value '{val}' still present"
                        break
        
        meta = state.get("transformation_metadata", {})
        meta["valid"] = is_valid
        if not is_valid:
            meta["retry_count"] = meta.get("retry_count", 0) + 1
        state["transformation_metadata"] = meta
        return state
    
    async def audit_node(self, state: DeIdentificationState) -> DeIdentificationState:
        """审计节点 - 记录处理日志"""
        output_msg = state.get("output_message") or ""
        state["audit_log"] = {
            "session_id": state["session_id"],
            "input_preview": state["input_message"][:100] + "..." if len(state["input_message"]) > 100 else state["input_message"],
            "entity_count": len(state["entity_list"]),
            "entities": [{"type": e["type"], "value": e["value"]} for e in state["entity_list"]],
            "masking_applied": state.get("transformation_status") == "completed" and output_msg != state["input_message"],
            "output_preview": output_msg[:100] + "..." if len(output_msg) > 100 else output_msg,
            "error": state.get("error"),
        }
        return state
    
    async def output_node(self, state: DeIdentificationState) -> DeIdentificationState:
        """输出节点 - 标记完成"""
        state["completed"] = True
        return state


# ==================== 条件函数 ====================

def route_after_validate_detect(state: DeIdentificationState) -> str:
    """
    检测校验后路由
    
    Returns:
        "transform" - 检测结果有效，继续脱敏
        "audit" - 检测无效或无实体，跳过脱敏
    """
    if state.get("detection_metadata", {}).get("valid") and state.get("entity_list"):
        return "transform"
    return "audit"


def route_after_validate_transform(state: DeIdentificationState) -> str:
    """
    转换校验后路由（纯函数，不修改 state）
    
    Returns:
        "audit" - 脱敏结果有效或重试次数已达上限，进入审计
        "transform" - 脱敏失败，需要重试
    """
    if state.get("transformation_metadata", {}).get("valid"):
        return "audit"
    
    retry_count = state.get("transformation_metadata", {}).get("retry_count", 0)
    if retry_count < 2:
        return "transform"
    
    return "audit"


# ==================== 构建图 ====================

def build_pii_pipeline(
    config: Optional[AppConfig] = None,
    checkpointer = None
) -> Any:
    """
    构建 PII 处理流水线（配置驱动，不再硬编码节点和边）
    
    Args:
        config: 应用配置
        checkpointer: 状态持久化存储（可选）
    
    Returns:
        编译后的 StateGraph
    """
    if config is None:
        config = load_config()
    
    # 统一通过 WorkflowBuilder 从配置构建
    from .workflow_builder import build_workflow
    return build_workflow("pii", config, checkpointer)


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
            "transformation_metadata": {},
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
        "transformation_metadata": {},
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
