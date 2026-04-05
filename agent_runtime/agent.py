#!/usr/bin/env python3
"""
Agent Runtime 主类
整合提示词组装、记忆管理、模型交互、工具调用和 Skills 管理
"""

import sys
import uuid
import asyncio
from pathlib import Path
from typing import Dict, Any, Optional, List, AsyncGenerator
from dataclasses import dataclass, field
from datetime import datetime

sys.path.insert(0, str(Path(__file__).parent.parent))

from model.backends.base import ModelBackend

from .prompt.builder import SystemPromptBuilder, PromptConfig, PromptMode
from .memory.manager import MemoryManager
from .model.client import ModelClient, GenerationResult
from .tools.registry import ToolRegistry, get_tool_registry
from .tools.executor import ToolExecutor, ToolCallResult, ToolCall
from .skills.registry import SkillsRegistry
from .skills.gating import GatingContext
from .skills.snapshot import SkillsSnapshot
from .skills.tool import LoadSkillTool


@dataclass
class AgentConfig:
    """Agent 配置"""
    agent_id: str
    identity: str = "你是一个个人助手"
    workspace_dir: str = "."
    model: str = "Qwen3.5-0.8B"
    max_context_length: int = 2048
    max_history: int = 10
    temperature: float = 0.7
    top_p: float = 0.9
    max_tokens: int = 512
    enable_tools: bool = True
    enable_memory: bool = True
    enable_skills: bool = True
    skills_dirs: List[str] = field(default_factory=list)
    skills_allow: List[str] = field(default_factory=list)
    bootstrap_files: List[str] = field(default_factory=list)


@dataclass
class AgentResponse:
    """Agent 响应"""
    content: str
    tool_calls: List[Dict[str, Any]] = field(default_factory=list)
    tool_results: List[ToolCallResult] = field(default_factory=list)
    usage: Dict[str, int] = field(default_factory=dict)
    session_id: str = ""
    timestamp: datetime = field(default_factory=datetime.now)

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "content": self.content,
            "tool_calls": self.tool_calls,
            "tool_results": [r.to_dict() for r in self.tool_results],
            "usage": self.usage,
            "session_id": self.session_id,
            "timestamp": self.timestamp.isoformat(),
        }


class AgentRuntime:
    """
    Agent 运行时

    负责:
    1. 提示词组装 (SystemPromptBuilder)
    2. 记忆管理 (MemoryManager)
    3. 模型交互 (ModelClient)
    4. 工具调用 (ToolExecutor)
    5. Skills 管理 (SkillsRegistry)
    """

    def __init__(
        self,
        config: AgentConfig,
        backend: ModelBackend = None,
        tool_registry: ToolRegistry = None,
        skills_registry: SkillsRegistry = None,
    ):
        self.config = config
        self.agent_id = config.agent_id
        self.session_id = str(uuid.uuid4())

        # 初始化各组件
        self._init_prompt_builder()
        self.memory_manager = MemoryManager(
            agent_id=config.agent_id,
            max_context_length=config.max_context_length,
        )

        # 模型客户端（支持延迟加载 + 静态模型缓存）
        self._external_backend = backend  # 外部传入的模型后端
        self._model_client = None  # 延迟初始化
        self._model_loading = False  # 加载状态锁，防止并发重复加载

        # 每个 AgentRuntime 使用独立的 ToolRegistry 实例，
        # 防止 load_skill 等动态注册工具在多个 agent 间交叉污染
        self.tool_executor = ToolExecutor(tool_registry or ToolRegistry())

        # 初始化 Skills 注册表
        self.skills_registry = skills_registry or SkillsRegistry()
        if config.enable_skills and config.skills_dirs:
            self._load_skills()

        print(f"[AgentRuntime] 初始化完成: agent_id={self.agent_id}, session_id={self.session_id}")

    def _init_prompt_builder(self):
        """初始化提示词构建器"""
        prompt_config = PromptConfig(
            identity=self.config.identity,
            workspace_dir=self.config.workspace_dir,
            model=self.config.model,
            bootstrap_files=self.config.bootstrap_files,
            has_memory=self.config.enable_memory,
        )

        # 如果启用工具，添加工具定义
        if self.config.enable_tools:
            prompt_config.available_tools = []

        self.prompt_builder = SystemPromptBuilder(prompt_config)

    def _load_skills(self):
        """加载 Skills"""
        # 设置 gating 上下文
        gating_context = GatingContext(
            config={
                "agent": {
                    "id": self.agent_id,
                    "workspace": self.config.workspace_dir,
                }
            }
        )
        self.skills_registry.gating_context = gating_context

        # 加载 skills
        count = self.skills_registry.load(self.config.skills_dirs)
        print(f"[AgentRuntime] 从目录加载了 {count} 个 skills")

        # 应用白名单过滤（防止多 agent 访问全部 skill）
        if self.config.skills_allow:
            allowed = set(self.config.skills_allow)
            before = len(self.skills_registry._skills)
            before_names = list(self.skills_registry._skills.keys())
            self.skills_registry._skills = {
                k: v for k, v in self.skills_registry._skills.items() if k in allowed
            }
            after = len(self.skills_registry._skills)
            after_names = list(self.skills_registry._skills.keys())
            print(f"[AgentRuntime] 白名单过滤: allowed={list(allowed)}")
            print(f"[AgentRuntime] 白名单过滤前: {before_names}")
            print(f"[AgentRuntime] 白名单过滤后: {after_names}")
            print(f"[AgentRuntime] 白名单过滤后: {after}/{before} 个 skills")
            # 清除缓存的快照，因为 _skills 已变更
            self.skills_registry._snapshot = None

        # 更新提示词构建器的 skills
        skills_snapshot = self.skills_registry.get_snapshot()
        print(f"[AgentRuntime] Skills snapshot prompt section length={len(skills_snapshot.prompt_section) if skills_snapshot else 0}")
        self.prompt_builder.set_skills_snapshot(skills_snapshot)

        # 注册 load_skill 元工具到当前 agent 的工具注册表
        if self.config.enable_tools and self.skills_registry.get_skill_names():
            print(f"[AgentRuntime] 注册 load_skill 元工具到当前 agent 的 ToolRegistry")
            self.tool_executor.registry.register_factory(
                "load_skill",
                lambda ctx: LoadSkillTool(self.skills_registry, ctx),
            )
            # 更新提示词构建器中的工具定义（包含 load_skill）
            self._rebuild_tooling_section()
        else:
            print(f"[AgentRuntime] 跳过 load_skill 注册: enable_tools={self.config.enable_tools}, skills={self.skills_registry.get_skill_names()}")

    def _rebuild_tooling_section(self):
        """重新构建 tooling section（在 skills 加载后调用）"""
        registry = self.tool_executor.registry
        # 方案A：Round 1 system prompt 里只暴露 load_skill，隐藏底层业务工具
        tools = [d.to_dict() for d in registry.get_all_definitions() if d.name == "load_skill"]
        self.prompt_builder.config.available_tools = tools
        from .prompt.sections import ToolingSection
        self.prompt_builder._sections["tooling"] = ToolingSection(tools)
        print(f"[AgentRuntime] Rebuilt tooling section with tools: {[t.get('name') for t in tools]}")

    def _ensure_model_loaded(self):
        """
        确保模型已加载（静态模型缓存 + 延迟加载）
        """
        # 已加载，直接返回
        if self._model_client is not None:
            return

        # 正在加载中，等待（防止并发重复加载）
        if self._model_loading:
            print(f"[AgentRuntime] 等待模型加载完成...")
            import time
            while self._model_loading and self._model_client is None:
                time.sleep(0.1)
            return

        # 开始加载
        self._model_loading = True
        try:
            # 1. 尝试使用预加载的后端
            if self._external_backend is not None:
                print(f"[AgentRuntime] 使用预加载的模型后端")
                self._model_client = ModelClient(self._external_backend)
                return

            # 2. 通过工厂按配置名称加载
            model_name = self.config.model
            print(f"[AgentRuntime] 通过工厂加载模型: {model_name}")

            from model.preloader import ModelPreloader
            backend = ModelPreloader.get_or_load_model(model_name)
            self._model_client = ModelClient(backend)
            print(f"[AgentRuntime] 模型后端加载完成")

        finally:
            self._model_loading = False

    @property
    def model_client(self) -> ModelClient:
        """获取模型客户端（自动确保已加载）"""
        self._ensure_model_loaded()
        return self._model_client

    async def run(
        self,
        message: str,
        mode: PromptMode = PromptMode.FULL,
        execute_tools: bool = True,
    ) -> AgentResponse:
        """
        运行 Agent

        Args:
            message: 用户消息
            mode: 提示词模式
            execute_tools: 是否执行工具调用

        Returns:
            AgentResponse 响应
        """
        # 1. 构建系统提示词
        system_prompt = self.prompt_builder.build(mode)

        # 2. 构建聊天历史
        chat_history = self.memory_manager.build_chat_history(
            system_prompt=system_prompt,
            user_message=message,
            max_history=self.config.max_history,
        )

        # 3. 调用模型生成（Round 1）
        gen_result = await self.model_client.generate(
            messages=chat_history,
            max_tokens=self.config.max_tokens,
            temperature=self.config.temperature,
            top_p=self.config.top_p,
        )
        print(f"[AgentRuntime] Round 1 模型生成完成: content={gen_result.content[:50] if gen_result.content else 'EMPTY'}...")

        # 4. 提取并执行工具调用
        tool_results = []

        if execute_tools and self.config.enable_tools:
            print(f"[AgentRuntime] 开始处理工具调用, enable_tools={self.config.enable_tools}")
            print(f"[AgentRuntime] Round 1 tool_calls from model: {gen_result.tool_calls}")
            # 优先使用模型已解析的 tool_calls；如果没有再从内容中解析
            if gen_result.tool_calls:
                calls = [ToolCall.from_dict(tc) for tc in gen_result.tool_calls]
                print(f"[AgentRuntime] 解析到 {len(calls)} 个 tool calls: {[c.name for c in calls]}")
                tool_results = await self.tool_executor.execute_all(calls)
            else:
                print(f"[AgentRuntime] 尝试从文本解析工具调用: content={gen_result.content[:100] if gen_result.content else 'EMPTY'}...")
                tool_results = await self.tool_executor.execute_from_text(gen_result.content)

            print(f"[AgentRuntime] 工具执行结果数量: {len(tool_results)}")
            for r in tool_results:
                print(f"[AgentRuntime] 工具结果: name={r.call.name}, success={r.result.success}, metadata={r.result.metadata}")

            # 检查是否纯 skill 激活（只有 load_skill，没有其他业务工具）
            skill_activations = [r for r in tool_results
                                 if r.call.name == "load_skill"
                                 and r.result.metadata.get("_skill_activated")]
            print(f"[AgentRuntime] skill_activations={len(skill_activations)}, total_tool_results={len(tool_results)}")

            if skill_activations and len(skill_activations) == len(tool_results):
                # Round 2：重新构建提示词，包含 skill 和用户输入，临时增强 system prompt，重新调用模型
                print(f"[AgentRuntime] Skill activation detected: {[r.call.arguments.get('name') for r in skill_activations]}")
                chat_history_round2 = self._build_skill_enhanced_history(
                    chat_history, gen_result.content, tool_results, skill_activations, message
                )
                # DEBUG: 打印 Round 2 的输入
                print(f"[AgentRuntime] Round 2 输入 messages:")
                for i, msg in enumerate(chat_history_round2):
                    content_preview = msg.get('content', '')[:200] if msg.get('content') else 'EMPTY'
                    print(f"  [{i}] role={msg.get('role')}, content={content_preview}...")
                # DEBUG: 打印完整的 system prompt
                print(f"[AgentRuntime] Round 2 完整 system prompt:")
                print(f"{'='*50}")
                print(chat_history_round2[0].get('content', 'EMPTY') if chat_history_round2 else 'NO SYSTEM PROMPT')
                print(f"{'='*50}")
                gen_result = await self.model_client.generate(
                    messages=chat_history_round2,
                    max_tokens=self.config.max_tokens,
                    temperature=self.config.temperature,
                    top_p=self.config.top_p,
                )
                print(f"[AgentRuntime] Round 2 模型生成完成: content={gen_result.content[:50] if gen_result.content else 'EMPTY'}...")
                print(f"[AgentRuntime] Round 2 完整响应: {gen_result.content!r}")
                print(f"[AgentRuntime] Round 2 tool_calls: {gen_result.tool_calls}")
            elif tool_results:
                # 正常的工具结果处理流程
                print(f"[AgentRuntime] 走正常工具结果处理流程")
                final_response = await self._get_final_response(
                    chat_history, gen_result.content, tool_results
                )
                gen_result = final_response

        # 5. 更新记忆（只记录最终回答，skill instructions 不残留）
        self.memory_manager.add_user_message(message)
        self.memory_manager.add_assistant_message(gen_result.content)

        # 6. 返回响应
        print(f"[AgentRuntime] 返回响应: content={gen_result.content[:50] if gen_result.content else 'EMPTY'}...")
        return AgentResponse(
            content=gen_result.content,
            tool_calls=[r.call.to_dict() for r in tool_results],
            tool_results=tool_results,
            usage=gen_result.usage,
            session_id=self.session_id,
        )

    def _build_skill_enhanced_history(
        self,
        base_history: List[Dict[str, str]],
        assistant_message: str,
        tool_results: List[ToolCallResult],
        skill_activations: List[ToolCallResult],
        user_message: str,
    ) -> List[Dict[str, str]]:
        """
        构建 skill 激活后的增强版聊天历史

        完全重新构建提示词，提取身份定义，添加 skill 内容和明确指令。
        """
        # 获取原始系统提示词，只提取身份定义部分（第一个段落）
        original_system = base_history[0]["content"] if base_history and len(base_history) > 0 else ""
        # 提取身份定义（假设第一段是身份定义，以空行分隔）
        identity_section = original_system.split("\n\n")[0] if original_system else ""

        # 构建 system prompt：身份定义 + 完整 skill 内容 + 明确指令
        lines = ["# 身份定义"]
        lines.append(identity_section)
        lines.append("")
        lines.append("# 已加载的 Skill")
        lines.append("")

        for result in skill_activations:
            meta = result.result.metadata
            lines.append(f"## {meta['_skill_name']}")
            lines.append("")
            lines.append(meta['_skill_instructions'])
            lines.append("")
            print(f"[_build_skill_enhanced_history] Injecting skill: {meta['_skill_name']}, instructions length={len(meta['_skill_instructions'])}")

        lines.append("# 当前任务")
        lines.append("Skill 已加载完成，请你：")
        lines.append("1. 按照上述 Skill 的要求处理用户输入")
        lines.append("2. 严格遵循 Skill 的输出格式")
        lines.append("3. 直接给出结果，不需要再调用工具")

        system_prompt = "\n".join(lines)

        # 构建全新的 history，包含 system + user
        history = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_message},
        ]

        print(f"[_build_skill_enhanced_history] Rebuilt prompt, system_len={len(system_prompt)}, user_len={len(user_message)}")

        return history

    async def stream_run(
        self,
        message: str,
        mode: PromptMode = PromptMode.FULL,
    ) -> AsyncGenerator[str, None]:
        """
        流式运行 Agent

        Args:
            message: 用户消息
            mode: 提示词模式

        Yields:
            生成的文本片段
        """
        # 1. 构建系统提示词
        system_prompt = self.prompt_builder.build(mode)

        # 2. 构建聊天历史
        chat_history = self.memory_manager.build_chat_history(
            system_prompt=system_prompt,
            user_message=message,
            max_history=self.config.max_history,
        )

        # 3. 流式生成
        full_response = []
        async for chunk in self.model_client.stream_generate(
            messages=chat_history,
            max_tokens=self.config.max_tokens,
            temperature=self.config.temperature,
            top_p=self.config.top_p,
        ):
            full_response.append(chunk)
            yield chunk

        # 4. 更新记忆
        complete_response = "".join(full_response)
        self.memory_manager.add_user_message(message)
        self.memory_manager.add_assistant_message(complete_response)

    async def _get_final_response(
        self,
        chat_history: List[Dict[str, str]],
        assistant_message: str,
        tool_results: List[ToolCallResult],
    ) -> GenerationResult:
        """
        在工具执行后获取最终回复

        将工具执行结果添加到上下文，再次调用模型
        """
        # 构建新的聊天历史，包含工具执行结果
        extended_history = chat_history.copy()
        extended_history.append({"role": "assistant", "content": assistant_message})

        # 添加工具结果
        for result in tool_results:
            extended_history.append({
                "role": "tool",
                "content": self.tool_executor.format_result_for_model(result),
            })

        # 再次调用模型
        return await self.model_client.generate(
            messages=extended_history,
            max_tokens=self.config.max_tokens,
            temperature=self.config.temperature,
            top_p=self.config.top_p,
        )

    def reload_skills(self) -> int:
        """重新加载 skills"""
        if not self.config.enable_skills:
            return 0

        count = self.skills_registry.reload()

        # 更新提示词构建器
        skills_snapshot = self.skills_registry.get_snapshot()
        self.prompt_builder.set_skills_snapshot(skills_snapshot)

        print(f"[AgentRuntime] 重新加载了 {count} 个 skills")
        return count

    def get_skills(self) -> List[str]:
        """获取已加载的 skill 名称列表"""
        return self.skills_registry.get_skill_names()

    def get_skills_stats(self) -> Dict[str, Any]:
        """获取 skills 统计信息"""
        return self.skills_registry.get_stats()

    def reset_memory(self) -> None:
        """重置记忆"""
        self.memory_manager.clear()
        print(f"[AgentRuntime] 记忆已重置: agent_id={self.agent_id}")

    def get_stats(self) -> Dict[str, Any]:
        """获取统计信息"""
        return {
            "agent_id": self.agent_id,
            "session_id": self.session_id,
            "memory": self.memory_manager.get_stats(),
            "skills": self.skills_registry.get_stats(),
            "config": {
                "model": self.config.model,
                "max_context_length": self.config.max_context_length,
                "enable_tools": self.config.enable_tools,
                "enable_memory": self.config.enable_memory,
                "enable_skills": self.config.enable_skills,
            },
        }


# 便捷函数
async def quick_chat(
    message: str,
    agent_id: str = "default",
    system_prompt: str = "",
) -> str:
    """快速对话"""
    config = AgentConfig(
        agent_id=agent_id,
        identity=system_prompt or "你是一个个人助手",
        enable_tools=False,
        enable_skills=False,
    )

    agent = AgentRuntime(config)
    response = await agent.run(message)
    return response.content
