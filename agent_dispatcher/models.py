#!/usr/bin/env python3
"""
统一状态模型（原生 Pydantic BaseModel）

使用 fields 作为 LangGraph 原生 channel，Annotated 指定 reducer 函数。
"""

from typing import Any, Dict, List, Literal, Optional, Annotated
from pydantic import BaseModel, Field, ConfigDict


def _merge_dicts(old: Dict[str, Any], new: Dict[str, Any]) -> Dict[str, Any]:
    """字典合并 reducer：保留旧字段，覆盖/新增新字段。"""
    return {**old, **new}


class EntityInfo(BaseModel):
    type: str
    value: str
    position: Dict[str, Any] = Field(default_factory=dict)
    confidence: float = 0.0
    modality: str = "text"


class MaskingPlanItem(BaseModel):
    entity: EntityInfo
    strategy: str
    config: Dict[str, Any] = Field(default_factory=dict)


class DeIdentificationState(BaseModel):
    """PII 脱敏工作流状态（字段即原生 channel）"""

    model_config = ConfigDict(extra="allow", validate_assignment=True)

    session_id: str = ""
    input_message: str = ""
    input_metadata: Annotated[Dict[str, Any], _merge_dicts] = Field(default_factory=dict)

    detection_status: Literal["pending", "processing", "completed", "skipped"] = "pending"
    entity_list: List[EntityInfo] = Field(default_factory=list)
    detection_metadata: Annotated[Dict[str, Any], _merge_dicts] = Field(default_factory=dict)

    policy_status: Literal["pending", "completed", "skipped"] = "pending"
    masking_plan: List[MaskingPlanItem] = Field(default_factory=list)

    transformation_status: Literal["pending", "processing", "completed", "skipped"] = "pending"
    transformation_metadata: Annotated[Dict[str, Any], _merge_dicts] = Field(default_factory=dict)
    output_message: Optional[str] = None

    audit_log: Annotated[Dict[str, Any], _merge_dicts] = Field(default_factory=dict)
    error: Optional[str] = None
    completed: bool = False


class WorkflowState(BaseModel):
    """通用工作流状态（字段即原生 channel）"""

    model_config = ConfigDict(extra="allow", validate_assignment=True)

    input: str = ""
    output: str = ""
    steps: Annotated[Dict[str, Dict[str, Any]], _merge_dicts] = Field(default_factory=dict)
    current_step: str = ""
    error: Optional[str] = None
    completed: bool = False
    session_id: Optional[str] = None
    agent_id: Optional[str] = None
    should_retry: bool = False
    metadata: Annotated[Dict[str, Any], _merge_dicts] = Field(default_factory=dict)
