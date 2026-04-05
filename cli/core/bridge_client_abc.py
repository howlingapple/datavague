#!/usr/bin/env python3
"""
BridgeClient 抽象基类

定义 BridgeClient 接口，与具体实现解耦
"""

from abc import ABC, abstractmethod
from typing import Optional, Dict, Any


class BridgeClientABC(ABC):
    """BridgeClient 抽象基类"""
    
    @abstractmethod
    async def initialize(self):
        """初始化客户端"""
        pass
    
    @abstractmethod
    async def chat(self, message: str, agent_id: str = "default", 
                   session_id: str = None) -> Dict[str, Any]:
        """发送消息"""
        pass
    
    @abstractmethod
    def get_status(self) -> Dict[str, Any]:
        """获取状态"""
        pass
    
    @abstractmethod
    async def close(self):
        """关闭客户端"""
        pass
