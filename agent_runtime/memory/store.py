#!/usr/bin/env python3
"""
记忆存储接口
支持多种存储后端 (内存、文件、数据库)
"""

from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional
from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class Message:
    """对话消息"""
    role: str  # "user" | "assistant" | "system" | "tool"
    content: str
    timestamp: datetime = field(default_factory=datetime.now)
    metadata: Dict[str, Any] = field(default_factory=dict)


class MemoryStore(ABC):
    """记忆存储抽象基类"""
    
    @abstractmethod
    def add(self, message: Message) -> None:
        """添加消息"""
        pass
    
    @abstractmethod
    def get_recent(self, limit: int = 10) -> List[Message]:
        """获取最近的消息"""
        pass
    
    @abstractmethod
    def get_all(self) -> List[Message]:
        """获取所有消息"""
        pass
    
    @abstractmethod
    def clear(self) -> None:
        """清空记忆"""
        pass
    
    @abstractmethod
    def search(self, query: str, limit: int = 5) -> List[Message]:
        """搜索记忆"""
        pass


class InMemoryStore(MemoryStore):
    """内存存储实现"""
    
    def __init__(self):
        self._messages: List[Message] = []
    
    def add(self, message: Message) -> None:
        self._messages.append(message)
    
    def get_recent(self, limit: int = 10) -> List[Message]:
        return self._messages[-limit:]
    
    def get_all(self) -> List[Message]:
        return self._messages.copy()
    
    def clear(self) -> None:
        self._messages.clear()
    
    def search(self, query: str, limit: int = 5) -> List[Message]:
        """简单关键词搜索"""
        results = []
        for msg in reversed(self._messages):
            if query.lower() in msg.content.lower():
                results.append(msg)
                if len(results) >= limit:
                    break
        return results


class FileStore(MemoryStore):
    """文件存储实现 (待扩展)"""
    
    def __init__(self, file_path: str):
        self.file_path = file_path
        self._messages: List[Message] = []
        self._load()
    
    def _load(self):
        """从文件加载"""
        import json
        import os
        if os.path.exists(self.file_path):
            try:
                with open(self.file_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    for item in data:
                        self._messages.append(Message(
                            role=item['role'],
                            content=item['content'],
                            timestamp=datetime.fromisoformat(item['timestamp']),
                            metadata=item.get('metadata', {})
                        ))
            except Exception as e:
                print(f"[FileStore] 加载失败: {e}")
    
    def _save(self):
        """保存到文件"""
        import json
        data = []
        for msg in self._messages:
            data.append({
                'role': msg.role,
                'content': msg.content,
                'timestamp': msg.timestamp.isoformat(),
                'metadata': msg.metadata
            })
        with open(self.file_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    
    def add(self, message: Message) -> None:
        self._messages.append(message)
        self._save()
    
    def get_recent(self, limit: int = 10) -> List[Message]:
        return self._messages[-limit:]
    
    def get_all(self) -> List[Message]:
        return self._messages.copy()
    
    def clear(self) -> None:
        self._messages.clear()
        self._save()
    
    def search(self, query: str, limit: int = 5) -> List[Message]:
        results = []
        for msg in reversed(self._messages):
            if query.lower() in msg.content.lower():
                results.append(msg)
                if len(results) >= limit:
                    break
        return results
