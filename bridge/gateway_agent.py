#!/usr/bin/env python3
"""
网关层与 Agent 调度层桥接

完全采用 AgentDispatcher 方案，实现：
- agent: 执行 Agent
- agent.identity.get: 获取 Agent 身份
- agent.wait: 等待执行完成

支持通道：CLI、HTTP
"""

import sys
import json
from pathlib import Path
from typing import Optional, Dict, Any, Callable
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import JSONResponse
import uvicorn

sys.path.insert(0, str(Path(__file__).parent.parent))

from gateway import GatewayServer, GatewayConfig
from agent_dispatcher import AgentHandlers, AgentRequest
from agent_dispatcher import AgentRegistry, AgentInfo
from agent_dispatcher import SessionManager


class GatewayAgentBridge:
    """
    网关-Agent 桥接器
    
    整合网关层和 Agent 调度层。
    从配置文件加载 Agents。
    """
    
    def __init__(
        self,
        gateway_config: Optional[GatewayConfig] = None
    ):
        # 网关层 - 确保使用 GatewayConfig 类型
        if gateway_config is None:
            gateway_config = GatewayConfig()
        elif isinstance(gateway_config, dict):
            # 如果是字典，转换为 GatewayConfig
            gateway_config = GatewayConfig(**gateway_config)
        
        self.gateway = GatewayServer(gateway_config)
        
        # Agent 调度层
        self.registry = AgentRegistry()
        self.session_manager = SessionManager()
        self.handlers = AgentHandlers(self.registry, self.session_manager)
        
        # 从配置加载 Agents
        self._load_agents_from_config()
        
        # 预加载模型（如果配置允许）
        self._preload_model()
        
        # 设置 Agent 工厂
        self.handlers.set_agent_factory(self._create_agent)
        
        # 设置网关路由
        self._setup_routes()
    
    def _load_agents_from_config(self):
        """
        从配置文件加载 Agent 列表并注册到 Registry
        
        预注册所有配置的 agents，供后续查询。
        """
        try:
            from config import load_config
            
            config = load_config()
            agents_config = config.agents
            
            print(f"[GatewayAgentBridge] 从配置加载 {len(agents_config.list)} 个 agents")
            
            for entry in agents_config.list:
                self.registry.register(AgentInfo(
                    agent_id=entry.id,
                    name=entry.name,
                    description=entry.description,
                    capabilities=entry.capabilities,
                ))
                print(f"[GatewayAgentBridge] 注册 agent: {entry.id}")
                
        except Exception as e:
            print(f"[GatewayAgentBridge] 从配置加载 agents 失败: {e}")
    
    def _preload_model(self):
        """预加载模型（同步等待）"""
        try:
            import asyncio
            from model.preloader import ModelPreloader

            # 检查是否应该预加载
            if not ModelPreloader.should_eager_load():
                print("[GatewayAgentBridge] 跳过模型预加载")
                return

            print("[GatewayAgentBridge] 开始预加载模型...")

            # 同步等待预加载完成
            async def do_preload():
                result = await ModelPreloader.preload()
                return result

            try:
                # 尝试获取当前事件循环
                loop = asyncio.get_running_loop()
                # 如果在事件循环中，创建任务并等待
                future = asyncio.ensure_future(do_preload())
                # 使用 run_coroutine_threadsafe 等待完成
                import concurrent.futures
                with concurrent.futures.ThreadPoolExecutor() as executor:
                    result = executor.submit(lambda: asyncio.run(do_preload())).result()
            except RuntimeError:
                # 没有运行的事件循环，直接运行
                result = asyncio.run(do_preload())

            if result.success:
                print("[GatewayAgentBridge] 模型预加载成功")
            else:
                print(f"[GatewayAgentBridge] 模型预加载失败: {result.error}")

        except Exception as e:
            print(f"[GatewayAgentBridge] 预加载模型失败: {e}")
    
    def _create_agent(self, agent_id: str):
        """
        创建 Agent 实例
        
        从配置中查找并创建对应的 Agent。
        实际 Runtime 创建由 DispatcherRuntimeBridge 处理。
        """
        # 检查 registry 中是否已注册
        agent_info = self.registry.get(agent_id)
        if agent_info:
            return agent_info
        
        # 从配置加载
        from config import load_config
        config = load_config()
        entry = config.agents.get_agent(agent_id)
        
        if entry:
            # 注册到 registry
            self.registry.register(AgentInfo(
                agent_id=entry.id,
                name=entry.name,
                description=entry.description,
                capabilities=entry.capabilities,
            ))
            return self.registry.get(agent_id)
        
        raise RuntimeError(f"Agent not found: {agent_id}")
    
    def _setup_routes(self):
        """设置 FastAPI 路由"""
        
        # POST /agent - 执行 Agent
        @self.gateway.app.post("/agent")
        async def handle_agent(request: Request):
            """处理 agent 命令"""
            try:
                body = await request.json()
                agent_request = AgentRequest.from_dict(body)
                
                # 创建响应回调
                response_data = {}
                error_data = None
                
                def respond(ok: bool, payload: Optional[Dict], error: Optional[Dict]):
                    nonlocal response_data, error_data
                    if ok:
                        response_data = payload or {}
                    else:
                        error_data = error
                
                # 处理请求
                await self.handlers.handle_agent(agent_request, respond)
                
                # 返回响应
                if error_data:
                    return JSONResponse(
                        status_code=400,
                        content={"ok": False, "error": error_data}
                    )
                
                return JSONResponse(
                    content={"ok": True, **response_data}
                )
            
            except Exception as e:
                return JSONResponse(
                    status_code=500,
                    content={"ok": False, "error": {"message": str(e)}}
                )
        
        # POST /agent/identity - 获取 Agent 身份
        @self.gateway.app.post("/agent/identity")
        async def handle_agent_identity(request: Request):
            """处理 agent.identity.get 命令"""
            try:
                body = await request.json()
                
                response_data = {}
                error_data = None
                
                def respond(ok: bool, payload: Optional[Dict], error: Optional[Dict]):
                    nonlocal response_data, error_data
                    if ok:
                        response_data = payload or {}
                    else:
                        error_data = error
                
                await self.handlers.handle_agent_identity_get(body, respond)
                
                if error_data:
                    return JSONResponse(
                        status_code=400,
                        content={"ok": False, "error": error_data}
                    )
                
                return JSONResponse(
                    content={"ok": True, **response_data}
                )
            
            except Exception as e:
                return JSONResponse(
                    status_code=500,
                    content={"ok": False, "error": {"message": str(e)}}
                )
        
        # POST /agent/wait - 等待 Agent 完成
        @self.gateway.app.post("/agent/wait")
        async def handle_agent_wait(request: Request):
            """处理 agent.wait 命令"""
            try:
                body = await request.json()
                
                response_data = {}
                error_data = None
                
                def respond(ok: bool, payload: Optional[Dict], error: Optional[Dict]):
                    nonlocal response_data, error_data
                    if ok:
                        response_data = payload or {}
                    else:
                        error_data = error
                
                await self.handlers.handle_agent_wait(body, respond)
                
                if error_data:
                    return JSONResponse(
                        status_code=400,
                        content={"ok": False, "error": error_data}
                    )
                
                return JSONResponse(
                    content={"ok": True, **response_data}
                )
            
            except Exception as e:
                return JSONResponse(
                    status_code=500,
                    content={"ok": False, "error": {"message": str(e)}}
                )
    
    def register_agent(self, agent_info: AgentInfo) -> bool:
        """
        注册 Agent
        
        Args:
            agent_info: Agent 信息
            
        Returns:
            是否成功
        """
        return self.registry.register(agent_info)
    
    def run(self):
        """启动服务"""
        print("[Bridge] Starting Gateway-Agent Bridge...")
        print(f"[Bridge] Registered agents: {len(self.registry.list_all())}")
        self.gateway.run()