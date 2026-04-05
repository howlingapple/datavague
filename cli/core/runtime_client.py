#!/usr/bin/env python3
"""
AgentRuntime 直连客户端

绕过 Gateway 和 Dispatcher，直接连接 AgentRuntime
适用于本地快速测试
"""

import sys
import asyncio
from typing import Optional, List, Dict, Any, Callable
from pathlib import Path

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from agent_runtime import AgentRuntime, AgentConfig


class RuntimeClient:
    """AgentRuntime 直连客户端"""

    def __init__(self, agent_id: str = None, skills_dirs: List[str] = None):
        """
        初始化客户端

        Args:
            agent_id: Agent ID (默认从配置获取)
            skills_dirs: Skills 目录列表
        """
        self.agent_id = agent_id or self._get_default_agent_id()
        self.runtime: Optional[AgentRuntime] = None
        self.skills_dirs = skills_dirs or ["./skills"]
        self._initialized = False

    def _get_default_agent_id(self) -> str:
        """从配置获取默认 agent ID"""
        try:
            from config.loader import load_config
            cfg = load_config()
            if cfg.agents and cfg.agents.default_agent_id:
                return cfg.agents.default_agent_id
            if cfg.agents and cfg.agents.list:
                return cfg.agents.list[0].id
        except Exception as e:
            print(f"[RuntimeClient] 警告: 获取默认 agent 失败: {e}")
        return "main"

    async def initialize(self):
        """初始化 Runtime"""
        if self._initialized:
            return

        # 创建 Runtime 配置
        config = AgentConfig(
            agent_id=self.agent_id,
            identity="你是一个友好的AI助手，可以帮助用户完成各种任务。",
            enable_skills=True,
            skills_dirs=self.skills_dirs,
        )

        self.runtime = AgentRuntime(config)
        self._initialized = True

    async def chat(self, message: str, session_id: str = None) -> Dict[str, Any]:
        """
        发送消息

        Args:
            message: 用户消息
            session_id: 会话ID（可选，用于隔离不同会话）

        Returns:
            响应字典
        """
        if not self._initialized:
            await self.initialize()

        # 如果提供了 session_id，需要重新初始化 Runtime 以隔离会话
        if session_id and session_id != self.runtime.session_id:
            from agent_runtime import AgentConfig
            config = AgentConfig(
                agent_id=self.agent_id,
                session_id=session_id,
                identity=self.runtime.config.identity if hasattr(self.runtime, 'config') else "你是一个友好的AI助手",
                enable_skills=True,
                skills_dirs=self.skills_dirs,
            )
            self.runtime = AgentRuntime(config)

        try:
            response = await self.runtime.run(message)

            return {
                "success": True,
                "content": response.content,
                "session_id": response.session_id,
                "tool_calls": response.tool_calls,
                "tool_results": response.tool_results,
                "turn_count": response.turn_count if hasattr(response, 'turn_count') else 0,
            }
        except Exception as e:
            import traceback
            return {
                "success": False,
                "error": f"{type(e).__name__}: {str(e)}\n{traceback.format_exc()}",
            }

    async def stream_chat(self, message: str, session_id: str = None,
                         callback: Callable[[str], None] = None) -> Dict[str, Any]:
        """
        流式对话（如果支持）

        Args:
            message: 用户消息
            session_id: 会话ID
            callback: 流式回调函数

        Returns:
            完整响应
        """
        # 目前 AgentRuntime 不通过 callback 支持流式，使用普通chat
        return await self.chat(message, session_id)

    def get_status(self) -> Dict[str, Any]:
        """获取状态"""
        if not self.runtime:
            return {"initialized": False}

        return {
            "initialized": True,
            "agent_id": self.agent_id,
            "skills_dirs": self.skills_dirs,
        }

    async def close(self):
        """关闭客户端"""
        self._initialized = False
        self.runtime = None
