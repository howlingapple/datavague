#!/usr/bin/env python3
"""
PII 处理流水线节点（独立函数，LangGraph Runtime[AgentContext] 注入）

彻底替代原 PIIPipelineNodes 类方法，所有节点返回 partial state dict。
"""

import json
import re
from typing import Dict, Any, List, Optional

from langgraph.runtime import Runtime

from agent_dispatcher.models import DeIdentificationState, EntityInfo
from agent_dispatcher.runtime_context import AgentContext
from agent_dispatcher.runtime_bridge import execute_agent


async def input_node(state: DeIdentificationState, runtime: Optional[Runtime[AgentContext]]) -> Dict[str, Any]:
    """输入节点 - 初始化状态"""
    return {
        "detection_status": "pending",
        "policy_status": "pending",
        "transformation_status": "pending",
        "entity_list": [],
        "masking_plan": [],
        "output_message": None,
        "error": None,
        "completed": False,
    }


async def detect_node(state: DeIdentificationState, runtime: Optional[Runtime[AgentContext]]) -> Dict[str, Any]:
    """检测节点 - 通过 RuntimeBridge 调用 detector agent"""
    try:
        result = await execute_agent(
            message=state.input_message,
            agent_id="detector",
            session_key=state.session_id,
        )
        if not result.success:
            return {"error": result.error_message or "Detection failed", "detection_status": "skipped"}
        raw_content = result.content
        entity_list: List[EntityInfo] = []

        json_match = re.search(r'\{.*\}', raw_content, re.DOTALL)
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

        if not entity_list:
            entity_list = _simple_parse_entities(raw_content)

        return {
            "entity_list": entity_list,
            "detection_status": "completed",
            "detection_metadata": {
                "raw_output": raw_content,
                "entity_count": len(entity_list),
            },
        }

    except Exception as e:
        return {
            "error": f"Detection failed: {str(e)}",
            "detection_status": "skipped",
        }


def _simple_parse_entities(text: str) -> List[EntityInfo]:
    """正则兜底解析"""
    entities: List[EntityInfo] = []
    for match in re.finditer(r"1[3-9]\d{9}", text):
        entities.append({
            "type": "phone",
            "value": match.group(),
            "position": {"start": match.start(), "end": match.end()},
            "confidence": 0.9,
            "modality": "text",
        })
    return entities


async def validate_detect_node(state: DeIdentificationState, runtime: Optional[Runtime[AgentContext]]) -> Dict[str, Any]:
    """校验检测节点"""
    entities = getattr(state, "entity_list", [])
    is_valid = False
    if entities and len(entities) > 0:
        is_valid = all(
            getattr(e, "type", None) is not None
            and getattr(e, "value", None) is not None
            and getattr(e, "position", None) is not None
            for e in entities
        )
    return {"detection_metadata": {"valid": is_valid}}


async def transform_node(state: DeIdentificationState, runtime: Optional[Runtime[AgentContext]]) -> Dict[str, Any]:
    """转换节点 - 通过 RuntimeBridge 调用 transformer agent"""
    if not state.entity_list:
        return {
            "transformation_status": "skipped",
            "output_message": state.input_message,
        }

    try:
        markers = []
        for e in state.entity_list:
            pos = e.get("position", {}) if isinstance(e, dict) else getattr(e, "position", {})
            markers.append({
                "type": e.get("type", "unknown") if isinstance(e, dict) else getattr(e, "type", "unknown"),
                "value": e.get("value", "") if isinstance(e, dict) else getattr(e, "value", ""),
                "position": [pos.get("start", 0) if isinstance(pos, dict) else getattr(pos, "start", 0),
                             pos.get("end", 0) if isinstance(pos, dict) else getattr(pos, "end", 0)],
                "confidence": e.get("confidence", 0.0) if isinstance(e, dict) else getattr(e, "confidence", 0.0),
            })

        skill_input = json.dumps({
            "text": state.input_message,
            "markers": markers,
        }, ensure_ascii=False)

        result = await execute_agent(
            message=skill_input,
            agent_id="transformer",
            session_key=f"{state.session_id}:transform",
        )
        if not result.success:
            return {"error": result.error_message or "Transformation failed", "transformation_status": "skipped"}
        raw_content = result.content
        output_text = raw_content

        json_match = re.search(r'\{.*\}', raw_content, re.DOTALL)
        if json_match:
            try:
                parsed = json.loads(json_match.group())
                output_text = parsed.get("masked_text", raw_content)
            except json.JSONDecodeError:
                pass

        return {
            "output_message": output_text,
            "transformation_status": "completed",
        }

    except Exception as e:
        return {
            "error": f"Transformation failed: {str(e)}",
            "transformation_status": "skipped",
        }


async def validate_transform_node(state: DeIdentificationState, runtime: Optional[Runtime[AgentContext]]) -> Dict[str, Any]:
    """校验转换节点"""
    output = getattr(state, "output_message", "") or ""
    input_msg = getattr(state, "input_message", "")

    is_valid = False
    error_msg = None

    if output and isinstance(output, str):
        if output.strip() and output.strip() != input_msg.strip():
            is_valid = True
            for e in getattr(state, "entity_list", []):
                val = e.get("value", "") if isinstance(e, dict) else getattr(e, "value", "")
                if val and val in output:
                    is_valid = False
                    error_msg = f"Transform validation failed: raw value '{val}' still present"
                    break

    meta = {"valid": is_valid}
    if not is_valid:
        meta["retry_count"] = getattr(state, "transformation_metadata", {}).get("retry_count", 0) + 1

    updates: Dict[str, Any] = {"transformation_metadata": meta}
    if error_msg:
        updates["error"] = error_msg
    return updates


async def audit_node(state: DeIdentificationState, runtime: Optional[Runtime[AgentContext]]) -> Dict[str, Any]:
    """审计节点"""
    output_msg = getattr(state, "output_message", None) or ""
    input_msg = state.input_message
    return {
        "audit_log": {
            "session_id": state.session_id,
            "input_preview": input_msg[:100] + "..." if len(input_msg) > 100 else input_msg,
            "entity_count": len(state.entity_list),
            "entities": [{"type": e.get("type", "") if isinstance(e, dict) else getattr(e, "type", ""),
                          "value": e.get("value", "") if isinstance(e, dict) else getattr(e, "value", "")} for e in state.entity_list],
            "masking_applied": getattr(state, "transformation_status", None) == "completed" and output_msg != input_msg,
            "output_preview": output_msg[:100] + "..." if len(output_msg) > 100 else output_msg,
            "error": getattr(state, "error", None),
        }
    }


async def output_node(state: DeIdentificationState, runtime: Optional[Runtime[AgentContext]]) -> Dict[str, Any]:
    """输出节点"""
    return {"completed": True}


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
