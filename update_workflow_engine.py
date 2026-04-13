import re

path = 'agent_dispatcher/workflow_engine.py'
with open(path, 'r', encoding='utf-8') as f:
    content = f.read()

# 1. Add Annotated import
content = content.replace(
    'from typing import Dict, Any, Optional, Callable, List, TypedDict',
    'from typing import Dict, Any, Optional, Callable, List, TypedDict, Annotated'
)

# 2. Define reducer helper
helper_code = '''

def _merge_dicts(old: Dict[str, Any], new: Dict[str, Any]) -> Dict[str, Any]:
    """字典合并 reducer"""
    return {**old, **new}

'''

# Insert after ExpressionEvaluator.resolve_template closing brace
pattern = r'(    @staticmethod\n    def resolve_template\(template: str, state: Dict\[str, Any\]\) -> Any:.*?        return template\n)'
match = re.search(pattern, content, re.DOTALL)
if match:
    insert_pos = match.end()
    content = content[:insert_pos] + helper_code + content[insert_pos:]

# 3. Update WorkflowState with Annotated reducers
old_state = '''class WorkflowState(TypedDict, total=False):
    """工作流状态（TypedDict，兼容 LangGraph 字段级 reducer）"""
    input: str
    output: str
    steps: Dict[str, Dict[str, Any]]
    current_step: str
    error: Optional[str]
    completed: bool
    session_id: Optional[str]
    agent_id: Optional[str]
    should_retry: bool
    metadata: Dict[str, Any]'''

new_state = '''class WorkflowState(TypedDict, total=False):
    """工作流状态（TypedDict，字段即原生 channel，带 reducer）"""
    input: str
    output: str
    steps: Annotated[Dict[str, Dict[str, Any]], _merge_dicts]
    current_step: str
    error: Optional[str]
    completed: bool
    session_id: Optional[str]
    agent_id: Optional[str]
    should_retry: bool
    metadata: Annotated[Dict[str, Any], _merge_dicts]'''

content = content.replace(old_state, new_state)

# 4. Replace ProcessNodeHandler __call__ to return partial dicts
old_handler = '''    async def __call__(
        self,
        state: WorkflowState,
        runtime: Runtime[AgentContext],
    ) -> WorkflowState:
        """执行处理（原生 Runtime[AgentContext] 注入）"""
        print(f"[ProcessNodeHandler] Executing: {self.handler_name}")

        # 记录当前步骤
        state["current_step"] = self.handler_name

        # 根据 handler_name 执行不同逻辑
        if self.handler_name == "input_node":
            state.setdefault("steps", {})
            state["steps"]["input"] = {"status": "initialized"}

        elif self.handler_name == "output_node":
            state["output"] = state.get("input", "")
            state["completed"] = True

        elif self.handler_name == "audit_node":
            state.setdefault("steps", {})
            state["steps"]["audit"] = {"status": "logged"}

        elif self.handler_name == "validate_request":
            # 验证请求 - 简化处理，直接通过
            state.setdefault("steps", {})
            state["steps"]["validate"] = {"status": "validated", "ok": True}

        elif self.handler_name == "check_idempotency":
            # 幂等性检查 - 简化处理
            state.setdefault("steps", {})
            state["steps"]["idempotency"] = {"status": "checked", "duplicate": False}

        elif self.handler_name == "resolve_session":
            # 解析会话 - 简化处理
            import uuid
            if not state.get("session_id"):
                state["session_id"] = str(uuid.uuid4())
            state.setdefault("steps", {})
            state["steps"]["resolve_session"] = {"status": "resolved", "session_id": state["session_id"]}

        elif self.handler_name == "handle_reset_command":
            # 处理重置命令 - 简化处理
            state.setdefault("steps", {})
            state["steps"]["handle_reset"] = {"status": "handled", "reset": False}

        elif self.handler_name == "detect_agent":
            # 检测 Agent 类型 - 简化处理
            state["agent_id"] = state.get("agent_id") or "default"
            state.setdefault("steps", {})
            state["steps"]["detect_agent"] = {"status": "detected", "agent_id": state["agent_id"]}

        elif self.handler_name == "execute_agent":
            # 执行 Agent - 这里应该调用实际的 Agent 执行逻辑
            state.setdefault("steps", {})
            state["steps"]["execute"] = {"status": "executing"}
            # 标记为已完成（简化版本）
            state["completed"] = True
            state["output"] = f"[执行结果] 输入: {state.get('input', '')[:50]}..."

        elif self.handler_name == "handle_retry":
            # 处理重试 - 简化处理
            state.setdefault("steps", {})
            retry_count = state["steps"].get("retry", {}).get("count", 0) + 1
            state["steps"]["retry"] = {"status": "retrying", "count": retry_count}
            state["should_retry"] = retry_count < 3  # 最多重试3次

        elif self.handler_name == "finalize":
            # 完成处理
            if not state.get("output"):
                state["output"] = state.get("input", "")
            state["completed"] = True
            state.setdefault("steps", {})
            state["steps"]["finalize"] = {"status": "finalized"}

        elif self.handler_name == "detect_pii":
            # PII 检测 - 简化处理
            import re
            entities = []
            # 简单规则检测手机号
            phone_pattern = r'1[3-9]\\d{9}'
            for match in re.finditer(phone_pattern, state.get("input", "")):
                entities.append({
                    "start": match.start(),
                    "end": match.end(),
                    "type": "phone",
                    "confidence": 0.95
                })
            state.setdefault("steps", {})
            state["steps"]["detect"] = {"status": "completed", "entities": entities}

        elif self.handler_name == "policy_node":
            # 脱敏策略匹配
            state.setdefault("steps", {})
            entities = state["steps"].get("detect", {}).get("entities", [])
            state["steps"]["policy"] = {"status": "matched", "has_entities": len(entities) > 0}

        elif self.handler_name == "transform_pii":
            # PII 脱敏转换
            state.setdefault("steps", {})
            entities = state["steps"].get("detect", {}).get("entities", [])
            result = state.get("input", "")
            # 按位置倒序处理，避免位置偏移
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

            state["output"] = result
            state["steps"]["transform"] = {"status": "completed", "masked": True}

        return state'''

new_handler = '''    async def __call__(
        self,
        state: WorkflowState,
        runtime: Runtime[AgentContext],
    ) -> Dict[str, Any]:
        """执行处理（原生 Runtime[AgentContext] 注入，返回 partial state channel）"""
        print(f"[ProcessNodeHandler] Executing: {self.handler_name}")

        updates: Dict[str, Any] = {"current_step": self.handler_name}
        steps_update: Dict[str, Any] = {}

        if self.handler_name == "input_node":
            steps_update["input"] = {"status": "initialized"}

        elif self.handler_name == "output_node":
            updates["output"] = state.get("input", "")
            updates["completed"] = True

        elif self.handler_name == "audit_node":
            steps_update["audit"] = {"status": "logged"}

        elif self.handler_name == "validate_request":
            steps_update["validate"] = {"status": "validated", "ok": True}

        elif self.handler_name == "check_idempotency":
            steps_update["idempotency"] = {"status": "checked", "duplicate": False}

        elif self.handler_name == "resolve_session":
            import uuid
            session_id = state.get("session_id") or str(uuid.uuid4())
            if not state.get("session_id"):
                updates["session_id"] = session_id
            steps_update["resolve_session"] = {"status": "resolved", "session_id": session_id}

        elif self.handler_name == "handle_reset_command":
            steps_update["handle_reset"] = {"status": "handled", "reset": False}

        elif self.handler_name == "detect_agent":
            agent_id = state.get("agent_id") or "default"
            updates["agent_id"] = agent_id
            steps_update["detect_agent"] = {"status": "detected", "agent_id": agent_id}

        elif self.handler_name == "execute_agent":
            steps_update["execute"] = {"status": "executing"}
            updates["completed"] = True
            updates["output"] = f"[执行结果] 输入: {state.get('input', '')[:50]}..."

        elif self.handler_name == "handle_retry":
            retry_count = state.get("steps", {}).get("retry", {}).get("count", 0) + 1
            steps_update["retry"] = {"status": "retrying", "count": retry_count}
            updates["should_retry"] = retry_count < 3

        elif self.handler_name == "finalize":
            if not state.get("output"):
                updates["output"] = state.get("input", "")
            updates["completed"] = True
            steps_update["finalize"] = {"status": "finalized"}

        elif self.handler_name == "detect_pii":
            import re
            entities = []
            phone_pattern = r'1[3-9]\\d{9}'
            for match in re.finditer(phone_pattern, state.get("input", "")):
                entities.append({
                    "start": match.start(),
                    "end": match.end(),
                    "type": "phone",
                    "confidence": 0.95
                })
            steps_update["detect"] = {"status": "completed", "entities": entities}

        elif self.handler_name == "policy_node":
            entities = state.get("steps", {}).get("detect", {}).get("entities", [])
            steps_update["policy"] = {"status": "matched", "has_entities": len(entities) > 0}

        elif self.handler_name == "transform_pii":
            entities = state.get("steps", {}).get("detect", {}).get("entities", [])
            result = state.get("input", "")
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
            updates["output"] = result
            steps_update["transform"] = {"status": "completed", "masked": True}

        if steps_update:
            updates["steps"] = steps_update

        return updates'''

content = content.replace(old_handler, new_handler)

with open(path, 'w', encoding='utf-8') as f:
    f.write(content)

print('workflow_engine.py updated')
