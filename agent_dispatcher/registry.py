#!/usr/bin/env python3
"""
Agent 注册中心 (Agent Registry)

管理所有可用的 Agent：
- Agent 注册/注销
- Agent 信息查询
- Agent 健康状态跟踪
"""

import time
from typing import Dict, List, Optional, Any, Callable
from dataclasses import dataclass, field
from enum import Enum
import threading


class AgentStatus(str, Enum):
    """Agent 状态"""
    HEALTHY = "healthy"
    UNHEALTHY = "unhealthy"
    DEGRADED = "degraded"
    OFFLINE = "offline"


@dataclass
class AgentInfo:
    """Agent 信息"""
    agent_id: str
    name: str
    description: str
    version: str = "1.0.0"
    
    # 路由匹配规则
    tags: List[str] = field(default_factory=list)
    capabilities: List[str] = field(default_factory=list)
    
    # 执行配置
    max_concurrent: int = 5
    timeout_seconds: int = 300
    
    # 健康状态
    status: AgentStatus = AgentStatus.HEALTHY
    last_heartbeat: int = 0
    failure_count: int = 0
    success_count: int = 0
    
    # 负载信息
    current_load: int = 0
    total_requests: int = 0
    
    # Agent 工厂函数（用于创建 Agent 实例）
    factory: Optional[Callable[[], Any]] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "agentId": self.agent_id,
            "name": self.name,
            "description": self.description,
            "version": self.version,
            "tags": self.tags,
            "capabilities": self.capabilities,
            "status": self.status.value,
            "load": {
                "current": self.current_load,
                "max": self.max_concurrent,
                "utilization": round(self.current_load / self.max_concurrent * 100, 2) if self.max_concurrent > 0 else 0
            },
            "stats": {
                "totalRequests": self.total_requests,
                "successCount": self.success_count,
                "failureCount": self.failure_count
            }
        }
    
    def is_available(self) -> bool:
        """是否可用"""
        return (
            self.status in [AgentStatus.HEALTHY, AgentStatus.DEGRADED]
            and self.current_load < self.max_concurrent
        )
    
    def can_handle(self, capability: str) -> bool:
        """是否能处理指定能力"""
        return capability in self.capabilities


class AgentRegistry:
    """
    Agent 注册中心
    
    单例模式管理所有 Agent。
    """
    
    _instance = None
    _lock = threading.Lock()
    
    def __new__(cls):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._initialized = False
        return cls._instance
    
    def __init__(self):
        if self._initialized:
            return
        
        self._agents: Dict[str, AgentInfo] = {}
        self._agents_lock = threading.RLock()
        self._initialized = True
    
    def register(self, agent_info: AgentInfo) -> bool:
        """
        注册 Agent
        
        Args:
            agent_info: Agent 信息
            
        Returns:
            是否注册成功
        """
        with self._agents_lock:
            if agent_info.agent_id in self._agents:
                # 已存在，更新信息
                existing = self._agents[agent_info.agent_id]
                existing.name = agent_info.name
                existing.description = agent_info.description
                existing.version = agent_info.version
                existing.tags = agent_info.tags
                existing.capabilities = agent_info.capabilities
                existing.max_concurrent = agent_info.max_concurrent
                existing.timeout_seconds = agent_info.timeout_seconds
                existing.factory = agent_info.factory
                existing.last_heartbeat = int(time.time())
                return True
            
            # 新注册
            agent_info.last_heartbeat = int(time.time())
            self._agents[agent_info.agent_id] = agent_info
            return True
    
    def unregister(self, agent_id: str) -> bool:
        """
        注销 Agent
        
        Args:
            agent_id: Agent ID
            
        Returns:
            是否注销成功
        """
        with self._agents_lock:
            if agent_id in self._agents:
                del self._agents[agent_id]
                return True
            return False
    
    def get(self, agent_id: str) -> Optional[AgentInfo]:
        """
        获取 Agent 信息
        
        Args:
            agent_id: Agent ID
            
        Returns:
            Agent 信息
        """
        with self._agents_lock:
            return self._agents.get(agent_id)
    
    def list_all(self) -> List[AgentInfo]:
        """
        获取所有 Agent
        
        Returns:
            Agent 列表
        """
        with self._agents_lock:
            return list(self._agents.values())
    
    def list_available(self) -> List[AgentInfo]:
        """
        获取可用 Agent
        
        Returns:
            可用 Agent 列表
        """
        with self._agents_lock:
            return [a for a in self._agents.values() if a.is_available()]
    
    def find_by_capability(self, capability: str) -> List[AgentInfo]:
        """
        按能力查找 Agent
        
        Args:
            capability: 能力名称
            
        Returns:
            匹配的 Agent 列表
        """
        with self._agents_lock:
            return [
                a for a in self._agents.values()
                if a.can_handle(capability) and a.is_available()
            ]
    
    def find_by_tags(self, tags: List[str]) -> List[AgentInfo]:
        """
        按标签查找 Agent
        
        Args:
            tags: 标签列表
            
        Returns:
            匹配的 Agent 列表
        """
        with self._agents_lock:
            return [
                a for a in self._agents.values()
                if any(t in a.tags for t in tags) and a.is_available()
            ]
    
    def update_status(self, agent_id: str, status: AgentStatus):
        """更新 Agent 状态"""
        with self._agents_lock:
            if agent_id in self._agents:
                self._agents[agent_id].status = status
                self._agents[agent_id].last_heartbeat = int(time.time())
    
    def record_heartbeat(self, agent_id: str):
        """记录心跳"""
        with self._agents_lock:
            if agent_id in self._agents:
                self._agents[agent_id].last_heartbeat = int(time.time())
    
    def increment_load(self, agent_id: str) -> bool:
        """增加负载"""
        with self._agents_lock:
            if agent_id in self._agents:
                agent = self._agents[agent_id]
                if agent.current_load < agent.max_concurrent:
                    agent.current_load += 1
                    agent.total_requests += 1
                    return True
            return False
    
    def decrement_load(self, agent_id: str):
        """减少负载"""
        with self._agents_lock:
            if agent_id in self._agents:
                agent = self._agents[agent_id]
                agent.current_load = max(0, agent.current_load - 1)
    
    def record_success(self, agent_id: str):
        """记录成功"""
        with self._agents_lock:
            if agent_id in self._agents:
                self._agents[agent_id].success_count += 1
                self._agents[agent_id].failure_count = max(0, self._agents[agent_id].failure_count - 1)
    
    def record_failure(self, agent_id: str):
        """记录失败"""
        with self._agents_lock:
            if agent_id in self._agents:
                self._agents[agent_id].failure_count += 1
                # 连续失败过多，标记为不健康
                if self._agents[agent_id].failure_count >= 3:
                    self._agents[agent_id].status = AgentStatus.UNHEALTHY
    
    def get_stats(self) -> Dict[str, Any]:
        """获取统计信息"""
        with self._agents_lock:
            total = len(self._agents)
            healthy = sum(1 for a in self._agents.values() if a.status == AgentStatus.HEALTHY)
            available = sum(1 for a in self._agents.values() if a.is_available())
            
            return {
                "totalAgents": total,
                "healthyAgents": healthy,
                "availableAgents": available,
                "agents": [a.to_dict() for a in self._agents.values()]
            }


# 全局注册中心实例
def get_registry() -> AgentRegistry:
    """获取全局注册中心"""
    return AgentRegistry()
