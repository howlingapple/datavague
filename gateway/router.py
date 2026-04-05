#!/usr/bin/env python3
"""
请求路由系统 (Request Router)

实现阶段式请求处理管道，参考 OpenClaw 的 runGatewayHttpRequestStages。
每个阶段按顺序执行，匹配成功即返回。
"""

from typing import Callable, List, Optional, Any, Dict
from dataclasses import dataclass
from enum import Enum
import time

from fastapi import Request, Response, HTTPException


class RouteStageName(str, Enum):
    """路由阶段名称"""
    HOOKS = "hooks"
    TOOLS_INVOKE = "tools_invoke"
    AGENT = "agent"
    HEALTH = "health"
    PLUGIN = "plugin"
    DEFAULT = "default"


@dataclass
class RequestStage:
    """请求处理阶段"""
    name: RouteStageName
    handler: Callable[[Request], Any]
    priority: int = 0  # 优先级，数字越小越先执行


@dataclass
class RouteResult:
    """路由结果"""
    matched: bool
    stage: Optional[RouteStageName] = None
    response: Optional[Any] = None
    error: Optional[str] = None


class RequestRouter:
    """
    请求路由器
    
    管理多个处理阶段，按优先级顺序执行，
    第一个匹配的阶段处理请求并返回。
    """
    
    def __init__(self):
        self.stages: List[RequestStage] = []
        self._setup_default_stages()
    
    def _setup_default_stages(self):
        """设置默认处理阶段"""
        # 阶段按优先级排序，数字越小越先执行
        self.stages = [
            RequestStage(
                name=RouteStageName.HEALTH,
                handler=self._handle_health,
                priority=0
            ),
            RequestStage(
                name=RouteStageName.HOOKS,
                handler=self._handle_hooks,
                priority=10
            ),
            RequestStage(
                name=RouteStageName.TOOLS_INVOKE,
                handler=self._handle_tools_invoke,
                priority=20
            ),
            RequestStage(
                name=RouteStageName.AGENT,
                handler=self._handle_agent,
                priority=30
            ),
            RequestStage(
                name=RouteStageName.DEFAULT,
                handler=self._handle_default,
                priority=100
            ),
        ]
        # 按优先级排序
        self.stages.sort(key=lambda s: s.priority)
    
    def add_stage(self, stage: RequestStage):
        """添加处理阶段"""
        self.stages.append(stage)
        self.stages.sort(key=lambda s: s.priority)
    
    async def route(self, request: Request) -> RouteResult:
        """
        路由请求到合适的处理阶段
        
        按顺序执行各阶段，第一个匹配的阶段处理请求。
        """
        for stage in self.stages:
            try:
                result = await stage.handler(request)
                if result is not None:
                    return RouteResult(
                        matched=True,
                        stage=stage.name,
                        response=result
                    )
            except HTTPException:
                raise
            except Exception as e:
                return RouteResult(
                    matched=False,
                    error=f"Stage {stage.name} error: {str(e)}"
                )
        
        return RouteResult(matched=False)
    
    async def _handle_health(self, request: Request) -> Optional[Any]:
        """处理健康检查请求"""
        path = request.url.path
        if path in ["/health", "/healthz", "/ready", "/readyz"]:
            return {"ok": True, "status": "live"}
        return None
    
    async def _handle_hooks(self, request: Request) -> Optional[Any]:
        """处理 Hooks 请求"""
        # 由专门的 HooksHandler 处理
        # 这里只返回 None，让后续处理器处理
        return None
    
    async def _handle_tools_invoke(self, request: Request) -> Optional[Any]:
        """处理工具调用请求"""
        path = request.url.path
        if path.startswith("/tools/"):
            # TODO: 实现工具调用处理
            raise HTTPException(status_code=501, detail="Tools invoke not implemented")
        return None
    
    async def _handle_agent(self, request: Request) -> Optional[Any]:
        """处理 Agent 请求"""
        path = request.url.path
        if path == "/agent" or path.startswith("/agent/"):
            # 由专门的 Agent 处理器处理
            return None
        return None
    
    async def _handle_default(self, request: Request) -> Optional[Any]:
        """默认处理 - 返回 404"""
        raise HTTPException(status_code=404, detail="Not Found")


class StageExecutor:
    """
    阶段执行器
    
    用于执行单个阶段的处理逻辑，支持前置和后置钩子。
    """
    
    def __init__(
        self,
        stage: RequestStage,
        pre_hooks: Optional[List[Callable]] = None,
        post_hooks: Optional[List[Callable]] = None
    ):
        self.stage = stage
        self.pre_hooks = pre_hooks or []
        self.post_hooks = post_hooks or []
    
    async def execute(self, request: Request) -> Any:
        """执行阶段处理"""
        # 执行前置钩子
        for hook in self.pre_hooks:
            await hook(request)
        
        # 执行主处理
        start_time = time.time()
        result = await self.stage.handler(request)
        duration_ms = (time.time() - start_time) * 1000
        
        # 执行后置钩子
        for hook in self.post_hooks:
            await hook(request, result, duration_ms)
        
        return result


class RoutingContext:
    """
    路由上下文
    
    在请求处理过程中传递上下文信息。
    """
    
    def __init__(self, request: Request):
        self.request = request
        self.start_time = time.time()
        self.metadata: Dict[str, Any] = {}
        self.stages_executed: List[RouteStageName] = []
    
    def set_metadata(self, key: str, value: Any):
        """设置元数据"""
        self.metadata[key] = value
    
    def get_metadata(self, key: str, default: Any = None) -> Any:
        """获取元数据"""
        return self.metadata.get(key, default)
    
    def add_executed_stage(self, stage: RouteStageName):
        """记录已执行的阶段"""
        self.stages_executed.append(stage)
    
    def get_duration_ms(self) -> float:
        """获取处理时长（毫秒）"""
        return (time.time() - self.start_time) * 1000
