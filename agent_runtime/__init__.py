#!/usr/bin/env python3
"""
Agent Runtime 层

负责 Agent 的执行时环境，包括:
- 提示词组装 (System Prompt Building)
- 记忆管理 (Memory Management)
- 模型交互 (Model Client)
- 工具调用 (Tool Calling)
- Skills 管理 (Skills Management)
"""

from .agent import AgentRuntime, AgentConfig, AgentResponse
from .prompt.builder import SystemPromptBuilder, PromptMode
from .memory.manager import MemoryManager
from .model.client import ModelClient
from .tools.registry import ToolRegistry, get_tool_registry
from .tools.executor import ToolExecutor
from .skills.registry import SkillsRegistry
from .skills.parser import ParsedSkill, SkillMetadata
from .skills.loader import SkillsLoader, LoadContext
from .skills.gating import GatingEngine, GatingContext
from .skills.snapshot import SkillsSnapshot, SkillsSnapshotBuilder

__all__ = [
    "AgentRuntime",
    "AgentConfig", 
    "AgentResponse",
    "SystemPromptBuilder",
    "PromptMode",
    "MemoryManager",
    "ModelClient",
    "ToolRegistry",
    "get_tool_registry",
    "ToolExecutor",
    # Skills
    "SkillsRegistry",
    "ParsedSkill",
    "SkillMetadata",
    "SkillsLoader",
    "LoadContext",
    "GatingEngine",
    "GatingContext",
    "SkillsSnapshot",
    "SkillsSnapshotBuilder",
]
