#!/usr/bin/env python3
"""
Agent 选择器 (Agent Selector)

实现 Agent 路由选择策略：
- 按 ID 精确匹配
- 按能力匹配
- 按标签匹配
- 智能路由（基于内容）
"""

import random
from typing import Optional, List, Dict, Any, Callable
from dataclasses import dataclass
from enum import Enum

from .registry import AgentRegistry, AgentInfo, AgentStatus


class SelectionStrategy(str, Enum):
    """选择策略"""
    FIRST = "first"           # 第一个可用
    RANDOM = "random"         # 随机选择
    LEAST_LOAD = "least_load" # 最少负载
    ROUND_ROBIN = "round_robin" # 轮询
    CAPABILITY = "capability" # 按能力匹配


@dataclass
class SelectionCriteria:
    """选择条件"""
    agent_id: Optional[str] = None
    capabilities: Optional[List[str]] = None
    tags: Optional[List[str]] = None
    strategy: SelectionStrategy = SelectionStrategy.LEAST_LOAD


class AgentSelector:
    """
    Agent 选择器
    
    根据请求选择合适的 Agent。
    """
    
    def __init__(self, registry: Optional[AgentRegistry] = None):
        self.registry = registry or AgentRegistry()
        self._round_robin_index: Dict[str, int] = {}
        self._content_router: Optional[Callable[[str], List[str]]] = None
    
    def set_content_router(self, router: Callable[[str], List[str]]):
        """
        设置内容路由器
        
        用于根据请求内容推断需要的 Agent 能力。
        """
        self._content_router = router
    
    def select(
        self,
        criteria: SelectionCriteria,
        message: Optional[str] = None
    ) -> Optional[AgentInfo]:
        """
        选择 Agent
        
        Args:
            criteria: 选择条件
            message: 请求消息（用于内容路由）
            
        Returns:
            选中的 Agent，无可用则返回 None
        """
        candidates = self._get_candidates(criteria, message)
        
        if not candidates:
            return None
        
        if len(candidates) == 1:
            return candidates[0]
        
        # 应用选择策略
        return self._apply_strategy(candidates, criteria.strategy)
    
    def select_by_id(self, agent_id: str) -> Optional[AgentInfo]:
        """
        按 ID 选择 Agent
        
        Args:
            agent_id: Agent ID
            
        Returns:
            Agent 信息
        """
        agent = self.registry.get(agent_id)
        if agent and agent.is_available():
            return agent
        return None
    
    def select_by_capability(
        self,
        capability: str,
        strategy: SelectionStrategy = SelectionStrategy.LEAST_LOAD
    ) -> Optional[AgentInfo]:
        """
        按能力选择 Agent
        
        Args:
            capability: 能力名称
            strategy: 选择策略
            
        Returns:
            Agent 信息
        """
        candidates = self.registry.find_by_capability(capability)
        
        if not candidates:
            return None
        
        return self._apply_strategy(candidates, strategy)
    
    def select_by_content(self, message: str) -> Optional[AgentInfo]:
        """
        按内容智能选择 Agent
        
        使用内容路由器推断需要的 Agent。
        
        Args:
            message: 请求消息
            
        Returns:
            Agent 信息
        """
        if self._content_router is None:
            # 没有内容路由器，返回默认 Agent
            available = self.registry.list_available()
            if available:
                return available[0]
            return None
        
        # 获取内容推断的能力
        if hasattr(self._content_router, 'route'):
            capabilities = self._content_router.route(message)
        else:
            capabilities = self._content_router(message)
        
        # 按能力查找
        for capability in capabilities:
            candidates = self.registry.find_by_capability(capability)
            if candidates:
                return self._apply_strategy(candidates, SelectionStrategy.LEAST_LOAD)
        
        # 没有找到匹配的，返回默认
        available = self.registry.list_available()
        if available:
            return available[0]
        return None
    
    def _get_candidates(
        self,
        criteria: SelectionCriteria,
        message: Optional[str] = None
    ) -> List[AgentInfo]:
        """获取候选 Agent"""
        candidates = []
        
        # 1. 按 ID 精确匹配
        if criteria.agent_id:
            agent = self.registry.get(criteria.agent_id)
            if agent and agent.is_available():
                return [agent]
        
        # 2. 按能力匹配
        if criteria.capabilities:
            for capability in criteria.capabilities:
                agents = self.registry.find_by_capability(capability)
                candidates.extend(agents)
        
        # 3. 按标签匹配
        if criteria.tags:
            agents = self.registry.find_by_tags(criteria.tags)
            candidates.extend(agents)
        
        # 4. 按内容推断
        if not candidates and message and self._content_router:
            if hasattr(self._content_router, 'route'):
                capabilities = self._content_router.route(message)
            else:
                capabilities = self._content_router(message)
            for capability in capabilities:
                agents = self.registry.find_by_capability(capability)
                candidates.extend(agents)
        
        # 去重
        seen = set()
        unique_candidates = []
        for agent in candidates:
            if agent.agent_id not in seen:
                seen.add(agent.agent_id)
                unique_candidates.append(agent)
        
        # 如果没有特定条件，返回所有可用
        if not unique_candidates:
            unique_candidates = self.registry.list_available()
        
        return unique_candidates
    
    def _apply_strategy(
        self,
        candidates: List[AgentInfo],
        strategy: SelectionStrategy
    ) -> Optional[AgentInfo]:
        """应用选择策略"""
        if not candidates:
            return None
        
        if strategy == SelectionStrategy.FIRST:
            return candidates[0]
        
        elif strategy == SelectionStrategy.RANDOM:
            return random.choice(candidates)
        
        elif strategy == SelectionStrategy.LEAST_LOAD:
            # 选择负载最低的
            return min(candidates, key=lambda a: a.current_load / a.max_concurrent)
        
        elif strategy == SelectionStrategy.ROUND_ROBIN:
            # 轮询
            key = "default"
            index = self._round_robin_index.get(key, 0)
            selected = candidates[index % len(candidates)]
            self._round_robin_index[key] = (index + 1) % len(candidates)
            return selected
        
        elif strategy == SelectionStrategy.CAPABILITY:
            # 选择能力匹配度最高的（已实现）
            return candidates[0]
        
        return candidates[0]


class ContentRouter:
    """
    内容路由器
    
    根据请求内容推断需要的 Agent 能力。
    """
    
    def __init__(self):
        self._rules: List[Dict[str, Any]] = []
    
    def add_rule(
        self,
        keywords: List[str],
        capabilities: List[str],
        priority: int = 0
    ):
        """
        添加路由规则
        
        Args:
            keywords: 关键词列表
            capabilities: 匹配的能力
            priority: 优先级（数字越大越优先）
        """
        self._rules.append({
            "keywords": keywords,
            "capabilities": capabilities,
            "priority": priority
        })
        # 按优先级排序
        self._rules.sort(key=lambda r: r["priority"], reverse=True)
    
    def route(self, message: str) -> List[str]:
        """
        路由消息到能力
        
        Args:
            message: 请求消息
            
        Returns:
            能力列表（按优先级排序）
        """
        message_lower = message.lower()
        matched_capabilities = []
        
        for rule in self._rules:
            if any(kw.lower() in message_lower for kw in rule["keywords"]):
                matched_capabilities.extend(rule["capabilities"])
        
        # 去重保持顺序
        seen = set()
        result = []
        for cap in matched_capabilities:
            if cap not in seen:
                seen.add(cap)
                result.append(cap)
        
        return result


# 默认内容路由器（内置规则）
def create_default_content_router() -> ContentRouter:
    """创建默认内容路由器"""
    router = ContentRouter()
    
    # PII 数据处理
    router.add_rule(
        keywords=["脱敏", "去标识化", "pii", "个人信息", "敏感信息", "mask", "deidentify"],
        capabilities=["pii_processing"],
        priority=100
    )
    
    # 数学计算
    router.add_rule(
        keywords=["计算", "求值", "math", "calculate", "+", "-", "*", "/"],
        capabilities=["calculation"],
        priority=90
    )
    
    # 通用对话
    router.add_rule(
        keywords=["聊天", "对话", "chat", "talk"],
        capabilities=["conversation"],
        priority=10
    )
    
    return router
