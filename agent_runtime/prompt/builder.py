#!/usr/bin/env python3
"""
系统提示词构建器
参考 OpenClaw 的 buildAgentSystemPrompt 设计
"""

from typing import List, Optional, Dict, Any
from dataclasses import dataclass, field

from .sections import (
    PromptMode,
    IdentitySection,
    ToolingSection,
    SafetySection,
    WorkspaceSection,
    MemorySection,
    RuntimeSection,
    SkillsSection,
)


@dataclass
class PromptConfig:
    """提示词配置"""
    identity: str = "你是一个个人助手"
    workspace_dir: str = "."
    bootstrap_files: List[str] = field(default_factory=list)
    workspace_notes: List[str] = field(default_factory=list)
    available_tools: List[Dict[str, Any]] = field(default_factory=list)
    has_memory: bool = True
    host: str = "localhost"
    os: str = "unknown"
    model: str = "unknown"
    timezone: Optional[str] = None
    max_bootstrap_chars: int = 20000
    total_max_chars: int = 150000


class SystemPromptBuilder:
    """系统提示词构建器"""

    def __init__(self, config: PromptConfig = None):
        self.config = config or PromptConfig()
        self._sections = self._init_sections()

    def _init_sections(self) -> Dict[str, Any]:
        """初始化各章节构建器"""
        return {
            "identity": IdentitySection(self.config.identity),
            "tooling": ToolingSection(self.config.available_tools),
            "skills": SkillsSection(None),
            "safety": SafetySection(),
            "workspace": WorkspaceSection(
                workspace_dir=self.config.workspace_dir,
                bootstrap_files=self.config.bootstrap_files,
                notes=self.config.workspace_notes,
            ),
            "memory": MemorySection(self.config.has_memory),
            "runtime": RuntimeSection(
                host=self.config.host,
                os=self.config.os,
                model=self.config.model,
                timezone=self.config.timezone,
            ),
        }

    def build(self, mode: PromptMode = PromptMode.FULL) -> str:
        """
        构建系统提示词

        Args:
            mode: 提示词模式 (full/minimal/none)

        Returns:
            完整的系统提示词
        """
        if mode == PromptMode.NONE:
            return self._sections["identity"].build(mode)

        # 定义章节顺序
        section_order = [
            "identity",
            "tooling",
            "skills",
            "safety",
            "workspace",
            "memory",
            "runtime",
        ]

        # 精简模式省略的章节
        minimal_excluded = ["memory"]

        lines = []
        for section_name in section_order:
            if mode == PromptMode.MINIMAL and section_name in minimal_excluded:
                continue

            section = self._sections[section_name]
            content = section.build(mode)
            if content:
                lines.append(content)

        return "\n".join(lines)

    def add_tool(self, name: str, description: str, parameters: Dict = None):
        """添加工具定义"""
        self._sections["tooling"].add_tool(name, description, parameters)

    def set_workspace(self, workspace_dir: str, bootstrap_files: List[str] = None):
        """设置工作区信息"""
        self.config.workspace_dir = workspace_dir
        if bootstrap_files:
            self.config.bootstrap_files = bootstrap_files
        self._sections["workspace"] = WorkspaceSection(
            workspace_dir=workspace_dir,
            bootstrap_files=bootstrap_files or [],
            notes=self.config.workspace_notes,
        )

    def set_runtime_info(self, host: str = None, os: str = None, model: str = None, timezone: str = None):
        """设置运行时信息"""
        if host:
            self.config.host = host
        if os:
            self.config.os = os
        if model:
            self.config.model = model
        if timezone:
            self.config.timezone = timezone

        self._sections["runtime"] = RuntimeSection(
            host=self.config.host,
            os=self.config.os,
            model=self.config.model,
            timezone=self.config.timezone,
        )

    def set_skills_snapshot(self, skills_snapshot):
        """设置 Skills 快照"""
        self._sections["skills"] = SkillsSection(skills_snapshot)

    def inject_bootstrap_content(self, file_path: str, content: str) -> str:
        """
        注入工作区引导文件内容

        Args:
            file_path: 文件路径
            content: 文件内容

        Returns:
            格式化后的注入内容
        """
        # 截断处理
        if len(content) > self.config.max_bootstrap_chars:
            content = content[:self.config.max_bootstrap_chars]
            content += "\n... [内容已截断]"

        lines = [
            f"### {file_path}",
            "```",
            content,
            "```",
        ]
        return "\n".join(lines)


# 快捷函数
def build_default_prompt(
    identity: str = "你是一个个人助手",
    workspace_dir: str = ".",
    model: str = "Qwen3.5-0.8B",
) -> str:
    """构建默认提示词"""
    config = PromptConfig(
        identity=identity,
        workspace_dir=workspace_dir,
        model=model,
    )
    builder = SystemPromptBuilder(config)
    return builder.build(PromptMode.FULL)
