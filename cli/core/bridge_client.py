#!/usr/bin/env python3
"""
GatewayAgentBridge 客户端

通过桥接层访问完整架构
适用于验证全链路功能
"""

import sys
import asyncio
from typing import Optional, List, Dict, Any, Callable
from pathlib import Path

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from bridge import GatewayAgentBridge
from gateway import GatewayConfig
from agent_dispatcher import AgentRequest
from config.loader import load_config
from .bridge_client_abc import BridgeClientABC


class BridgeClient(BridgeClientABC):
    """GatewayAgentBridge 客户端"""
    
    def __init__(self, config_path: str = None):
        """
        初始化客户端
        
        Args:
            config_path: 配置文件路径
        """
        self.config_path = config_path
        self.bridge: Optional[GatewayAgentBridge] = None
        self._initialized = False
        
    async def initialize(self):
        """初始化 Bridge"""
        if self._initialized:
            return
            
        # 加载配置
        if self.config_path:
            config_dict = load_config(self.config_path)
            gateway_config = GatewayConfig(
                host=config_dict.get("server", {}).get("host", "0.0.0.0"),
                port=config_dict.get("server", {}).get("port", 8003),
            )
        else:
            gateway_config = GatewayConfig()
        
        self.bridge = GatewayAgentBridge(gateway_config)
        self._initialized = True
    
    async def chat(self, message: str, agent_id: str = None, 
                   session_id: str = None) -> Dict[str, Any]:
        """
        发送消息
        
        Args:
            message: 用户消息
            agent_id: Agent ID
            session_id: 会话ID（可选）
            
        Returns:
            响应字典
        """
        if not self._initialized:
            await self.initialize()
        
        # 如果没有指定 agent_id，从配置获取默认 agent
        if agent_id is None:
            agent_id = self._get_default_agent_id()
        
        try:
            print(f"[DEBUG] BridgeClient.chat: message={message[:50]}..., agent_id={agent_id}, session_id={session_id}")
            
            # 创建 AgentRequest
            request = AgentRequest(
                message=message,
                agent_id=agent_id,
                session_id=session_id
            )
            
            # 创建响应收集回调
            response_data = {}
            error_data = None
            
            def respond(ok: bool, payload: Optional[Dict], error: Optional[Dict]):
                nonlocal response_data, error_data
                print(f"[DEBUG] respond callback: ok={ok}, payload_keys={payload.keys() if payload else None}")
                if ok:
                    response_data = payload or {}
                else:
                    error_data = error
            
            # 调用 handlers 处理请求
            print(f"[DEBUG] 调用 handlers.handle_agent()")
            await self.bridge.handlers.handle_agent(request, respond)
            
            print(f"[DEBUG] handle_agent 完成: response_data={response_data}")
            
            if error_data:
                return {
                    "success": False,
                    "error": error_data.get("message", "Unknown error"),
                }
            
            return {
                "success": True,
                "content": response_data.get("output", ""),  # 使用 output 字段
                "session_id": response_data.get("session_id"),
                "agent_id": agent_id,
            }
            
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
            }
    
    def _get_default_agent_id(self) -> str:
        """从配置获取默认 agent ID"""
        try:
            from config.loader import load_config
            cfg = load_config()
            if cfg.agents and cfg.agents.default_agent_id:
                return cfg.agents.default_agent_id
            if cfg.agents and cfg.agents.list:
                return cfg.agents.list[0].id
        except Exception as e:
            print(f"[BridgeClient] 警告: 获取默认 agent 失败: {e}")
        return "main"
    
    def get_status(self) -> Dict[str, Any]:
        """获取状态"""
        if not self.bridge:
            return {"initialized": False}
        
        return {
            "initialized": True,
            "config_path": self.config_path,
            "agents_registered": len(self.bridge.registry.list_all()),
        }
    
    async def close(self):
        """关闭客户端"""
        self._initialized = False
        self.bridge = None
