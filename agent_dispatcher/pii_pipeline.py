#!/usr/bin/env python3
"""
PII 脱敏业务流程（LangGraph）

精简为仅保留便捷函数与路由逻辑，全部委托给统一 GraphBuilder。
"""

import uuid
from typing import Dict, Any, Optional, List

from .models import DeIdentificationState
from .graph_builder import GraphBuilder
from .runtime_context import AgentContext
from config.workflow_loader import load_workflow


# ==================== 条件函数 ====================

def route_after_validate_detect(state: DeIdentificationState) -> str:
    """检测校验后路由"""
    detection_meta = getattr(state, "detection_metadata", {})
    if detection_meta.get("valid") and getattr(state, "entity_list", []):
        return "transform"
    return "audit"


def route_after_validate_transform(state: DeIdentificationState) -> str:
    """转换校验后路由"""
    transformation_meta = getattr(state, "transformation_metadata", {})
    if transformation_meta.get("valid"):
        return "audit"

    retry_count = transformation_meta.get("retry_count", 0)
    if retry_count < 2:
        return "transform"

    return "audit"


# ==================== 构建图 ====================

def build_pii_pipeline(
    config: Optional[Any] = None,
    checkpointer=None,
):
    """构建 PII 处理流水线（配置驱动）"""
    wf_config = load_workflow("pii")
    return GraphBuilder(wf_config).build(checkpointer=checkpointer)


# ==================== 便捷函数 ====================

async def process_pii(
    message: str,
    session_id: str = None,
    config: Optional[Any] = None,
    checkpointer=None,
    resume: bool = False,
) -> Dict[str, Any]:
    """
    处理 PII 的便捷函数（支持持久化）
    """
    if session_id is None:
        session_id = str(uuid.uuid4())

    pipeline = build_pii_pipeline(config, checkpointer=checkpointer)
    invoke_config = {"configurable": {"thread_id": session_id}}
    agent_context = AgentContext(session_id=session_id)

    if resume and checkpointer:
        result = await pipeline.ainvoke(None, config=invoke_config, context=agent_context)
    else:
        initial_state = DeIdentificationState(
            session_id=session_id,
            input_message=message,
        )
        result = await pipeline.ainvoke(initial_state, config=invoke_config, context=agent_context)

    return {
        "session_id": getattr(result, "session_id", None),
        "output": getattr(result, "output_message", None),
        "entities": getattr(result, "entity_list", None),
        "masking_plan": getattr(result, "masking_plan", None),
        "audit_log": getattr(result, "audit_log", None),
        "error": getattr(result, "error", None),
        "completed": getattr(result, "completed", False),
    }


async def stream_pii(
    message: str,
    session_id: str = None,
    config: Optional[Any] = None,
    checkpointer=None,
    stream_mode: str = "updates",
):
    """
    流式处理 PII（实时显示进度）
    """
    if session_id is None:
        session_id = str(uuid.uuid4())

    pipeline = build_pii_pipeline(config, checkpointer=checkpointer)
    invoke_config = {"configurable": {"thread_id": session_id}}
    agent_context = AgentContext(session_id=session_id)

    initial_state = DeIdentificationState(
        session_id=session_id,
        input_message=message,
    )

    async for chunk in pipeline.astream(
        initial_state,
        config=invoke_config,
        stream_mode=stream_mode,
        context=agent_context,
    ):
        yield chunk


def get_session_status(
    session_id: str,
    pipeline=None,
    checkpointer=None,
) -> Optional[Dict[str, Any]]:
    """查询会话状态"""
    if pipeline is None:
        pipeline = build_pii_pipeline(checkpointer=checkpointer)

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
    pipeline=None,
    checkpointer=None,
    limit: int = 10,
) -> List[Dict[str, Any]]:
    """获取会话执行历史（时间旅行）"""
    if pipeline is None:
        pipeline = build_pii_pipeline(checkpointer=checkpointer)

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
    pipeline=None,
    checkpointer=None,
) -> Dict[str, Any]:
    """从检查点恢复执行"""
    if pipeline is None:
        pipeline = build_pii_pipeline(checkpointer=checkpointer)

    config = {"configurable": {"thread_id": session_id}}
    if checkpoint_id:
        config["configurable"]["checkpoint_id"] = checkpoint_id

    result = await pipeline.ainvoke(None, config=config)

    return {
        "session_id": getattr(result, "session_id", None),
        "output": getattr(result, "output_message", None),
        "entities": getattr(result, "entity_list", None),
        "completed": getattr(result, "completed", False),
        "error": getattr(result, "error", None),
    }
