#!/usr/bin/env python3
"""
Agent 健康检查 (Agent Health Checker)

定期检查 Agent 健康状态：
- 心跳检测
- 失败率统计
- 自动故障转移
"""

import time
import asyncio
from typing import Dict, Any, Optional, Callable
from dataclasses import dataclass

from .registry import AgentRegistry, AgentInfo, AgentStatus


@dataclass
class HealthCheckResult:
    """健康检查结果"""
    agent_id: str
    healthy: bool
    latency_ms: float
    message: str


class AgentHealthChecker:
    """
    Agent 健康检查器
    
    定期执行健康检查，更新 Agent 状态。
    """
    
    def __init__(
        self,
        registry: Optional[AgentRegistry] = None,
        check_interval_seconds: int = 30,
        failure_threshold: int = 3
    ):
        self.registry = registry or AgentRegistry()
        self.check_interval = check_interval_seconds
        self.failure_threshold = failure_threshold
        
        self._checkers: Dict[str, Callable[[AgentInfo], HealthCheckResult]] = {}
        self._running = False
        self._task: Optional[asyncio.Task] = None
    
    def register_checker(
        self,
        agent_id: str,
        checker: Callable[[AgentInfo], HealthCheckResult]
    ):
        """
        注册 Agent 检查器
        
        Args:
            agent_id: Agent ID
            checker: 检查函数
        """
        self._checkers[agent_id] = checker
    
    async def start(self):
        """启动健康检查循环"""
        if self._running:
            return
        
        self._running = True
        self._task = asyncio.create_task(self._check_loop())
    
    async def stop(self):
        """停止健康检查"""
        self._running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
    
    async def _check_loop(self):
        """检查循环"""
        while self._running:
            try:
                await self._check_all()
            except Exception as e:
                print(f"[HealthChecker] Error: {e}")
            
            await asyncio.sleep(self.check_interval)
    
    async def _check_all(self):
        """检查所有 Agent"""
        agents = self.registry.list_all()
        
        for agent in agents:
            # 检查是否有过期（超过2个检查周期没有心跳）
            if time.time() - agent.last_heartbeat > self.check_interval * 2:
                if agent.status != AgentStatus.OFFLINE:
                    self.registry.update_status(agent.agent_id, AgentStatus.OFFLINE)
                continue
            
            # 执行自定义检查
            if agent.agent_id in self._checkers:
                checker = self._checkers[agent.agent_id]
                try:
                    result = checker(agent)
                    await self._handle_check_result(result)
                except Exception as e:
                    print(f"[HealthChecker] Check failed for {agent.agent_id}: {e}")
    
    async def _handle_check_result(self, result: HealthCheckResult):
        """处理检查结果"""
        agent = self.registry.get(result.agent_id)
        if not agent:
            return
        
        if result.healthy:
            # 健康
            if agent.status != AgentStatus.HEALTHY:
                self.registry.update_status(result.agent_id, AgentStatus.HEALTHY)
            agent.failure_count = 0
        else:
            # 不健康
            agent.failure_count += 1
            
            if agent.failure_count >= self.failure_threshold:
                self.registry.update_status(result.agent_id, AgentStatus.UNHEALTHY)
            elif agent.status == AgentStatus.HEALTHY:
                self.registry.update_status(result.agent_id, AgentStatus.DEGRADED)
    
    def check_agent(self, agent_id: str) -> HealthCheckResult:
        """
        手动检查单个 Agent
        
        Args:
            agent_id: Agent ID
            
        Returns:
            检查结果
        """
        agent = self.registry.get(agent_id)
        if not agent:
            return HealthCheckResult(
                agent_id=agent_id,
                healthy=False,
                latency_ms=0,
                message="Agent not found"
            )
        
        if agent.agent_id in self._checkers:
            return self._checkers[agent.agent_id](agent)
        
        # 默认检查：检查负载
        healthy = agent.current_load < agent.max_concurrent
        return HealthCheckResult(
            agent_id=agent_id,
            healthy=healthy,
            latency_ms=0,
            message="Load check" if healthy else "Overloaded"
        )


# 默认检查器
def create_default_checker() -> Callable[[AgentInfo], HealthCheckResult]:
    """创建默认检查器"""
    def checker(agent: AgentInfo) -> HealthCheckResult:
        start = time.time()
        
        # 简单检查：负载和失败率
        healthy = (
            agent.current_load < agent.max_concurrent and
            agent.failure_count < 3
        )
        
        latency_ms = (time.time() - start) * 1000
        
        return HealthCheckResult(
            agent_id=agent.agent_id,
            healthy=healthy,
            latency_ms=latency_ms,
            message="OK" if healthy else f"Load: {agent.current_load}/{agent.max_concurrent}"
        )
    
    return checker
