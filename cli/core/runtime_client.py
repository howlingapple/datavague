#!/usr/bin/env python3
"""
AgentRuntime 客户端

支持两种模式：
1. 直连模式：直接连接 AgentRuntime（本地快速测试）
2. 调度器模式：通过 AgentDispatcher 走完整业务流程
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
    """AgentRuntime 客户端"""

    def __init__(
        self, 
        agent_id: str = None, 
        skills_dirs: List[str] = None,
        workflow_name: str = None,
        use_dispatcher: bool = False,
    ):
        """
        初始化客户端

        Args:
            agent_id: Agent ID (默认从配置获取)
            skills_dirs: Skills 目录列表
            workflow_name: 工作流名称（使用调度器模式时必填）
            use_dispatcher: 是否使用调度器模式（走完整业务流程）
        """
        self.agent_id = agent_id or self._get_default_agent_id()
        self.skills_dirs = skills_dirs or ["./skills"]
        self.workflow_name = workflow_name
        self.use_dispatcher = use_dispatcher
        
        # 运行时实例
        self.runtime: Optional[AgentRuntime] = None
        self.dispatcher = None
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
        """初始化客户端"""
        if self._initialized:
            return

        if self.use_dispatcher:
            # 调度器模式：走完整业务流程
            await self._init_dispatcher()
        else:
            # 直连模式：直接连接 Runtime
            await self._init_runtime()
        
        self._initialized = True

    def _get_default_model(self) -> str:
        """从配置获取默认模型名称"""
        try:
            from config.loader import load_config
            cfg = load_config()
            if cfg.models and cfg.models.default:
                return cfg.models.default
        except Exception as e:
            print(f"[RuntimeClient] 警告: 获取默认模型失败: {e}")
        return "Qwen3-API"  # 默认使用 API 模型

    async def _init_runtime(self):
        """初始化直连 Runtime"""
        model = self._get_default_model()
        print(f"[RuntimeClient] 使用模型: {model}")
        
        config = AgentConfig(
            agent_id=self.agent_id,
            identity="你是一个友好的AI助手，可以帮助用户完成各种任务。",
            enable_skills=True,
            skills_dirs=self.skills_dirs,
            model=model,  # 使用配置中的默认模型
        )
        self.runtime = AgentRuntime(config)

    async def _init_dispatcher(self):
        """初始化调度器"""
        from agent_dispatcher import GraphAgentHandlers
        
        workflow = self.workflow_name or "default"
        print(f"[RuntimeClient] 使用调度器模式，工作流: {workflow}")
        
        self.dispatcher = GraphAgentHandlers(
            workflow_name=workflow
        )

    async def chat(self, message: str, session_id: str = None) -> Dict[str, Any]:
        """
        发送消息

        Args:
            message: 用户消息
            session_id: 会话ID（可选）

        Returns:
            响应字典
        """
        if not self._initialized:
            await self.initialize()

        if self.use_dispatcher:
            return await self._chat_via_dispatcher(message, session_id)
        else:
            return await self._chat_direct(message, session_id)

    async def _chat_direct(self, message: str, session_id: str = None) -> Dict[str, Any]:
        """直连模式聊天"""
        # 如果提供了 session_id，需要重新初始化 Runtime 以隔离会话
        if session_id and session_id != self.runtime.session_id:
            from agent_runtime import AgentConfig
            model = self._get_default_model()
            config = AgentConfig(
                agent_id=self.agent_id,
                session_id=session_id,
                identity=self.runtime.config.identity if hasattr(self.runtime, 'config') else "你是一个友好的AI助手",
                enable_skills=True,
                skills_dirs=self.skills_dirs,
                model=model,  # 使用配置中的默认模型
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

    async def _chat_via_dispatcher(self, message: str, session_id: str = None) -> Dict[str, Any]:
        """通过调度器聊天（走完整业务流程）"""
        from agent_dispatcher import AgentRequest
        
        request = AgentRequest(
            message=message,
            agent_id=self.agent_id,
            session_id=session_id,
            session_key=session_id,  # 兼容字段
        )
        
        try:
            result = await self.dispatcher.orchestrator.process(request)
            
            if result.get("ok"):
                return {
                    "success": True,
                    "content": result.get("output", ""),
                    "session_id": result.get("session_id") or session_id,
                    "metadata": result.get("metadata", {}),
                }
            else:
                return {
                    "success": False,
                    "error": result.get("error", {}).get("message", "未知错误"),
                    "metadata": result.get("metadata", {}),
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
        # 目前不支持流式，使用普通chat
        return await self.chat(message, session_id)

    def get_status(self) -> Dict[str, Any]:
        """获取状态"""
        if self.use_dispatcher:
            return {
                "initialized": self._initialized,
                "mode": "dispatcher",
                "workflow": self.workflow_name,
                "agent_id": self.agent_id,
            }
        else:
            return {
                "initialized": self._initialized,
                "mode": "direct",
                "agent_id": self.agent_id,
                "skills_dirs": self.skills_dirs,
            }

    async def close(self):
        """关闭客户端"""
        self._initialized = False
        self.runtime = None
        self.dispatcher = None
