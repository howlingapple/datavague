#!/usr/bin/env python3
"""
Session 管理 (Session Manager)

对标 OpenClaw 的 session 管理，实现：
- Session 创建/加载/保存
- Session key 解析
- Session 重置
"""

import uuid
import time
import json
import os
from typing import Dict, Any, Optional, List
from dataclasses import dataclass, field, asdict
from pathlib import Path


@dataclass
class SessionEntry:
    """会话条目"""
    session_id: str
    session_key: str
    agent_id: str
    created_at: int = field(default_factory=lambda: int(time.time() * 1000))
    updated_at: int = field(default_factory=lambda: int(time.time() * 1000))
    
    # 配置
    thinking_level: Optional[int] = None
    fast_mode: Optional[bool] = None
    verbose_level: Optional[int] = None
    reasoning_level: Optional[int] = None
    
    # 上下文
    system_sent: bool = False
    last_channel: Optional[str] = None
    last_to: Optional[str] = None
    last_account_id: Optional[str] = None
    
    # 模型覆盖
    model_override: Optional[str] = None
    provider_override: Optional[str] = None
    
    # 标签
    label: Optional[str] = None
    
    # 组信息
    group_id: Optional[str] = None
    group_channel: Optional[str] = None
    group_space: Optional[str] = None
    
    # 衍生关系
    spawned_by: Optional[str] = None
    spawned_workspace_dir: Optional[str] = None
    spawn_depth: int = 0
    
    # 消息历史
    messages: List[Dict[str, Any]] = field(default_factory=list)
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return asdict(self)
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "SessionEntry":
        """从字典创建"""
        return cls(**data)


class SessionManager:
    """
    会话管理器
    
    管理会话生命周期。
    """
    
    def __init__(self, storage_dir: Optional[str] = None):
        self.storage_dir = storage_dir or os.path.expanduser("~/.qwen_agent/sessions")
        self._sessions: Dict[str, SessionEntry] = {}
        self._ensure_storage()
    
    def _ensure_storage(self):
        """确保存储目录存在"""
        Path(self.storage_dir).mkdir(parents=True, exist_ok=True)
    
    def _get_storage_path(self, session_key: str) -> str:
        """获取存储路径"""
        # 清理 key 中的特殊字符
        safe_key = session_key.replace(":", "_").replace("/", "_")
        return os.path.join(self.storage_dir, f"{safe_key}.json")
    
    def create_session(
        self,
        agent_id: str,
        session_key: Optional[str] = None,
        label: Optional[str] = None
    ) -> SessionEntry:
        """
        创建新会话
        
        Args:
            agent_id: Agent ID
            session_key: 可选的 session key
            label: 会话标签
            
        Returns:
            SessionEntry
        """
        session_id = str(uuid.uuid4())
        
        if not session_key:
            session_key = f"agent:{agent_id}:default"
        
        entry = SessionEntry(
            session_id=session_id,
            session_key=session_key,
            agent_id=agent_id,
            label=label
        )
        
        # 保存
        self._save_session(entry)
        self._sessions[session_key] = entry
        
        return entry
    
    def load_session(self, session_key: str) -> Optional[SessionEntry]:
        """
        加载会话
        
        Args:
            session_key: Session key
            
        Returns:
            SessionEntry 或 None
        """
        # 检查内存缓存
        if session_key in self._sessions:
            return self._sessions[session_key]
        
        # 从磁盘加载
        storage_path = self._get_storage_path(session_key)
        if os.path.exists(storage_path):
            try:
                with open(storage_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    entry = SessionEntry.from_dict(data)
                    self._sessions[session_key] = entry
                    return entry
            except Exception as e:
                print(f"[SessionManager] Failed to load session: {e}")
        
        return None
    
    def save_session(self, entry: SessionEntry) -> bool:
        """
        保存会话
        
        Args:
            entry: SessionEntry
            
        Returns:
            是否成功
        """
        entry.updated_at = int(time.time() * 1000)
        self._sessions[entry.session_key] = entry
        return self._save_session(entry)
    
    def _save_session(self, entry: SessionEntry) -> bool:
        """保存会话到磁盘"""
        try:
            storage_path = self._get_storage_path(entry.session_key)
            with open(storage_path, 'w', encoding='utf-8') as f:
                json.dump(entry.to_dict(), f, ensure_ascii=False, indent=2)
            return True
        except Exception as e:
            print(f"[SessionManager] Failed to save session: {e}")
            return False
    
    def reset_session(self, session_key: str, reason: str = "reset") -> Optional[str]:
        """
        重置会话
        
        Args:
            session_key: 原 session key
            reason: 重置原因
            
        Returns:
            新的 session key
        """
        old_entry = self.load_session(session_key)
        if not old_entry:
            return None
        
        # 创建新 session
        new_key = f"agent:{old_entry.agent_id}:{reason}_{int(time.time())}"
        
        new_entry = SessionEntry(
            session_id=str(uuid.uuid4()),
            session_key=new_key,
            agent_id=old_entry.agent_id,
            label=old_entry.label,
            spawned_by=session_key,
            spawn_depth=old_entry.spawn_depth + 1
        )
        
        # 继承部分配置
        new_entry.thinking_level = old_entry.thinking_level
        new_entry.fast_mode = old_entry.fast_mode
        new_entry.verbose_level = old_entry.verbose_level
        new_entry.reasoning_level = old_entry.reasoning_level
        new_entry.model_override = old_entry.model_override
        new_entry.provider_override = old_entry.provider_override
        
        # 保存
        self._save_session(new_entry)
        self._sessions[new_key] = new_entry
        
        return new_key
    
    def delete_session(self, session_key: str) -> bool:
        """
        删除会话
        
        Args:
            session_key: Session key
            
        Returns:
            是否成功
        """
        # 从内存删除
        if session_key in self._sessions:
            del self._sessions[session_key]
        
        # 从磁盘删除
        storage_path = self._get_storage_path(session_key)
        if os.path.exists(storage_path):
            try:
                os.remove(storage_path)
                return True
            except Exception as e:
                print(f"[SessionManager] Failed to delete session: {e}")
        
        return False
    
    def list_sessions(self, agent_id: Optional[str] = None) -> List[SessionEntry]:
        """
        列出会话
        
        Args:
            agent_id: 可选的 Agent ID 过滤
            
        Returns:
            SessionEntry 列表
        """
        sessions = []
        
        # 从磁盘加载所有
        storage_dir = Path(self.storage_dir)
        if storage_dir.exists():
            for file_path in storage_dir.glob("*.json"):
                try:
                    with open(file_path, 'r', encoding='utf-8') as f:
                        data = json.load(f)
                        entry = SessionEntry.from_dict(data)
                        
                        # 过滤
                        if agent_id is None or entry.agent_id == agent_id:
                            sessions.append(entry)
                            
                            # 更新缓存
                            self._sessions[entry.session_key] = entry
                except Exception as e:
                    print(f"[SessionManager] Failed to load session file: {e}")
        
        return sessions
    
    def add_message(
        self,
        session_key: str,
        role: str,
        content: str,
        metadata: Optional[Dict] = None
    ) -> bool:
        """
        添加消息到会话
        
        Args:
            session_key: Session key
            role: 角色 (user/assistant/system)
            content: 内容
            metadata: 元数据
            
        Returns:
            是否成功
        """
        entry = self.load_session(session_key)
        if not entry:
            return False
        
        message = {
            "role": role,
            "content": content,
            "timestamp": int(time.time() * 1000)
        }
        
        if metadata:
            message["metadata"] = metadata
        
        entry.messages.append(message)
        
        # 限制历史长度
        if len(entry.messages) > 100:
            entry.messages = entry.messages[-100:]
        
        return self.save_session(entry)
    
    def get_messages(self, session_key: str, limit: int = 20) -> List[Dict]:
        """
        获取会话消息
        
        Args:
            session_key: Session key
            limit: 限制数量
            
        Returns:
            消息列表
        """
        entry = self.load_session(session_key)
        if not entry:
            return []
        
        return entry.messages[-limit:]
    
    def resolve_agent_id_from_session(self, session_key: str) -> Optional[str]:
        """
        从 session key 解析 agent id
        
        格式: agent:{agent_id}:{session_name}
        """
        parts = session_key.split(":")
        if len(parts) >= 2 and parts[0] == "agent":
            return parts[1]
        return None
    
    def resolve_main_session_key(self, agent_id: str) -> str:
        """
        获取 Agent 的主 session key
        
        Args:
            agent_id: Agent ID
            
        Returns:
            Session key
        """
        return f"agent:{agent_id}:default"
