#!/usr/bin/env python3
"""
LangGraph 版本的 Agent 命令处理器

完全重写，使用 LangGraph 状态机编排 Agent 执行流程
"""

import sys
import uuid
import time
import asyncio
import re
import json
import operator
from pathlib import Path
from typing import Dict, Any, Optional, Callable, Awaitable, List, TypedDict, Annotated
from dataclasses import dataclass, field
from enum import Enum
from datetime import datetime


def parse_model_output(content: str) -> str:
    """
    解析模型输出
    
    目前直接返回原始内容，完整显示给用户
    """
    if not content:
        return content
    return content.strip()

sys.path.insert(0, str(Path(__file__).parent.parent))

from pydantic import BaseModel, Field

try:
    from langgraph.graph import StateGraph, END
    from langgraph.checkpoint.memory import MemorySaver
    LANGGRAPH_AVAILABLE = True
except ImportError:
    LANGGRAPH_AVAILABLE = False
    print("[Warning] LangGraph not installed. Run: pip install langgraph")

from .registry import AgentRegistry, AgentInfo, AgentStatus
from .session import SessionManager, SessionEntry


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

class PIIRegion(BaseModel):
    """PII区域"""
    start: int = Field(..., description="起始位置")
    end: int = Field(..., description="结束位置")
    type: str = Field(..., description="PII类型")
    confidence: float = Field(..., ge=0, le=1)


class DetectionResult(BaseModel):
    """检测结果"""
    regions: List[PIIRegion] = Field(default_factory=list)
    data_type: str = "text"
    raw_output: str = ""


class MaskingResult(BaseModel):
    """脱敏结果"""
    original: str = ""
    masked: str = ""
    applied_rules: List[str] = Field(default_factory=list)


# 注意: AgentGraphState 和 AgentGraphNodes 已删除
# 现在使用 WorkflowState (来自 workflow_engine) 进行配置驱动的工作流编排


# ============ 4. Graph 构建 ============

class AgentGraphOrchestrator:
    """Agent 图编排器 - 支持配置驱动"""
    
    def __init__(
        self,
        registry: Optional[AgentRegistry] = None,
        session_manager: Optional[SessionManager] = None,
        workflow_name: Optional[str] = None,
    ):
        self.registry = registry or AgentRegistry()
        self.session_manager = session_manager or SessionManager()
        self.workflow_name = workflow_name
        self.graph = self._build_graph()
    
    def _build_graph(self) -> Optional[Any]:
        """构建 LangGraph 工作流（纯配置驱动）"""
        if not LANGGRAPH_AVAILABLE:
            return None
        
        # 必须指定工作流名称
        if not self.workflow_name:
            raise ValueError("workflow_name is required for building graph")
        
        # 所有工作流统一通过 WorkflowBuilder 从配置构建
        from .workflow_builder import build_workflow
        from config import load_config
        print(f"[AgentGraphOrchestrator] 使用 WorkflowBuilder 构建工作流: {self.workflow_name}")
        return build_workflow(self.workflow_name, load_config())
    
    def _build_from_config(self) -> Any:
        """从配置构建工作流"""
        from config.workflow_loader import load_workflow
        from .workflow_engine import ConfigurableWorkflowBuilder
        
        print(f"[AgentGraphOrchestrator] Building from config: {self.workflow_name}")
        
        # 加载配置
        config = load_workflow(self.workflow_name)
        
        # 构建工作流
        builder = ConfigurableWorkflowBuilder()
        return builder.build(config)
    
    async def process(self, request: AgentRequest) -> Dict[str, Any]:
        """处理请求"""
        print(f"[DEBUG] AgentGraphOrchestrator.process: message={request.message[:50]}...")
        
        if not self.graph:
            return {
                "ok": False,
                "error": error_shape(ErrorCodes.UNAVAILABLE, "LangGraph not available")
            }
        
        # PII 工作流使用 DeIdentificationState（真实的 AgentRuntime 调用）
        if self.workflow_name == "pii":
            from .pii_pipeline import DeIdentificationState
            
            session_id = request.session_id or str(uuid.uuid4())
            initial_state: DeIdentificationState = {
                "session_id": session_id,
                "input_message": request.message,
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
            
            config = {
                "configurable": {
                    "thread_id": request.session_key or session_id,
                }
            }
            
            try:
                print(f"[DEBUG] 开始执行 PII LangGraph...")
                final_state = await self.graph.ainvoke(initial_state, config)
                output = final_state.get("output_message", "")
                print(f"[DEBUG] PII LangGraph 执行完成: output={output[:100] if output else 'EMPTY'}...")
                
                if final_state.get("error"):
                    print(f"[DEBUG] 执行出错: {final_state.get('error')}")
                    return {
                        "ok": False,
                        "error": error_shape(ErrorCodes.UNAVAILABLE, final_state["error"]),
                        "metadata": {
                            "entity_count": len(final_state.get("entity_list", [])),
                        }
                    }
                
                return {
                    "ok": True,
                    "output": output,
                    "session_key": request.session_key or session_id,
                    "session_id": session_id,
                    "metadata": {
                        "entity_count": len(final_state.get("entity_list", [])),
                        "masking_applied": final_state.get("transformation_status") == "completed" and final_state.get("output_message") != final_state.get("input_message"),
                        "completed": final_state.get("completed", False),
                    }
                }
            
            except Exception as e:
                import traceback
                print(f"[DEBUG] PII LangGraph 执行异常: {e}\n{traceback.format_exc()}")
                return {
                    "ok": False,
                    "error": error_shape(ErrorCodes.UNAVAILABLE, str(e))
                }
        
        # 其他工作流使用 WorkflowState（配置驱动存根模式）
        from .workflow_engine import WorkflowState
        
        initial_state = WorkflowState(
            input=request.message,
            session_id=request.session_id,
            agent_id=request.agent_id,
            request={
                "message": request.message,
                "agent_id": request.agent_id,
                "session_key": request.session_key,
                "session_id": request.session_id,
                "idempotency_key": request.idempotency_key,
                "timeout": request.timeout
            }
        )
        
        # 配置 (checkpointer 需要)
        config = {
            "configurable": {
                "thread_id": request.session_key or f"thread_{int(time.time() * 1000)}",
                "checkpoint_ns": "agent_dispatcher",
                "checkpoint_id": str(uuid.uuid4())
            }
        }
        
        try:
            # 执行图
            print(f"[DEBUG] 开始执行 LangGraph...")
            final_state = await self.graph.ainvoke(initial_state, config)
            print(f"[DEBUG] LangGraph 执行完成: output={final_state.get('output', '')[:100]}...")
            
            # 构建响应
            if final_state.get("error"):
                print(f"[DEBUG] 执行出错: {final_state.get('error')}")
                return {
                    "ok": False,
                    "error": final_state["error"],
                    "metadata": final_state.get("metadata", {})
                }
            
            return {
                "ok": True,
                "output": final_state.get("output", ""),
                "session_key": final_state.get("session_key"),
                "session_id": final_state.get("session_id"),
                "metadata": {
                    **final_state.get("metadata", {}),
                    "processing_time_ms": (
                        final_state.get("ended_at", 0) - final_state.get("started_at", 0)
                    ) if final_state.get("ended_at") else None,
                    "retry_count": final_state.get("retry_count", 0)
                }
            }
        
        except Exception as e:
            return {
                "ok": False,
                "error": error_shape(ErrorCodes.UNAVAILABLE, str(e))
            }


# ============ 6. Handlers 实现 ============

class GraphAgentHandlers:
    """
    基于 LangGraph 的 Agent Handlers
    
    完全替代原有的 AgentHandlers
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
        self.orchestrator.nodes.agent_factory = factory
    
    async def handle_agent(
        self,
        request: AgentRequest,
        respond: Callable[[bool, Optional[Dict], Optional[Dict]], None]
    ):
        """处理 agent 命令"""
        try:
            print(f"[DEBUG] GraphAgentHandlers.handle_agent: message={request.message[:50]}...")
            result = await self.orchestrator.process(request)
            print(f"[DEBUG] orchestrator.process 完成: ok={result.get('ok')}, output_len={len(result.get('output', ''))}")
            
            if result["ok"]:
                respond(True, result, None)
            else:
                respond(False, None, result.get("error"))
        
        except Exception as e:
            print(f"[DEBUG] handle_agent 异常: {e}")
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


# ============ 7. 使用示例 ============

async def example_usage():
    """使用示例"""
    # 创建 handlers
    handlers = GraphAgentHandlers()
    
    # 注册 Agent
    from .registry import AgentInfo
    handlers.registry.register(AgentInfo(
        agent_id="pii-agent",
        name="PII Processing Agent",
        description="处理个人信息脱敏",
        capabilities=["pii_processing"]
    ))
    
    # 创建请求
    request = AgentRequest(
        message="张三的手机号是13812345678，身份证号是110101199001011234",
        agent_id="pii-agent",
        session_key="test_session"
    )
    
    # 处理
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
