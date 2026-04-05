#!/usr/bin/env python3
"""
网关服务器主入口 (Gateway Server)

实现类似 OpenClaw 的网关服务器，支持：
- HTTP 请求处理
- WebSocket 升级处理
- 阶段式请求路由
- 健康检查端点
"""

import asyncio
import time
from typing import Optional, Callable, Dict, Any, List
from dataclasses import dataclass
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response, HTTPException, Depends
from fastapi.responses import JSONResponse, PlainTextResponse
from fastapi.middleware.cors import CORSMiddleware
import uvicorn

from .router import RequestRouter, RequestStage
from .hooks.handler import HooksHandler
from .auth.rate_limit import RateLimiter
from .probes.health import HealthChecker


@dataclass
class GatewayConfig:
    """网关配置"""
    host: str = "0.0.0.0"
    port: int = 8000
    hooks_base_path: str = "/hooks"
    hooks_token: Optional[str] = None
    max_body_bytes: int = 10 * 1024 * 1024  # 10MB
    trusted_proxies: Optional[List[str]] = None
    allow_real_ip_fallback: bool = True
    rate_limit_max_attempts: int = 20
    rate_limit_window_ms: int = 60_000


class GatewayServer:
    """
    网关服务器
    
    负责：
    1. HTTP 请求接收和初步处理
    2. 请求路由到不同处理器
    3. WebSocket 连接管理
    4. 健康检查和监控
    """
    
    def __init__(self, config: Optional[GatewayConfig] = None):
        self.config = config or GatewayConfig()
        self.app = FastAPI(
            title="Agent Gateway",
            description="AI Agent 网关服务器",
            version="1.0.0"
        )
        
        # 初始化组件
        self.rate_limiter = RateLimiter(
            max_attempts=self.config.rate_limit_max_attempts,
            window_ms=self.config.rate_limit_window_ms
        )
        self.health_checker = HealthChecker()
        self.request_router = RequestRouter()
        self.hooks_handler = HooksHandler(
            base_path=self.config.hooks_base_path,
            token=self.config.hooks_token,
            max_body_bytes=self.config.max_body_bytes
        )
        
        # Agent 调度层回调（由外部设置）
        self.dispatch_agent_hook: Optional[Callable[[Dict[str, Any]], str]] = None
        self.dispatch_wake_hook: Optional[Callable[[Dict[str, Any]], None]] = None
        
        # 设置中间件和路由
        self._setup_middleware()
        self._setup_routes()
    
    def _setup_middleware(self):
        """设置中间件"""
        # CORS
        self.app.add_middleware(
            CORSMiddleware,
            allow_origins=["*"],
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )
    
    def _setup_routes(self):
        """设置路由"""
        
        # 健康检查端点
        @self.app.get("/health")
        async def health_check():
            """存活检查"""
            return {"ok": True, "status": "live"}
        
        @self.app.get("/ready")
        async def readiness_check():
            """就绪检查"""
            result = self.health_checker.get_readiness()
            status_code = 200 if result.ready else 503
            return JSONResponse(
                content=result.to_dict(),
                status_code=status_code
            )
        
        # Hooks 端点
        @self.app.post(f"{self.config.hooks_base_path}/{{path:path}}")
        async def handle_hooks(path: str, request: Request):
            """处理 Webhook 请求"""
            # 检查是否已设置调度回调
            if self.dispatch_agent_hook is None:
                raise HTTPException(
                    status_code=503,
                    detail="Agent dispatcher not initialized"
                )
            
            # 设置调度器
            self.hooks_handler.set_dispatchers(
                dispatch_agent_hook=self.dispatch_agent_hook,
                dispatch_wake_hook=self.dispatch_wake_hook
            )
            
            # 处理请求
            return await self.hooks_handler.handle_request(path, request)
        
        # 通用 Agent 调用端点
        @self.app.post("/agent")
        async def handle_agent(request: Request):
            """处理 Agent 调用请求"""
            if self.dispatch_agent_hook is None:
                raise HTTPException(
                    status_code=503,
                    detail="Agent dispatcher not initialized"
                )
            
            try:
                body = await request.json()
                run_id = self.dispatch_agent_hook(body)
                return {"ok": True, "runId": run_id, "acceptedAt": int(time.time() * 1000)}
            except Exception as e:
                raise HTTPException(status_code=400, detail=str(e))
        
        # Agent 等待端点
        @self.app.post("/agent/wait")
        async def handle_agent_wait(request: Request):
            """等待 Agent 执行完成"""
            # TODO: 实现等待逻辑
            raise HTTPException(status_code=501, detail="Not implemented")
        
        # Agent 身份端点
        @self.app.get("/agent/identity")
        async def handle_agent_identity(agent_id: Optional[str] = None):
            """获取 Agent 身份信息"""
            # TODO: 实现身份查询
            return {
                "agentId": agent_id or "default",
                "name": "PII Data Processing Agent",
                "avatar": None
            }
    
    def set_agent_dispatchers(
        self,
        dispatch_agent_hook: Callable[[Dict[str, Any]], str],
        dispatch_wake_hook: Optional[Callable[[Dict[str, Any]], None]] = None
    ):
        """
        设置 Agent 调度回调
        
        由 Agent 调度层调用，建立与网关层的连接。
        """
        self.dispatch_agent_hook = dispatch_agent_hook
        self.dispatch_wake_hook = dispatch_wake_hook
    
    def run(self):
        """启动服务器"""
        uvicorn.run(
            self.app,
            host=self.config.host,
            port=self.config.port,
            log_level="info"
        )
    
    async def run_async(self):
        """异步启动服务器"""
        config = uvicorn.Config(
            self.app,
            host=self.config.host,
            port=self.config.port,
            log_level="info"
        )
        server = uvicorn.Server(config)
        await server.serve()


# 全局网关实例（单例模式）
_gateway_instance: Optional[GatewayServer] = None


def get_gateway(config: Optional[GatewayConfig] = None) -> GatewayServer:
    """获取全局网关实例"""
    global _gateway_instance
    if _gateway_instance is None:
        _gateway_instance = GatewayServer(config)
    return _gateway_instance
