#!/usr/bin/env python3
"""
本地历史记录管理

管理 CLI 会话元数据（不包含对话内容）
"""

import json
import os
from pathlib import Path
from typing import List, Dict, Any, Optional
from datetime import datetime


class SessionMeta:
    """会话元数据"""
    
    def __init__(self, session_id: str, agent_id: str, created_at: str = None, 
                 last_active: str = None, turn_count: int = 0):
        self.session_id = session_id
        self.agent_id = agent_id
        self.created_at = created_at or datetime.now().isoformat()
        self.last_active = last_active or self.created_at
        self.turn_count = turn_count
        
    def to_dict(self) -> Dict[str, Any]:
        return {
            "session_id": self.session_id,
            "agent_id": self.agent_id,
            "created_at": self.created_at,
            "last_active": self.last_active,
            "turn_count": self.turn_count,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "SessionMeta":
        return cls(
            session_id=data["session_id"],
            agent_id=data["agent_id"],
            created_at=data.get("created_at"),
            last_active=data.get("last_active"),
            turn_count=data.get("turn_count", 0),
        )


class HistoryManager:
    """历史记录管理器"""
    
    def __init__(self, storage_dir: str = None):
        """
        初始化
        
        Args:
            storage_dir: 存储目录，默认为 ~/.datavague/cli_history
        """
        if storage_dir:
            self.storage_dir = Path(storage_dir)
        else:
            home = Path.home()
            self.storage_dir = home / ".datavague" / "cli_history"
        
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        self.sessions_file = self.storage_dir / "sessions.json"
        self._sessions: Dict[str, SessionMeta] = {}
        self._load()
    
    def _load(self):
        """加载会话列表"""
        if self.sessions_file.exists():
            try:
                data = json.loads(self.sessions_file.read_text(encoding='utf-8'))
                for item in data.get("sessions", []):
                    meta = SessionMeta.from_dict(item)
                    self._sessions[meta.session_id] = meta
            except Exception:
                pass
    
    def _save(self):
        """保存会话列表"""
        data = {
            "sessions": [s.to_dict() for s in self._sessions.values()],
            "updated_at": datetime.now().isoformat(),
        }
        self.sessions_file.write_text(
            json.dumps(data, ensure_ascii=False, indent=2),
            encoding='utf-8'
        )
    
    def add_session(self, session_id: str, agent_id: str):
        """添加会话"""
        self._sessions[session_id] = SessionMeta(
            session_id=session_id,
            agent_id=agent_id,
        )
        self._save()
    
    def update_session(self, session_id: str, turn_count: int = None):
        """更新会话"""
        if session_id in self._sessions:
            meta = self._sessions[session_id]
            meta.last_active = datetime.now().isoformat()
            if turn_count is not None:
                meta.turn_count = turn_count
            self._save()
    
    def remove_session(self, session_id: str):
        """删除会话"""
        if session_id in self._sessions:
            del self._sessions[session_id]
            self._save()
    
    def list_sessions(self) -> List[SessionMeta]:
        """列出所有会话（按最后活跃时间倒序）"""
        sessions = list(self._sessions.values())
        sessions.sort(key=lambda s: s.last_active, reverse=True)
        return sessions
    
    def get_session(self, session_id: str) -> Optional[SessionMeta]:
        """获取会话元数据"""
        return self._sessions.get(session_id)
    
    def clear_all(self):
        """清空所有会话"""
        self._sessions.clear()
        self._save()
