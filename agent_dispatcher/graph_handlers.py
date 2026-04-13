#!/usr/bin/env python3
"""
LangGraph 版本的 Agent 命令处理器

统一使用 GraphBuilder + AgentContext 注入，彻底删除 PII/default 硬编码分支。
"""

import sys
import uuid
import time
import asyncio
from pathlib import Path
from typing import Dict, Any, Optional, Callable, Awaitable, List
from dataclasses import dataclass, field
from enum import Enum

sys.path.insert(0, str(Path(__file__).parent.parent))

try:
    from langgraph.graph import StateGraph, END
    from langgraph.checkpoint.memory import MemorySaver
    LANGGRAPH_AVAILABLE = True
except ImportError:
    LANGGRAPH_AVAILABLE = False
    print("[Warning] LangGraph not installed. Run: pip install langgraph")

from .registry import AgentRegistry, AgentInfo, AgentStatus
from .session import SessionManager, SessionEntry
from .runtime_context import AgentContext
from .models import WorkflowState, DeIdentificationState
from .graph_builder import build_workflow
from config.workflow_loader import load_workflow


# ============ 1. 错误码定义 ============

class ErrorCodes(str, Enum):
    """错误码"""
    INVALID_REQUEST = "invalid_request"
    NOT_FOUND = "not_found"
    UNAVAILABLE = "unavailable"
    TIMEOUT = "timeout"


def error_shape(code: ErrorCodes, message: str) -> Dict[str, Any]:
    """创建错误响应"""
    return {"code": code.value, "message": message}


# ============ 2. 请求/响应模型 ============

@dataclass
class AgentRequest:
    """Agent 请求参数"""
    message: str
    agent_id: Optional[str] = None
    session_key: Optional[str] = None
    session_id: Optional[str] = None
    thinking: Optional[str] = None
    deliver: bool = False
    channel: Optional[str] = None
    reply_channel: Optional[str] = None
    to: Optional[str] = None
    reply_to: Optional[str] = None
    thread_id: Optional[str] = None
    account_id: Optional[str] = None
    reply_account_id: Optional[str] = None
    extra_system_prompt: Optional[str] = None
    idempotency_key: Optional[str] = None
    timeout: Optional[int] = None
    label: Optional[str] = None
    internal_events: List[Dict] = field(default_factory=list)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "AgentRequest":
        """从字典创建"""
        return cls(
            message=data.get("message", "").strip(),
            agent_id=data.get("agentId") or data.get("agent_id"),
            session_key=data.get("sessionKey") or data.get("session_key"),
            session_id=data.get("sessionId") or data.get("session_id"),
            thinking=data.get("thinking"),
            deliver=data.get("deliver", False),
            channel=data.get("channel"),
            reply_channel=data.get("replyChannel") or data.get("reply_channel"),
            to=data.get("to"),
            reply_to=data.get("replyTo") or data.get("reply_to"),
            thread_id=data.get("threadId") or data.get("thread_id"),
            account_id=data.get("accountId") or data.get("account_id"),
            reply_account_id=data.get("replyAccountId") or data.get("reply_account_id"),
            extra_system_prompt=data.get("extraSystemPrompt") or data.get("extra_system_prompt"),
            idempotency_key=data.get("idempotencyKey") or data.get("idempotency_key"),
            timeout=data.get("timeout"),
            label=data.get("label"),
            internal_events=data.get("internalEvents") or data.get("internal_events", [])
        )


@dataclass
class AgentIdentity:
    """Agent 身份信息"""
    agent_id: str
    name: str
    description: str
    avatar: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "agentId": self.agent_id,
            "name": self.name,
            "description": self.description,
            "avatar": self.avatar
        }


# ============ 3. LangGraph 状态定义 ============
# 注意: 已统一迁移至 agent_dispatcher.models


# ============ 4. Graph 构建 ============

class AgentGraphOrchestrator:
    """Agent 图编排器 - 支持配置驱动"""

    def __init__(
        self,
        registry: Optional[AgentRegistry] = None,
        session_manager: Optional[SessionManager] = None,
        workflow_name: Optional[str] = None,
        app_config=None,
    ):
        self.registry = registry or AgentRegistry()
        self.session_manager = session_manager or SessionManager()
        self.workflow_name = workflow_name
        self.app_config = app_config
        self.graph = self._build_graph()

    def _build_graph(self) -> Optional[Any]:
        """构建 LangGraph 工作流（纯配置驱动）"""
        if not LANGGRAPH_AVAILABLE:
            return None

        if not self.workflow_name:
            raise ValueError("workflow_name is required for building graph")

        print(f"[AgentGraphOrchestrator] 使用 GraphBuilder 构建工作流: {self.workflow_name}")
        return build_workflow(self.workflow_name)

    async def process(self, request: AgentRequest) -> Dict[str, Any]:
        """处理请求"""

        if not self.graph:
            return {
                "ok": False,
                "error": error_shape(ErrorCodes.UNAVAILABLE, "LangGraph not available")
            }

        session_id = request.session_id or str(uuid.uuid4())
        config = {"configurable": {"thread_id": request.session_key or session_id}}

        wf_config = load_workflow(self.workflow_name)
        ctx = AgentContext(
            session_id=session_id,
            external_request_info={
                "message": request.message,
                "session_key": request.session_key,
                "agent_id": request.agent_id,
                "idempotency_key": request.idempotency_key,
                "timeout": request.timeout,
            },
        )

        if wf_config.state_type == "DeIdentificationState":
            initial_state = DeIdentificationState(
                session_id=session_id,
                input_message=request.message,
            )
        else:
            initial_state = WorkflowState(
                input=request.message,
                session_id=session_id,
                agent_id=request.agent_id,
            )

        try:
            final_state = await self.graph.ainvoke(initial_state, config, context=ctx)
            if isinstance(final_state, dict):
                output = final_state.get("output_message") or final_state.get("output", "")
            else:
                output = getattr(final_state, "output_message", None) or getattr(final_state, "output", "")

            if getattr(final_state, "error", None):
                return {
                    "ok": False,
                    "error": error_shape(ErrorCodes.UNAVAILABLE, getattr(final_state, "error", "")),
                    "metadata": {
                        "entity_count": len(getattr(final_state, "entity_list", [])),
                    }
                }

            return {
                "ok": True,
                "output": output,
                "session_key": request.session_key or session_id,
                "session_id": session_id,
                "metadata": {
                    "entity_count": len(getattr(final_state, "entity_list", [])),
                    "masking_applied": (
                        getattr(final_state, "transformation_status", None) == "completed"
                        and getattr(final_state, "output_message", None) != getattr(final_state, "input_message", None)
                    ),
                    "completed": getattr(final_state, "completed", False),
                }
            }

        except Exception as e:
            import traceback
            return {
                "ok": False,
                "error": error_shape(ErrorCodes.UNAVAILABLE, str(e))
            }


# ============ 5. Handlers 实现 ============

class GraphAgentHandlers:
    """
    基于 LangGraph 的 Agent Handlers
    """

    def __init__(
        self,
        registry: Optional[AgentRegistry] = None,
        session_manager: Optional[SessionManager] = None,
        workflow_name: str = "default",
    ):
        self.registry = registry or AgentRegistry()
        self.session_manager = session_manager or SessionManager()
        self.orchestrator = AgentGraphOrchestrator(
            self.registry,
            self.session_manager,
            workflow_name=workflow_name
        )

        # Agent 工厂
        self._agent_factory: Optional[Callable[[str], Any]] = None

        # 运行中的任务
        self._running_jobs: Dict[str, asyncio.Task] = {}
        self._snapshots: Dict[str, Any] = {}

    def set_agent_factory(self, factory: Callable[[str], Any]):
        """设置 Agent 工厂"""
        self._agent_factory = factory

    async def handle_agent(
        self,
        request: AgentRequest,
        respond: Callable[[bool, Optional[Dict], Optional[Dict]], None]
    ):
        """处理 agent 命令"""
        try:
            result = await self.orchestrator.process(request)

            if result["ok"]:
                respond(True, result, None)
            else:
                respond(False, None, result.get("error"))

        except Exception as e:
            respond(False, None, error_shape(ErrorCodes.UNAVAILABLE, str(e)))

    async def handle_agent_identity_get(
        self,
        params: Dict[str, Any],
        respond: Callable[[bool, Optional[Dict], Optional[Dict]], None]
    ):
        """获取 Agent 身份"""
        agent_id = params.get("agentId") or params.get("agent_id")

        if not agent_id:
            respond(False, None, error_shape(ErrorCodes.INVALID_REQUEST, "agentId is required"))
            return

        agent_info = self.registry.get(agent_id)
        if not agent_info:
            respond(False, None, error_shape(ErrorCodes.NOT_FOUND, f"Agent not found: {agent_id}"))
            return

        identity = AgentIdentity(
            agent_id=agent_info.agent_id,
            name=agent_info.name,
            description=agent_info.description
        )

        respond(True, identity.to_dict(), None)

    async def handle_agent_wait(
        self,
        params: Dict[str, Any],
        respond: Callable[[bool, Optional[Dict], Optional[Dict]], None]
    ):
        """等待 Agent 完成"""
        run_id = params.get("runId") or params.get("run_id")
        timeout = params.get("timeout", 30000)

        if not run_id:
            respond(False, None, error_shape(ErrorCodes.INVALID_REQUEST, "runId is required"))
            return

        # 检查运行状态
        snapshot = self._snapshots.get(run_id)
        if not snapshot:
            respond(False, None, error_shape(ErrorCodes.NOT_FOUND, f"Run not found: {run_id}"))
            return

        # 如果已完成，直接返回
        if snapshot.get("status") in ["completed", "error"]:
            respond(True, snapshot, None)
            return

        # 等待完成
        try:
            task = self._running_jobs.get(run_id)
            if task:
                await asyncio.wait_for(task, timeout=timeout / 1000)
                snapshot = self._snapshots.get(run_id, {})
                respond(True, snapshot, None)
            else:
                respond(False, None, error_shape(ErrorCodes.NOT_FOUND, f"Task not running: {run_id}"))

        except asyncio.TimeoutError:
            respond(False, None, error_shape(ErrorCodes.TIMEOUT, f"Wait timeout: {run_id}"))


# ============ 6. 使用示例 ============

async def example_usage():
    """使用示例"""
    handlers = GraphAgentHandlers()

    from .registry import AgentInfo
    handlers.registry.register(AgentInfo(
        agent_id="pii-agent",
        name="PII Processing Agent",
        description="处理个人信息脱敏",
        capabilities=["pii_processing"]
    ))

    request = AgentRequest(
        message="张三的手机号是13812345678，身份证号是110101199001011234",
        agent_id="pii-agent",
        session_key="test_session"
    )

    response_data = {}
    error_data = None

    def respond(ok: bool, payload: Optional[Dict], error: Optional[Dict]):
        nonlocal response_data, error_data
        if ok:
            response_data = payload or {}
        else:
            error_data = error

    await handlers.handle_agent(request, respond)

    if error_data:
        print(f"Error: {error_data}")
    else:
        print(f"Result: {response_data}")


if __name__ == "__main__":
    asyncio.run(example_usage())
