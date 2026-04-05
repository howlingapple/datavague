#!/usr/bin/env python3
"""
BridgeClient Stub 实现

当 FastAPI 等依赖不可用时使用，提供友好的错误提示
"""

from typing import Optional, Dict, Any
from .bridge_client_abc import BridgeClientABC


class BridgeClient(BridgeClientABC):
    """BridgeClient Stub - 依赖不可用时提供降级提示"""
    
    def __init__(self, config_path: str = None):
        self.config_path = config_path
        self._error_msg = (
            "Bridge 模式需要额外依赖: fastapi, uvicorn\n"
            "请安装: pip install fastapi uvicorn\n"
            "或使用 Runtime 模式: python -m cli --mode runtime ..."
        )
    
    async def initialize(self):
        """初始化 - 抛出友好错误"""
        raise RuntimeError(self._error_msg)
    
    async def chat(self, message: str, agent_id: str = "default", 
                   session_id: str = None) -> Dict[str, Any]:
        """发送消息 - 抛出友好错误"""
        raise RuntimeError(self._error_msg)
    
    def get_status(self) -> Dict[str, Any]:
        """获取状态"""
        return {
            "initialized": False,
            "error": "依赖缺失: fastapi, uvicorn",
            "config_path": self.config_path,
        }
    
    async def close(self):
        """关闭客户端 - 空操作"""
        pass
