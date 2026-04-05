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


class AgentGraphState(TypedDict):
    """Agent 图状态"""
    # 请求信息
    request: Dict[str, Any]
    
    # Session 信息
    session_key: Optional[str]
    session_id: Optional[str]
    session_entry: Optional[Dict]
    
    # 处理状态
    message: str
    agent_id: Optional[str]
    
    # PII 处理
    detection_result: Optional[Dict]
    masking_result: Optional[Dict]
    
    # 执行控制
    retry_count: int
    max_retries: int
    should_retry: bool
    
    # 结果
    output: Optional[str]
    error: Optional[Dict]
    completed: bool
    
    # 元数据
    started_at: int
    ended_at: Optional[int]
    metadata: Annotated[Dict[str, Any], operator.or_]


# ============ 4. 图节点实现 ============

class AgentGraphNodes:
    """Agent 图节点 - 实现完整的 Agent 处理流程"""
    
    def __init__(
        self,
        registry: AgentRegistry,
        session_manager: SessionManager,
        agent_factory: Optional[Callable[[str], Any]] = None
    ):
        self.registry = registry
        self.session_manager = session_manager
        self.agent_factory = agent_factory
        
        # 重置命令正则
        self.RESET_COMMAND_RE = re.compile(r'^/(new|reset)(?:\s+([\s\S]*))?$', re.IGNORECASE)
    
    async def validate_request(self, state: AgentGraphState) -> AgentGraphState:
        """验证请求节点"""
        request = state["request"]
        message = request.get("message", "").strip()
        
        if not message:
            return {
                **state,
                "error": error_shape(ErrorCodes.INVALID_REQUEST, "message is required"),
                "completed": True,
                "ended_at": int(time.time() * 1000)
            }
        
        return {
            **state,
            "message": message,
            "started_at": int(time.time() * 1000)
        }
    
    async def check_idempotency(self, state: AgentGraphState) -> AgentGraphState:
        """幂等性检查节点"""
        request = state["request"]
        idem_key = request.get("idempotency_key") or f"agent:{state['message'][:50]}"
        
        # TODO: 实现缓存检查
        # 这里可以接入 Redis 等缓存
        
        return state
    
    async def resolve_session(self, state: AgentGraphState) -> AgentGraphState:
        """解析 Session 节点"""
        request = state["request"]
        session_key = request.get("session_key")
        session_id = request.get("session_id")
        agent_id = request.get("agent_id") or "default-agent"
        
        session_entry = None
        
        if session_key:
            session_entry = self.session_manager.load_session(session_key)
            if session_entry:
                session_id = session_entry.session_id
                session_key = session_entry.session_key
        
        # 如果没有 session，创建默认 session
        if not session_key:
            session_key = f"agent:{agent_id}:default"
            session_entry = self.session_manager.load_session(session_key)
            
            if not session_entry:
                session_entry = self.session_manager.create_session(
                    agent_id=agent_id,
                    session_key=session_key
                )
                session_id = session_entry.session_id
        
        return {
            **state,
            "session_key": session_key,
            "session_id": session_id,
            "session_entry": session_entry.to_dict() if session_entry else None,
            "agent_id": agent_id
        }
    
    async def handle_reset_command(self, state: AgentGraphState) -> AgentGraphState:
        """处理重置命令节点"""
        message = state["message"]
        session_key = state["session_key"]
        
        reset_match = self.RESET_COMMAND_RE.match(message)
        if reset_match and session_key:
            reset_reason = "new" if reset_match.group(1).lower() == "new" else "reset"
            
            # 执行重置
            new_key = self.session_manager.reset_session(session_key, reset_reason)
            
            if new_key:
                # 重新加载 session
                session_entry = self.session_manager.load_session(new_key)
                
                # 重置后的消息
                post_reset_message = reset_match.group(2) or ""
                if post_reset_message:
                    message = post_reset_message.strip()
                else:
                    # 返回重置提示
                    return {
                        **state,
                        "output": "会话已重置。请开始新的对话。",
                        "completed": True,
                        "ended_at": int(time.time() * 1000),
                        "session_key": new_key,
                        "session_entry": session_entry.to_dict() if session_entry else None
                    }
                
                return {
                    **state,
                    "message": message,
                    "session_key": new_key,
                    "session_id": session_entry.session_id if session_entry else state["session_id"],
                    "session_entry": session_entry.to_dict() if session_entry else None
                }
        
        return state
    
    async def detect_agent(self, state: AgentGraphState) -> AgentGraphState:
        """Agent 检测/路由节点"""
        agent_id = state["agent_id"]
        
        if not agent_id:
            return {
                **state,
                "error": error_shape(ErrorCodes.INVALID_REQUEST, "agent_id is required"),
                "completed": True,
                "ended_at": int(time.time() * 1000)
            }
        
        agent_info = self.registry.get(agent_id)
        if not agent_info:
            return {
                **state,
                "error": error_shape(ErrorCodes.NOT_FOUND, f"Agent not found: {agent_id}"),
                "completed": True,
                "ended_at": int(time.time() * 1000)
            }
        
        if not agent_info.is_available():
            return {
                **state,
                "error": error_shape(ErrorCodes.UNAVAILABLE, f"Agent unavailable: {agent_id}"),
                "completed": True,
                "ended_at": int(time.time() * 1000)
            }
        
        return state
    
    async def execute_agent(self, state: AgentGraphState) -> AgentGraphState:
        """
        执行 Agent 节点
        
        通过 Runtime Bridge 调用 Agent Runtime 层
        保持调度层与执行层的清晰边界
        """
        agent_id = state["agent_id"]
        message = state["message"]
        session_key = state["session_key"]
        
        print(f"[DEBUG] execute_agent: agent_id={agent_id}, message={message[:50]}...")
        
        try:
            # 导入 Runtime Bridge
            from .runtime_bridge import ExecutionRequest, get_runtime_bridge
            
            # 构建执行请求
            request = ExecutionRequest(
                message=message,
                agent_id=agent_id,
                session_key=session_key,
                session_id=state.get("session_id"),
                enable_tools=True,
                enable_memory=True,
            )
            
            # 通过 Bridge 调用 Agent Runtime 层
            bridge = get_runtime_bridge()
            result = await bridge.execute(request)
            
            if result.success:
                # 解析 <think> 标签内容
                parsed_content = parse_model_output(result.content)
                return {
                    **state,
                    "output": parsed_content,
                    "completed": True,
                    "ended_at": int(time.time() * 1000),
                    "metadata": {
                        "agent_id": agent_id,
                        "session_key": session_key,
                        "tool_calls": result.tool_calls,
                        "tool_results": result.tool_results,
                        "usage": {
                            "prompt_tokens": result.prompt_tokens,
                            "completion_tokens": result.completion_tokens,
                        }
                    }
                }
            else:
                return {
                    **state,
                    "error": error_shape(ErrorCodes.UNAVAILABLE, result.error_message),
                    "should_retry": state["retry_count"] < state["max_retries"],
                    "ended_at": int(time.time() * 1000)
                }
        
        except Exception as e:
            return {
                **state,
                "error": error_shape(ErrorCodes.UNAVAILABLE, str(e)),
                "should_retry": state["retry_count"] < state["max_retries"],
                "ended_at": int(time.time() * 1000)
            }
    
    async def _execute_pii_workflow(self, state: AgentGraphState) -> AgentGraphState:
        """执行 PII 处理工作流"""
        message = state["message"]
        
        # 1. 检测 PII
        detection_prompt = f"""请分析以下内容，识别其中的个人信息（PII）：

内容：
{message}

请按JSON格式返回：
{{
    "regions": [
        {{"start": 0, "end": 2, "type": "name", "confidence": 0.95}}
    ],
    "data_type": "text"
}}"""
        
        # 模拟检测结果（实际应调用模型）
        detection_result = self._mock_detect_pii(message)
        
        # 2. 脱敏处理
        if detection_result["regions"]:
            masking_prompt = f"""请对以下内容脱敏：

原始内容：{message}
PII区域：{json.dumps(detection_result["regions"])}

请返回脱敏后的内容。"""
            
            # 模拟脱敏结果
            masked_content = self._mock_mask_pii(message, detection_result["regions"])
            
            return {
                **state,
                "detection_result": detection_result,
                "masking_result": {
                    "original": message,
                    "masked": masked_content,
                    "applied_rules": ["pii_masking"]
                },
                "output": masked_content,
                "completed": True,
                "ended_at": int(time.time() * 1000),
                "metadata": {
                    "regions": detection_result["regions"],
                    "data_type": detection_result["data_type"]
                }
            }
        else:
            # 没有检测到 PII
            return {
                **state,
                "detection_result": detection_result,
                "output": message,
                "completed": True,
                "ended_at": int(time.time() * 1000),
                "metadata": {
                    "regions": [],
                    "data_type": "text"
                }
            }
    
    def _mock_detect_pii(self, content: str) -> Dict:
        """模拟 PII 检测"""
        regions = []
        
        # 简单规则检测
        import re
        
        # 手机号
        phone_pattern = r'1[3-9]\d{9}'
        for match in re.finditer(phone_pattern, content):
            regions.append({
                "start": match.start(),
                "end": match.end(),
                "type": "phone",
                "confidence": 0.95
            })
        
        # 身份证号
        id_pattern = r'\d{17}[\dXx]|\d{15}'
        for match in re.finditer(id_pattern, content):
            if len(match.group()) in [15, 18]:
                regions.append({
                    "start": match.start(),
                    "end": match.end(),
                    "type": "id_card",
                    "confidence": 0.9
                })
        
        # 姓名（简单规则：2-4个汉字）
        name_pattern = r'[\u4e00-\u9fa5]{2,4}'
        for match in re.finditer(name_pattern, content):
            # 排除常见非姓名词汇
            word = match.group()
            if word not in ["手机", "号码", "身份", "证号"]:
                regions.append({
                    "start": match.start(),
                    "end": match.end(),
                    "type": "name",
                    "confidence": 0.7
                })
                break  # 只取第一个
        
        return {
            "regions": regions,
            "data_type": "text",
            "raw_output": ""
        }
    
    def _mock_mask_pii(self, content: str, regions: List[Dict]) -> str:
        """模拟 PII 脱敏"""
        result = content
        
        # 按位置倒序处理，避免位置偏移
        for region in sorted(regions, key=lambda x: x["start"], reverse=True):
            start = region["start"]
            end = region["end"]
            pii_type = region["type"]
            
            original = content[start:end]
            
            if pii_type == "phone":
                masked = original[:3] + "****" + original[-4:]
            elif pii_type == "id_card":
                masked = original[:6] + "********" + original[-4:]
            elif pii_type == "name":
                masked = original[0] + "*" * (len(original) - 1)
            else:
                masked = "*" * len(original)
            
            result = result[:start] + masked + result[end:]
        
        return result
    
    async def handle_retry(self, state: AgentGraphState) -> AgentGraphState:
        """重试处理节点"""
        if not state.get("should_retry"):
            return state
        
        retry_count = state["retry_count"]
        max_retries = state["max_retries"]
        
        if retry_count >= max_retries:
            return {
                **state,
                "should_retry": False,
                "error": error_shape(ErrorCodes.UNAVAILABLE, "Max retries exceeded"),
                "completed": True
            }
        
        # 增加重试计数，重置状态
        return {
            **state,
            "retry_count": retry_count + 1,
            "should_retry": False,
            "error": None
        }
    
    async def finalize(self, state: AgentGraphState) -> AgentGraphState:
        """最终化节点"""
        if not state.get("ended_at"):
            state["ended_at"] = int(time.time() * 1000)
        
        # 更新 session
        if state.get("session_key"):
            self.session_manager.add_message(
                state["session_key"],
                "user" if state.get("error") else "assistant",
                state.get("message", ""),
                {"output": state.get("output")}
            )
        
        return state


# ============ 5. Graph 构建 ============

class AgentGraphOrchestrator:
    """Agent 图编排器"""
    
    def __init__(
        self,
        registry: Optional[AgentRegistry] = None,
        session_manager: Optional[SessionManager] = None
    ):
        self.registry = registry or AgentRegistry()
        self.session_manager = session_manager or SessionManager()
        self.nodes = AgentGraphNodes(self.registry, self.session_manager)
        self.graph = self._build_graph()
    
    def _build_graph(self) -> Optional[Any]:
        """构建 LangGraph 工作流"""
        if not LANGGRAPH_AVAILABLE:
            return None
        
        workflow = StateGraph(AgentGraphState)
        
        # 添加节点
        workflow.add_node("validate", self.nodes.validate_request)
        workflow.add_node("idempotency", self.nodes.check_idempotency)
        workflow.add_node("resolve_session", self.nodes.resolve_session)
        workflow.add_node("handle_reset", self.nodes.handle_reset_command)
        workflow.add_node("detect_agent", self.nodes.detect_agent)
        workflow.add_node("execute", self.nodes.execute_agent)
        workflow.add_node("retry", self.nodes.handle_retry)
        workflow.add_node("finalize", self.nodes.finalize)
        
        # 定义边
        workflow.set_entry_point("validate")
        workflow.add_edge("validate", "idempotency")
        workflow.add_edge("idempotency", "resolve_session")
        workflow.add_edge("resolve_session", "handle_reset")
        workflow.add_edge("handle_reset", "detect_agent")
        workflow.add_edge("detect_agent", "execute")
        
        # 条件边：需要重试
        workflow.add_conditional_edges(
            "execute",
            lambda state: "retry" if state.get("should_retry") and not state.get("completed") else "finalize"
        )
        workflow.add_edge("retry", "execute")
        
        # 条件边：重试次数超限
        workflow.add_conditional_edges(
            "retry",
            lambda state: "finalize" if state.get("error") else "execute"
        )
        
        workflow.add_edge("finalize", END)
        
        # 编译
        checkpointer = MemorySaver()
        return workflow.compile(checkpointer=checkpointer)
    
    async def process(self, request: AgentRequest) -> Dict[str, Any]:
        """处理请求"""
        print(f"[DEBUG] AgentGraphOrchestrator.process: message={request.message[:50]}...")
        
        if not self.graph:
            return {
                "ok": False,
                "error": error_shape(ErrorCodes.UNAVAILABLE, "LangGraph not available")
            }
        
        # 初始状态
        initial_state: AgentGraphState = {
            "request": {
                "message": request.message,
                "agent_id": request.agent_id,
                "session_key": request.session_key,
                "session_id": request.session_id,
                "idempotency_key": request.idempotency_key,
                "timeout": request.timeout
            },
            "session_key": None,
            "session_id": None,
            "session_entry": None,
            "message": "",
            "agent_id": request.agent_id,
            "detection_result": None,
            "masking_result": None,
            "retry_count": 0,
            "max_retries": 2,
            "should_retry": False,
            "output": None,
            "error": None,
            "completed": False,
            "started_at": 0,
            "ended_at": None,
            "metadata": {}
        }
        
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
        session_manager: Optional[SessionManager] = None
    ):
        self.registry = registry or AgentRegistry()
        self.session_manager = session_manager or SessionManager()
        self.orchestrator = AgentGraphOrchestrator(self.registry, self.session_manager)
        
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
