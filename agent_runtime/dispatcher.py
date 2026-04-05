#!/usr/bin/env python3
"""
Agent 调度器 (Agent Dispatcher)

核心调度逻辑，实现：
- dispatchAgentHook: 调度 Agent 执行
- dispatchWakeHook: 调度唤醒
- 运行上下文管理
- 事件流推送

参考 OpenClaw 的 agentCommandFromIngress。
"""

import uuid
import time
import asyncio
from typing import Optional, Dict, Any, List, Callable, AsyncGenerator
from dataclasses import dataclass, field
from enum import Enum
from concurrent.futures import ThreadPoolExecutor

from .run_context import RunContext, RunStatus
from .event_stream import EventStream, EventType


class DispatchMode(str, Enum):
    """调度模式"""
    SYNC = "sync"      # 同步执行
    ASYNC = "async"    # 异步执行


@dataclass
class DispatchResult:
    """调度结果"""
    run_id: str
    accepted: bool
    error: Optional[str] = None


@dataclass
class AgentPayload:
    """Agent 请求参数"""
    message: str
    agent_id: Optional[str] = None
    session_key: Optional[str] = None
    wake_mode: Optional[str] = None
    deliver: bool = False
    channel: Optional[str] = None
    to: Optional[str] = None
    model: Optional[str] = None
    thinking: Optional[str] = None
    timeout_seconds: int = 300
    name: str = "Hook"
    allow_unsafe_external_content: bool = False
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "AgentPayload":
        """从字典创建"""
        return cls(
            message=data.get("message", ""),
            agent_id=data.get("agent_id") or data.get("agentId"),
            session_key=data.get("session_key") or data.get("sessionKey"),
            wake_mode=data.get("wake_mode") or data.get("wakeMode"),
            deliver=data.get("deliver", False),
            channel=data.get("channel"),
            to=data.get("to"),
            model=data.get("model"),
            thinking=data.get("thinking"),
            timeout_seconds=data.get("timeout_seconds") or data.get("timeoutSeconds") or 300,
            name=data.get("name", "Hook"),
            allow_unsafe_external_content=data.get("allow_unsafe_external_content") or data.get("allowUnsafeExternalContent", False)
        )


@dataclass
class WakePayload:
    """Wake 请求参数"""
    text: str
    mode: str = "now"


class AgentDispatcher:
    """
    Agent 调度器
    
    负责：
    1. 接收网关层转发的请求
    2. 创建和管理运行上下文
    3. 调度 Agent 执行
    4. 推送事件流到客户端
    """
    
    def __init__(
        self,
        max_concurrent_runs: int = 10,
        executor: Optional[ThreadPoolExecutor] = None
    ):
        self.max_concurrent_runs = max_concurrent_runs
        self.executor = executor or ThreadPoolExecutor(max_workers=max_concurrent_runs)
        
        # 运行上下文管理
        self._runs: Dict[str, RunContext] = {}
        self._runs_lock = asyncio.Lock()
        
        # 事件流管理
        self._event_streams: Dict[str, EventStream] = {}
        
        # Agent 工厂（由外部设置）
        self._agent_factory: Optional[Callable[[], Any]] = None
        
        # 会话管理器（由外部设置）
        self._session_manager: Optional[Any] = None
    
    def set_agent_factory(self, factory: Callable[[], Any]):
        """设置 Agent 工厂"""
        self._agent_factory = factory
    
    def set_session_manager(self, manager: Any):
        """设置会话管理器"""
        self._session_manager = manager
    
    def dispatch_agent(self, payload: Dict[str, Any]) -> str:
        """
        调度 Agent 执行（网关层调用）
        
        Args:
            payload: Agent 请求参数
            
        Returns:
            run_id: 运行 ID
        """
        # 解析参数
        agent_payload = AgentPayload.from_dict(payload)
        
        # 生成运行 ID
        run_id = self._generate_run_id()
        
        # 创建运行上下文
        run_ctx = RunContext(
            run_id=run_id,
            payload=agent_payload,
            created_at=int(time.time() * 1000)
        )
        
        # 存储运行上下文
        asyncio.create_task(self._store_run(run_ctx))
        
        # 启动 Agent 执行
        asyncio.create_task(self._execute_agent(run_ctx))
        
        return run_id
    
    def dispatch_wake(self, payload: Dict[str, Any]):
        """
        调度唤醒（网关层调用）
        
        Args:
            payload: Wake 请求参数
        """
        wake_payload = WakePayload(
            text=payload.get("text", ""),
            mode=payload.get("mode", "now")
        )
        
        # 处理唤醒
        asyncio.create_task(self._handle_wake(wake_payload))
    
    async def _store_run(self, run_ctx: RunContext):
        """存储运行上下文"""
        async with self._runs_lock:
            self._runs[run_ctx.run_id] = run_ctx
    
    async def _execute_agent(self, run_ctx: RunContext):
        """执行 Agent"""
        try:
            run_ctx.status = RunStatus.RUNNING
            run_ctx.started_at = int(time.time() * 1000)
            
            # 创建事件流
            event_stream = EventStream(run_ctx.run_id)
            self._event_streams[run_ctx.run_id] = event_stream
            
            # 推送开始事件
            await event_stream.emit(EventType.RUN_START, {
                "runId": run_ctx.run_id,
                "agentId": run_ctx.payload.agent_id or "default",
                "message": run_ctx.payload.message
            })
            
            # 获取或创建会话
            session_key = run_ctx.payload.session_key or run_ctx.run_id
            
            # 执行 Agent
            if self._agent_factory:
                agent = self._agent_factory()
                
                # 执行 Agent 并收集事件
                async for event in self._run_agent(agent, run_ctx):
                    await event_stream.emit(event["type"], event["data"])
            else:
                # 没有 Agent 工厂，返回错误
                await event_stream.emit(EventType.ERROR, {
                    "error": "Agent factory not configured"
                })
            
            # 完成
            run_ctx.status = RunStatus.COMPLETED
            run_ctx.completed_at = int(time.time() * 1000)
            
            await event_stream.emit(EventType.RUN_COMPLETE, {
                "runId": run_ctx.run_id,
                "durationMs": run_ctx.get_duration_ms()
            })
            
        except Exception as e:
            run_ctx.status = RunStatus.FAILED
            run_ctx.error = str(e)
            
            if run_ctx.run_id in self._event_streams:
                await self._event_streams[run_ctx.run_id].emit(EventType.ERROR, {
                    "error": str(e)
                })
        
        finally:
            # 清理
            run_ctx.ended_at = int(time.time() * 1000)
    
    async def _run_agent(
        self,
        agent: Any,
        run_ctx: RunContext
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """
        运行 Agent
        
        生成事件流。
        """
        # 这里调用实际的 Agent 执行
        # 返回的事件包括：
        # - THINKING: 思考过程
        # - TOOL_CALL: 工具调用
        # - TOOL_RESULT: 工具结果
        # - MESSAGE: 消息输出
        
        try:
            # 调用 Agent 的 run 方法
            if hasattr(agent, 'run'):
                result = agent.run(run_ctx.payload.message)
                
                yield {
                    "type": EventType.MESSAGE,
                    "data": {
                        "content": result,
                        "runId": run_ctx.run_id
                    }
                }
            else:
                yield {
                    "type": EventType.ERROR,
                    "data": {
                        "error": "Agent does not have run method"
                    }
                }
        
        except Exception as e:
            yield {
                "type": EventType.ERROR,
                "data": {
                    "error": str(e)
                }
            }
    
    async def _handle_wake(self, payload: WakePayload):
        """处理唤醒"""
        # 唤醒逻辑
        print(f"[Wake] {payload.mode}: {payload.text}")
    
    def _generate_run_id(self) -> str:
        """生成运行 ID"""
        return f"run_{uuid.uuid4().hex[:16]}"
    
    async def get_run_status(self, run_id: str) -> Optional[Dict[str, Any]]:
        """获取运行状态"""
        async with self._runs_lock:
            run_ctx = self._runs.get(run_id)
            if run_ctx:
                return run_ctx.to_dict()
            return None
    
    async def get_event_stream(self, run_id: str) -> Optional[EventStream]:
        """获取事件流"""
        return self._event_streams.get(run_id)
    
    async def wait_for_run(self, run_id: str, timeout: float = 300.0) -> Optional[RunContext]:
        """等待运行完成"""
        start_time = time.time()
        
        while time.time() - start_time < timeout:
            async with self._runs_lock:
                run_ctx = self._runs.get(run_id)
                if run_ctx and run_ctx.is_terminal():
                    return run_ctx
            
            await asyncio.sleep(0.1)
        
        return None
    
    async def cleanup_run(self, run_id: str):
        """清理运行上下文"""
        async with self._runs_lock:
            if run_id in self._runs:
                del self._runs[run_id]
        
        if run_id in self._event_streams:
            del self._event_streams[run_id]
    
    def get_stats(self) -> Dict[str, Any]:
        """获取调度器统计"""
        total = len(self._runs)
        running = sum(1 for r in self._runs.values() if r.status == RunStatus.RUNNING)
        completed = sum(1 for r in self._runs.values() if r.status == RunStatus.COMPLETED)
        failed = sum(1 for r in self._runs.values() if r.status == RunStatus.FAILED)
        
        return {
            "totalRuns": total,
            "running": running,
            "completed": completed,
            "failed": failed,
            "maxConcurrent": self.max_concurrent_runs
        }
