#!/usr/bin/env python3
"""
通用工作流节点（独立函数，返回 partial state dict）

彻底替代原 workflow_engine.ProcessNodeHandler。
"""

import uuid
from typing import Dict, Any, Optional

from langgraph.runtime import Runtime

from agent_dispatcher.models import WorkflowState
from agent_dispatcher.runtime_context import AgentContext


async def input_node(state: WorkflowState, runtime: Optional[Runtime[AgentContext]]) -> Dict[str, Any]:
    return {"steps": {"input": {"status": "initialized"}}}


async def validate_request(state: WorkflowState, runtime: Optional[Runtime[AgentContext]]) -> Dict[str, Any]:
    return {"steps": {"validate": {"status": "validated", "ok": True}}}


async def check_idempotency(state: WorkflowState, runtime: Optional[Runtime[AgentContext]]) -> Dict[str, Any]:
    return {"steps": {"idempotency": {"status": "checked", "duplicate": False}}}


async def resolve_session(state: WorkflowState, runtime: Optional[Runtime[AgentContext]]) -> Dict[str, Any]:
    sid = getattr(state, "session_id", None) or str(uuid.uuid4())
    updates: Dict[str, Any] = {"steps": {"resolve_session": {"status": "resolved", "session_id": sid}}}
    if not getattr(state, "session_id", None):
        updates["session_id"] = sid
    return updates


async def handle_reset_command(state: WorkflowState, runtime: Optional[Runtime[AgentContext]]) -> Dict[str, Any]:
    return {"steps": {"handle_reset": {"status": "handled", "reset": False}}}


async def detect_agent(state: WorkflowState, runtime: Optional[Runtime[AgentContext]]) -> Dict[str, Any]:
    agent_id = getattr(state, "agent_id", None) or "default"
    return {
        "agent_id": agent_id,
        "steps": {"detect_agent": {"status": "detected", "agent_id": agent_id}},
    }


async def execute_agent(state: WorkflowState, runtime: Optional[Runtime[AgentContext]]) -> Dict[str, Any]:
    return {
        "steps": {"execute": {"status": "executing"}},
        "completed": True,
        "output": f"[执行结果] 输入: {getattr(state, 'input', '')[:50]}...",
    }


async def handle_retry(state: WorkflowState, runtime: Optional[Runtime[AgentContext]]) -> Dict[str, Any]:
    retry_count = getattr(state, "steps", {}).get("retry", {}).get("count", 0) + 1
    return {
        "steps": {"retry": {"status": "retrying", "count": retry_count}},
        "should_retry": retry_count < 3,
    }


async def finalize(state: WorkflowState, runtime: Optional[Runtime[AgentContext]]) -> Dict[str, Any]:
    updates: Dict[str, Any] = {"completed": True, "steps": {"finalize": {"status": "finalized"}}}
    if not getattr(state, "output", None):
        updates["output"] = getattr(state, "input", "")
    return updates


# ============= 简单 PII 通用节点（保留在默认工作流中可用） =============

async def detect_pii(state: WorkflowState, runtime: Optional[Runtime[AgentContext]]) -> Dict[str, Any]:
    import re
    entities = []
    for match in re.finditer(r'1[3-9]\d{9}', getattr(state, "input", "")):
        entities.append({
            "start": match.start(),
            "end": match.end(),
            "type": "phone",
            "confidence": 0.95,
        })
    return {"steps": {"detect": {"status": "completed", "entities": entities}}}


async def policy_node(state: WorkflowState, runtime: Optional[Runtime[AgentContext]]) -> Dict[str, Any]:
    entities = getattr(state, "steps", {}).get("detect", {}).get("entities", [])
    return {"steps": {"policy": {"status": "matched", "has_entities": len(entities) > 0}}}


async def transform_pii(state: WorkflowState, runtime: Optional[Runtime[AgentContext]]) -> Dict[str, Any]:
    entities = getattr(state, "steps", {}).get("detect", {}).get("entities", [])
    result = getattr(state, "input", "")
    for entity in sorted(entities, key=lambda x: x["start"], reverse=True):
        start = entity["start"]
        end = entity["end"]
        entity_type = entity["type"]
        original = result[start:end]
        if entity_type == "phone":
            masked = original[:3] + "****" + original[-4:]
        else:
            masked = "*" * len(original)
        result = result[:start] + masked + result[end:]
    return {
        "output": result,
        "steps": {"transform": {"status": "completed", "masked": True}},
    }


# ============= 条件函数 =============

def route_after_execute(state: WorkflowState) -> str:
    if getattr(state, "should_retry", False):
        return "retry"
    return "finalize"


def route_after_retry(state: WorkflowState) -> str:
    retry_count = getattr(state, "steps", {}).get("retry", {}).get("count", 0)
    if retry_count < 3 and not getattr(state, "completed", False):
        return "execute"
    return "finalize"
