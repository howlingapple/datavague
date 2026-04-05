#!/usr/bin/env python3
"""
会话管理命令

提供会话列表、切换、删除等功能
"""

import sys
from pathlib import Path
from typing import Optional

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from cli.utils.console import Console
from cli.core.history import HistoryManager


class SessionCommand:
    """会话管理命令"""
    
    def __init__(self, console: Console = None):
        self.console = console or Console()
        self.history = HistoryManager()
        
    def list(self, limit: int = 20):
        """
        列出会话
        
        Args:
            limit: 最大显示数量
        """
        sessions = self.history.list_sessions()
        
        if not sessions:
            self.console.print("(没有会话记录)")
            return
        
        self.console.header("Session List", width=60)
        
        headers = ["ID", "Agent", "Turns", "Last Active"]
        rows = []
        
        for meta in sessions[:limit]:
            short_id = meta.session_id[:8] + "..."
            rows.append([
                short_id,
                meta.agent_id,
                str(meta.turn_count),
                meta.last_active[:19] if meta.last_active else "-"
            ])
        
        self.console.table(headers, rows, widths=[12, 15, 8, 20])
        
        if len(sessions) > limit:
            self.console.print(f"\n... 还有 {len(sessions) - limit} 个会话")
            
    def show(self, session_id: str):
        """
        显示会话详情
        
        Args:
            session_id: 会话ID（支持前缀匹配）
        """
        meta = self._find_session(session_id)
        
        if not meta:
            self.console.error(f"会话未找到: {session_id}")
            return
        
        self.console.header(f"Session: {meta.session_id[:16]}...", width=50)
        self.console.print(f"完整ID: {meta.session_id}")
        self.console.print(f"Agent: {meta.agent_id}")
        self.console.print(f"对话轮数: {meta.turn_count}")
        self.console.print(f"创建时间: {meta.created_at}")
        self.console.print(f"最后活跃: {meta.last_active}")
        
    def remove(self, session_id: str):
        """
        删除会话
        
        Args:
            session_id: 会话ID（支持前缀匹配）
        """
        meta = self._find_session(session_id)
        
        if not meta:
            self.console.error(f"会话未找到: {session_id}")
            return
        
        self.history.remove_session(meta.session_id)
        self.console.success(f"已删除会话: {meta.session_id[:16]}...")
        
    def clear(self, force: bool = False):
        """
        清空所有会话
        
        Args:
            force: 是否强制清空（不确认）
        """
        if not force:
            confirm = input("确认清空所有会话记录? [y/N]: ").strip().lower()
            if confirm != 'y':
                self.console.print("已取消")
                return
        
        self.history.clear_all()
        self.console.success("所有会话记录已清空")
        
    def _find_session(self, session_id: str) -> Optional[HistoryManager]:
        """
        查找会话（支持完整ID和前缀匹配）
        
        Returns:
            会话元数据或None
        """
        # 完整匹配
        meta = self.history.get_session(session_id)
        if meta:
            return meta
        
        # 前缀匹配
        for sid in self.history._sessions:
            if sid.startswith(session_id):
                return self.history.get_session(sid)
        
        return None
