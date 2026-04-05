#!/usr/bin/env python3
"""
记忆管理器
负责对话历史的存储、检索和上下文组装
"""

from typing import List, Dict, Any, Optional
from dataclasses import dataclass

from .store import MemoryStore, InMemoryStore, Message


@dataclass
class ContextWindow:
    """上下文窗口"""
    system_prompt: str
    messages: List[Dict[str, str]]
    total_tokens: int = 0


class MemoryManager:
    """记忆管理器"""
    
    def __init__(
        self,
        agent_id: str,
        store: Optional[MemoryStore] = None,
        max_context_length: int = 2048,
    ):
        self.agent_id = agent_id
        self.store = store or InMemoryStore()
        self.max_context_length = max_context_length
    
    def add_user_message(self, content: str, metadata: Dict = None) -> None:
        """添加用户消息"""
        self.store.add(Message(
            role="user",
            content=content,
            metadata=metadata or {}
        ))
    
    def add_assistant_message(self, content: str, metadata: Dict = None) -> None:
        """添加助手消息"""
        self.store.add(Message(
            role="assistant",
            content=content,
            metadata=metadata or {}
        ))
    
    def add_system_message(self, content: str, metadata: Dict = None) -> None:
        """添加系统消息"""
        self.store.add(Message(
            role="system",
            content=content,
            metadata=metadata or {}
        ))
    
    def add_tool_result(self, tool_name: str, result: str, metadata: Dict = None) -> None:
        """添加工具执行结果"""
        self.store.add(Message(
            role="tool",
            content=f"[{tool_name}] {result}",
            metadata={**(metadata or {}), "tool_name": tool_name}
        ))
    
    def get_recent_context(self, limit: int = 10) -> List[Dict[str, str]]:
        """
        获取最近的对话上下文
        
        Returns:
            格式: [{"role": "user", "content": "..."}, ...]
        """
        messages = self.store.get_recent(limit)
        return [
            {"role": msg.role, "content": msg.content}
            for msg in messages
        ]
    
    def build_chat_history(
        self,
        system_prompt: str,
        user_message: str,
        max_history: int = 10,
    ) -> List[Dict[str, str]]:
        """
        构建完整的聊天历史
        
        Args:
            system_prompt: 系统提示词
            user_message: 当前用户消息
            max_history: 最大历史轮数
        
        Returns:
            完整的聊天历史列表
        """
        history = []
        
        # 系统提示词
        if system_prompt:
            history.append({"role": "system", "content": system_prompt})
        
        # 历史对话
        recent_messages = self.store.get_recent(max_history)
        for msg in recent_messages:
            if msg.role in ("user", "assistant"):
                history.append({"role": msg.role, "content": msg.content})
        
        # 当前用户消息
        history.append({"role": "user", "content": user_message})
        
        return history
    
    def search_memory(self, query: str, limit: int = 5) -> List[str]:
        """搜索记忆"""
        results = self.store.search(query, limit)
        return [msg.content for msg in results]
    
    def clear(self) -> None:
        """清空记忆"""
        self.store.clear()
    
    def get_stats(self) -> Dict[str, Any]:
        """获取统计信息"""
        all_messages = self.store.get_all()
        return {
            "total_messages": len(all_messages),
            "user_messages": len([m for m in all_messages if m.role == "user"]),
            "assistant_messages": len([m for m in all_messages if m.role == "assistant"]),
            "tool_results": len([m for m in all_messages if m.role == "tool"]),
        }
    
    def compact(self, keep_recent: int = 5) -> None:
        """
        压缩记忆 - 保留最近的消息，对旧消息进行摘要
        (待实现)
        """
        # TODO: 实现记忆压缩逻辑
        pass
