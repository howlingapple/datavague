#!/usr/bin/env python3
"""
Agent Dispatcher 与 Agent Runtime 的桥接层

职责:
- 将调度层的请求转换为执行层的输入
- 管理 AgentRuntime 实例的生命周期
- 处理执行结果并返回给调度层
- 保持两层之间的清晰边界
"""

import sys
from pathlib import Path
from typing import Dict, Any, Optional
from dataclasses import dataclass

sys.path.insert(0, str(Path(__file__).parent.parent))

from agent_runtime import AgentRuntime, AgentConfig
from agent_runtime.prompt.builder import PromptMode
from model.backends.base import ModelBackend


@dataclass
class ExecutionRequest:
    """
    执行请求 (调度层 → 执行层)

    这是两层之间的契约接口
    """
    message: str
    agent_id: str
    session_key: Optional[str] = None
    session_id: Optional[str] = None

    # 可选配置覆盖
    identity: Optional[str] = None
    extra_system_prompt: Optional[str] = None
    temperature: Optional[float] = None
    max_tokens: Optional[int] = None

    # 功能开关
    enable_tools: bool = True
    enable_memory: bool = True

    # 运行时上下文
    channel: Optional[str] = None
    workspace_dir: Optional[str] = None


@dataclass
class ExecutionResult:
    """
    执行结果 (执行层 → 调度层)

    这是两层之间的契约接口
    """
    content: str
    success: bool = True
    error_message: str = ""

    # 工具调用信息
    tool_calls: Optional[list] = None
    tool_results: Optional[list] = None

    # 使用统计
    prompt_tokens: int = 0
    completion_tokens: int = 0

    # 元数据
    metadata: Optional[Dict[str, Any]] = None


class RuntimeInstanceManager:
    """
    Agent Runtime 实例管理器

    按 session_id 管理 Runtime 实例
    每个 session 有独立的 Runtime、Memory 和 State
    """

    def __init__(self):
        # session_id -> AgentRuntime 映射
        self._instances: Dict[str, AgentRuntime] = {}
        self._configs: Dict[str, AgentConfig] = {}
        # session_id -> agent_id 映射，用于统计
        self._session_to_agent: Dict[str, str] = {}

    def get_or_create(
        self,
        session_id: str,
        agent_id: str,
        base_config: Optional[AgentConfig] = None
    ) -> AgentRuntime:
        """
        获取或创建 Runtime 实例

        Args:
            session_id: 会话标识符（实例管理键）
            agent_id: Agent 类型标识
            base_config: 基础配置 (首次创建时使用)

        Returns:
            AgentRuntime 实例
        """
        if session_id not in self._instances:
            # 创建配置，注入 session_id
            config = base_config or self._create_default_config(agent_id)
            config.session_id = session_id
            config.agent_id = agent_id

            # 尝试获取预加载的后端
            backend: Optional[ModelBackend] = None
            try:
                from model.preloader import ModelPreloader
                backend = ModelPreloader.get_model_manager()
                if backend:
                    print(f"[RuntimeBridge] 使用预加载的模型后端")
            except Exception as e:
                print(f"[RuntimeBridge] 获取预加载模型后端失败: {e}")

            self._instances[session_id] = AgentRuntime(config, backend=backend)
            self._configs[session_id] = config
            self._session_to_agent[session_id] = agent_id
            print(f"[RuntimeBridge] 创建 Runtime 实例: session={session_id}, agent={agent_id}")

        return self._instances[session_id]

    def get(self, session_id: str) -> Optional[AgentRuntime]:
        """获取已存在的 Runtime 实例"""
        return self._instances.get(session_id)

    def remove(self, session_id: str) -> None:
        """移除 Runtime 实例（会话结束/过期时调用）"""
        if session_id in self._instances:
            agent_id = self._session_to_agent.get(session_id, "unknown")
            del self._instances[session_id]
            del self._configs[session_id]
            del self._session_to_agent[session_id]
            print(f"[RuntimeBridge] 移除 Runtime 实例: session={session_id}, agent={agent_id}")

    def reset_session(self, session_id: str) -> bool:
        """重置指定 session 的记忆"""
        runtime = self._instances.get(session_id)
        if runtime:
            runtime.reset_memory()
            return True
        return False

    def _create_default_config(self, agent_id: str) -> AgentConfig:
        """创建默认配置"""
        return AgentConfig(
            agent_id=agent_id,
            identity=f"你是 {agent_id} 助手",
            enable_tools=True,
            enable_memory=True,
        )

    def list_instances(self) -> Dict[str, Dict[str, Any]]:
        """列出所有实例状态"""
        return {
            session_id: {
                "agent_id": self._session_to_agent.get(session_id, "unknown"),
                "session_id": runtime.session_id,
                "stats": runtime.get_stats() if hasattr(runtime, 'get_stats') else {}
            }
            for session_id, runtime in self._instances.items()
        }

    def get_sessions_by_agent(self, agent_id: str) -> list:
        """获取指定 agent 的所有会话"""
        return [
            session_id
            for session_id, aid in self._session_to_agent.items()
            if aid == agent_id
        ]


class DispatcherRuntimeBridge:
    """
    调度层与执行层的桥接器

    这是两层之间的唯一交互点
    """

    def __init__(self):
        self.instance_manager = RuntimeInstanceManager()

    async def execute(self, request: ExecutionRequest) -> ExecutionResult:
        """
        执行 Agent 请求

        这是调度层调用执行层的统一入口
        按 session_id 隔离 Runtime 实例

        Args:
            request: 执行请求

        Returns:
            执行结果
        """
        try:
            # 确定 session_id（优先使用 request.session_id，否则生成新的）
            session_id = request.session_id or request.session_key or f"{request.agent_id}_{id(request)}"
            print(f"[DEBUG] RuntimeBridge.execute: session_id={session_id}, agent_id={request.agent_id}")

            # 1. 获取或创建 Runtime 实例（按 session_id 管理）
            print(f"[DEBUG] 获取或创建 Runtime 实例...")
            runtime = self.instance_manager.get_or_create(
                session_id=session_id,
                agent_id=request.agent_id,
                base_config=self._build_config(request)
            )

            # 2. 执行 (调用 Agent Runtime 层)
            print(f"[DEBUG] 调用 AgentRuntime.run()...")
            response = await runtime.run(
                message=request.message,
                mode=PromptMode.FULL,
                execute_tools=request.enable_tools,
            )

            # 3. 转换结果为调度层格式
            print(f"[RuntimeBridge] Agent 执行结果: content={response.content[:50] if response.content else 'EMPTY'}...")
            return ExecutionResult(
                content=response.content,
                success=True,
                tool_calls=response.tool_calls,
                tool_results=[r.to_dict() for r in response.tool_results] if response.tool_results else None,
                prompt_tokens=response.usage.get("prompt_tokens", 0),
                completion_tokens=response.usage.get("completion_tokens", 0),
                metadata={
                    "session_id": runtime.session_id,
                    "agent_id": request.agent_id,
                }
            )

        except Exception as e:
            import traceback
            error_msg = f"{str(e)}\n{traceback.format_exc()}"
            print(f"[RuntimeBridge] 执行异常: {error_msg}")
            return ExecutionResult(
                content="",
                success=False,
                error_message=error_msg,
            )

    async def execute_stream(
        self,
        request: ExecutionRequest
    ):
        """
        流式执行 Agent 请求

        Args:
            request: 执行请求

        Yields:
            文本片段
        """
        try:
            session_id = request.session_id or request.session_key or f"{request.agent_id}_{id(request)}"

            runtime = self.instance_manager.get_or_create(
                session_id=session_id,
                agent_id=request.agent_id,
                base_config=self._build_config(request)
            )

            async for chunk in runtime.stream_run(
                message=request.message,
                mode=PromptMode.FULL,
            ):
                yield chunk

        except Exception as e:
            yield f"[Error] {str(e)}"

    def reset_session(self, session_id: str) -> bool:
        """重置指定 Session"""
        return self.instance_manager.reset_session(session_id)

    def remove_session(self, session_id: str) -> None:
        """移除 Session（会话结束/过期时调用）"""
        self.instance_manager.remove(session_id)

    def _build_config(self, request: ExecutionRequest) -> AgentConfig:
        """
        根据请求构建 AgentConfig

        优先从配置文件读取，回退到请求参数
        """
        from config import load_config

        try:
            cfg = load_config()
            agent_entry = cfg.agents.get_agent(request.agent_id)

            if agent_entry:
                # 从配置构建
                return AgentConfig(
                    agent_id=agent_entry.id,
                    identity=agent_entry.identity,
                    workspace_dir=agent_entry.workspace or request.workspace_dir or ".",
                    temperature=agent_entry.temperature,
                    max_tokens=agent_entry.max_tokens,
                    enable_tools=agent_entry.enable_tools and request.enable_tools,
                    enable_memory=agent_entry.enable_memory and request.enable_memory,
                    enable_skills=agent_entry.enable_skills,
                    skills_dirs=agent_entry.skills_dirs,
                    skills_allow=agent_entry.skills_allow or [],
                    model=agent_entry.model if isinstance(agent_entry.model, str) else "Qwen3.5-0.8B",
                )
        except Exception as e:
            print(f"[RuntimeBridge] 从配置加载失败，使用默认值: {e}")

        # 回退到默认配置
        return AgentConfig(
            agent_id=request.agent_id,
            identity=request.identity or f"你是 {request.agent_id} 助手",
            workspace_dir=request.workspace_dir or ".",
            temperature=request.temperature or 0.7,
            max_tokens=request.max_tokens or 512,
            enable_tools=request.enable_tools,
            enable_memory=request.enable_memory,
        )

    def get_stats(self) -> Dict[str, Any]:
        """获取桥接器统计信息"""
        return {
            "instances": self.instance_manager.list_instances(),
        }


# 全局桥接器实例
_bridge_instance: Optional[DispatcherRuntimeBridge] = None


def get_runtime_bridge() -> DispatcherRuntimeBridge:
    """获取全局桥接器实例"""
    global _bridge_instance
    if _bridge_instance is None:
        _bridge_instance = DispatcherRuntimeBridge()
    return _bridge_instance


# 便捷函数
async def execute_agent(
    message: str,
    agent_id: str,
    session_key: Optional[str] = None,
) -> ExecutionResult:
    """
    便捷函数：执行 Agent

    供调度层直接调用
    """
    print(f"[DEBUG] 获取 RuntimeBridge 并执行...")
    bridge = get_runtime_bridge()
    request = ExecutionRequest(
        message=message,
        agent_id=agent_id,
        session_key=session_key,
    )
    result = await bridge.execute(request)
    print(f"[DEBUG] RuntimeBridge.execute 完成: success={result.success}")
    return result
