import re

path = 'agent_dispatcher/pii_pipeline.py'
with open(path, 'r', encoding='utf-8') as f:
    content = f.read()

# 1. Add Annotated import if missing
if 'from typing import Annotated' not in content:
    content = content.replace(
        'from typing import Dict, Any, List, Optional, Literal, TypedDict',
        'from typing import Dict, Any, List, Optional, Literal, TypedDict, Annotated'
    )

# 2. Insert reducer helper after imports / sys.path
helper_code = '''

def _merge_dicts(old: Dict[str, Any], new: Dict[str, Any]) -> Dict[str, Any]:
    """字典合并 reducer"""
    return {**old, **new}

'''

# Insert after the sys.path.insert line in pii_pipeline
pattern = r'(sys\.path\.insert\(0, str\(Path\(__file__\)\.parent\.parent\)\)\n)'
match = re.search(pattern, content)
if match:
    insert_pos = match.end()
    content = content[:insert_pos] + helper_code + content[insert_pos:]

# 3. Update DeIdentificationState with Annotated reducers on dict fields
old_state = '''class DeIdentificationState(TypedDict):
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
    completed: bool'''

new_state = '''class DeIdentificationState(TypedDict, total=False):
    """脱敏业务流程状态（字段即原生 channel，带 reducer）"""
    # 输入
    session_id: str
    input_message: str
    input_metadata: Annotated[Dict[str, Any], _merge_dicts]

    # 检测层
    detection_status: Literal["pending", "processing", "completed", "skipped"]
    entity_list: List[EntityInfo]
    detection_metadata: Annotated[Dict[str, Any], _merge_dicts]

    # 策略层（已弃用，保留以兼容旧检查点）
    policy_status: Literal["pending", "completed", "skipped"]
    masking_plan: List[MaskingPlanItem]

    # 转换层
    transformation_status: Literal["pending", "processing", "completed", "skipped"]
    transformation_metadata: Annotated[Dict[str, Any], _merge_dicts]
    output_message: Optional[str]

    # 审计
    audit_log: Annotated[Dict[str, Any], _merge_dicts]

    # 全局
    error: Optional[str]
    completed: bool'''

content = content.replace(old_state, new_state)

# 4. Replace each node method body to return partial dicts

# input_node
old_input = '''    async def input_node(self, state: DeIdentificationState, runtime: Runtime[AgentContext]) -> DeIdentificationState:
        """输入节点 - 初始化状态"""
        state["detection_status"] = "pending"
        state["policy_status"] = "pending"
        state["transformation_status"] = "pending"
        state["entity_list"] = []
        state["masking_plan"] = []
        state["output_message"] = None
        state["error"] = None
        state["completed"] = False
        return state'''
new_input = '''    async def input_node(self, state: DeIdentificationState, runtime: Runtime[AgentContext]) -> Dict[str, Any]:
        """输入节点 - 初始化状态（partial channel update）"""
        return {
            "detection_status": "pending",
            "policy_status": "pending",
            "transformation_status": "pending",
            "entity_list": [],
            "masking_plan": [],
            "output_message": None,
            "error": None,
            "completed": False,
        }'''
content = content.replace(old_input, new_input)

# detect_node
old_detect = '''    async def detect_node(self, state: DeIdentificationState, runtime: Runtime[AgentContext]) -> DeIdentificationState:
        """检测节点 - 调用 detector agent"""
        if not self.detector:
            state["error"] = "Detector agent not found"
            return state

        state["detection_status"] = "processing"

        try:
            # 直接传入原始消息，让 detector 基于自身 identity + pii-detector skill 工作
            result = await self.detector.run(state["input_message"], context=runtime.context)

            # 解析 pii-detector 的输出：匹配 {"markers": [...]} 格式
            content = result.content
            entity_list = []

            json_match = re.search(r\'\\{.*\\}\', content, re.DOTALL)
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

        return state'''
new_detect = '''    async def detect_node(self, state: DeIdentificationState, runtime: Runtime[AgentContext]) -> Dict[str, Any]:
        """检测节点 - 调用 detector agent（partial channel update）"""
        if not self.detector:
            return {"error": "Detector agent not found"}

        try:
            result = await self.detector.run(state["input_message"], context=runtime.context)
            content = result.content
            entity_list = []

            json_match = re.search(r\'\\{.*\\}\', content, re.DOTALL)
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
                entity_list = self._simple_parse_entities(content)

            return {
                "entity_list": entity_list,
                "detection_status": "completed",
                "detection_metadata": {
                    "raw_output": result.content,
                    "entity_count": len(entity_list),
                },
            }

        except Exception as e:
            return {
                "error": f"Detection failed: {str(e)}",
                "detection_status": "skipped",
            }'''
content = content.replace(old_detect, new_detect)

# validate_detect_node
old_val_detect = '''    async def validate_detect_node(self, state: DeIdentificationState, runtime: Runtime[AgentContext]) -> DeIdentificationState:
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
        return state'''
new_val_detect = '''    async def validate_detect_node(self, state: DeIdentificationState, runtime: Runtime[AgentContext]) -> Dict[str, Any]:
        """校验检测节点 - 验证 detector 输出是否有效（partial channel update）"""
        entities = state.get("entity_list", [])
        is_valid = False
        if entities and len(entities) > 0:
            is_valid = all(
                isinstance(e, dict) and "type" in e and "value" in e and "position" in e
                for e in entities
            )
        return {"detection_metadata": {"valid": is_valid}}'''
content = content.replace(old_val_detect, new_val_detect)

# transform_node
old_transform = '''    async def transform_node(self, state: DeIdentificationState, runtime: Runtime[AgentContext]) -> DeIdentificationState:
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
            result = await self.transformer.run(skill_input, context=runtime.context)

            # 解析输出：优先取 masked_text
            content = result.content
            output_text = content
            json_match = re.search(r\'\\{.*\\}\', content, re.DOTALL)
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

        return state'''
new_transform = '''    async def transform_node(self, state: DeIdentificationState, runtime: Runtime[AgentContext]) -> Dict[str, Any]:
        """转换节点 - 调用 transformer agent（partial channel update）"""
        if not self.transformer:
            return {"error": "Transformer agent not found"}

        if not state.get("entity_list"):
            return {
                "transformation_status": "skipped",
                "output_message": state["input_message"],
            }

        try:
            markers = []
            for e in state["entity_list"]:
                pos = e.get("position", {})
                markers.append({
                    "type": e.get("type", "unknown"),
                    "value": e.get("value", ""),
                    "position": [pos.get("start", 0), pos.get("end", 0)],
                    "confidence": e.get("confidence", 0.0),
                })

            skill_input = json.dumps({
                "text": state["input_message"],
                "markers": markers,
            }, ensure_ascii=False)

            result = await self.transformer.run(skill_input, context=runtime.context)
            content = result.content
            output_text = content
            json_match = re.search(r\'\\{.*\\}\', content, re.DOTALL)
            if json_match:
                try:
                    parsed = json.loads(json_match.group())
                    output_text = parsed.get("masked_text", content)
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
            }'''
content = content.replace(old_transform, new_transform)

# validate_transform_node
old_val_transform = '''    async def validate_transform_node(self, state: DeIdentificationState, runtime: Runtime[AgentContext]) -> DeIdentificationState:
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
                        state["error"] = f"Transform validation failed: raw value \'{val}\' still present"
                        break

        meta = state.get("transformation_metadata", {})
        meta["valid"] = is_valid
        if not is_valid:
            meta["retry_count"] = meta.get("retry_count", 0) + 1
        state["transformation_metadata"] = meta
        return state'''
new_val_transform = '''    async def validate_transform_node(self, state: DeIdentificationState, runtime: Runtime[AgentContext]) -> Dict[str, Any]:
        """校验转换节点 - 验证 transformer 输出是否有效（partial channel update）"""
        output = state.get("output_message", "")
        input_msg = state.get("input_message", "")

        is_valid = False
        error_msg = None
        if output and isinstance(output, str):
            if output.strip() and output.strip() != input_msg.strip():
                is_valid = True
                for e in state.get("entity_list", []):
                    val = e.get("value", "")
                    if val and val in output:
                        is_valid = False
                        error_msg = f"Transform validation failed: raw value \'{val}\' still present"
                        break

        meta = {"valid": is_valid}
        if not is_valid:
            meta["retry_count"] = state.get("transformation_metadata", {}).get("retry_count", 0) + 1

        updates: Dict[str, Any] = {"transformation_metadata": meta}
        if error_msg:
            updates["error"] = error_msg
        return updates'''
content = content.replace(old_val_transform, new_val_transform)

# audit_node
old_audit = '''    async def audit_node(self, state: DeIdentificationState, runtime: Runtime[AgentContext]) -> DeIdentificationState:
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
        return state'''
new_audit = '''    async def audit_node(self, state: DeIdentificationState, runtime: Runtime[AgentContext]) -> Dict[str, Any]:
        """审计节点 - 记录处理日志（partial channel update）"""
        output_msg = state.get("output_message") or ""
        input_msg = state["input_message"]
        return {
            "audit_log": {
                "session_id": state["session_id"],
                "input_preview": input_msg[:100] + "..." if len(input_msg) > 100 else input_msg,
                "entity_count": len(state.get("entity_list", [])),
                "entities": [{"type": e["type"], "value": e["value"]} for e in state.get("entity_list", [])],
                "masking_applied": state.get("transformation_status") == "completed" and output_msg != input_msg,
                "output_preview": output_msg[:100] + "..." if len(output_msg) > 100 else output_msg,
                "error": state.get("error"),
            }
        }'''
content = content.replace(old_audit, new_audit)

# output_node
old_output = '''    async def output_node(self, state: DeIdentificationState, runtime: Runtime[AgentContext]) -> DeIdentificationState:
        """输出节点 - 标记完成"""
        state["completed"] = True
        return state'''
new_output = '''    async def output_node(self, state: DeIdentificationState, runtime: Runtime[AgentContext]) -> Dict[str, Any]:
        """输出节点 - 标记完成（partial channel update）"""
        return {"completed": True}'''
content = content.replace(old_output, new_output)

with open(path, 'w', encoding='utf-8') as f:
    f.write(content)

print('pii_pipeline.py updated')
