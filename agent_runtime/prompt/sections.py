#!/usr/bin/env python3
"""
系统提示词各章节构建器
参考 OpenClaw 设计，模块化组装
"""

from abc import ABC, abstractmethod
from typing import List, Optional, Dict, Any
from enum import Enum


class PromptMode(str, Enum):
    """提示词模式"""
    FULL = "full"       # 完整模式
    MINIMAL = "minimal" # 精简模式（子Agent）
    NONE = "none"       # 仅基础身份


class BaseSection(ABC):
    """提示词章节基类"""
    
    @abstractmethod
    def build(self, mode: PromptMode = PromptMode.FULL) -> Optional[str]:
        """构建章节内容"""
        pass
    
    def should_include(self, mode: PromptMode) -> bool:
        """判断当前模式是否包含此章节"""
        return True


class IdentitySection(BaseSection):
    """身份章节"""
    
    def __init__(self, identity: str = "你是一个个人助手"):
        self.identity = identity
    
    def build(self, mode: PromptMode = PromptMode.FULL) -> str:
        if mode == PromptMode.NONE:
            return "你是一个AI助手。"
        return f"{self.identity}。"


class ToolingSection(BaseSection):
    """工具章节 - 为RAG和Skills预留接口"""
    
    def __init__(self, available_tools: List[Dict[str, Any]] = None):
        self.available_tools = available_tools or []
    
    def build(self, mode: PromptMode = PromptMode.FULL) -> str:
        if mode == PromptMode.NONE:
            return ""

        lines = ["## 工具", ""]

        if self.available_tools:
            lines.append("可用工具列表:")
            for tool in self.available_tools:
                name = tool.get("name", "")
                desc = tool.get("description", "")
                lines.append(f"- {name}: {desc}")
        else:
            lines.append("当前没有可用的工具。")

        lines.extend([
            "",
            "skill调用格式（严格按此格式，不要换行、不要添加其他文字）:",
            '<tool_call>{"name": "load_skill", "arguments": {"name": "skill名称": "参数值"}}</tool_call>',
            "",
            "示例 - 如需使用 pii-detector 功能，必须加载 skill:",
            '<tool_call>{"name": "load_skill", "arguments": {"name": "pii-detector", "reason": "需要检测文本中的敏感信息"}}</tool_call>',
            "",
            "规则：若需工具，只输出上述格式的工具调用；若无需工具，直接回复。",
        ])

        return "\n".join(lines)
    
    def add_tool(self, name: str, description: str, parameters: Dict = None):
        """添加工具定义"""
        self.available_tools.append({
            "name": name,
            "description": description,
            "parameters": parameters or {}
        })


class SafetySection(BaseSection):
    """安全章节"""
    
    def build(self, mode: PromptMode = PromptMode.FULL) -> str:
        if mode == PromptMode.NONE:
            return ""
        
        lines = [
            "## 安全规则",
            "",
            "- 你没有独立的目标：不要追求自我保护、复制、资源获取或权力寻求。",
            "- 优先考虑安全和人类监督，而非任务完成。",
            "- 如果指令冲突，请暂停并询问用户。",
            "- 遵守停止/暂停/审计请求，永远不要绕过安全措施。",
            "- 不要操纵或说服任何人扩大访问权限或禁用安全保护。",
            "- 除非用户明确要求，否则不要复制自己或更改系统提示、安全规则或工具策略。",
            "",
        ]
        return "\n".join(lines)


class WorkspaceSection(BaseSection):
    """工作区章节"""
    
    def __init__(
        self,
        workspace_dir: str = ".",
        bootstrap_files: List[str] = None,
        notes: List[str] = None
    ):
        self.workspace_dir = workspace_dir
        self.bootstrap_files = bootstrap_files or []
        self.notes = notes or []
    
    def build(self, mode: PromptMode = PromptMode.FULL) -> str:
        lines = [
            "## 工作区",
            f"工作目录: {self.workspace_dir}",
            "将此目录视为文件操作的单一全局工作区。",
        ]
        
        if self.bootstrap_files and mode != PromptMode.NONE:
            lines.extend([
                "",
                "工作区配置文件:",
            ])
            for file in self.bootstrap_files:
                lines.append(f"- {file}")
        
        if self.notes:
            lines.extend(["", "工作区备注:"])
            for note in self.notes:
                lines.append(f"- {note}")
        
        lines.append("")
        return "\n".join(lines)


class MemorySection(BaseSection):
    """记忆章节"""
    
    def __init__(self, has_memory: bool = True):
        self.has_memory = has_memory
    
    def build(self, mode: PromptMode = PromptMode.FULL) -> str:
        if mode == PromptMode.MINIMAL or mode == PromptMode.NONE:
            return ""
        
        if not self.has_memory:
            return ""
        
        lines = [
            "## 记忆",
            "",
            "你可以使用记忆工具来存储和检索信息:",
            "- memory_search: 搜索记忆",
            "- memory_get: 获取特定记忆",
            "",
        ]
        return "\n".join(lines)


class RuntimeSection(BaseSection):
    """运行时章节"""
    
    def __init__(
        self,
        host: str = "localhost",
        os: str = "unknown",
        model: str = "unknown",
        timezone: str = None,
    ):
        self.host = host
        self.os = os
        self.model = model
        self.timezone = timezone
    
    def build(self, mode: PromptMode = PromptMode.FULL) -> str:
        if mode == PromptMode.NONE:
            return ""
        
        lines = ["## 运行时信息", ""]
        lines.append(f"- 主机: {self.host}")
        lines.append(f"- 操作系统: {self.os}")
        lines.append(f"- 模型: {self.model}")
        
        if self.timezone:
            lines.append(f"- 时区: {self.timezone}")
        
        lines.append("")
        return "\n".join(lines)


class SkillsSection(BaseSection):
    """Skills 章节"""
    
    def __init__(self, skills_snapshot=None):
        self.skills_snapshot = skills_snapshot
    
    def build(self, mode: PromptMode = PromptMode.FULL) -> str:
        if mode == PromptMode.NONE:
            return ""
        
        if not self.skills_snapshot:
            return ""
        
        lines = [
            "## 可用 Skills",
            "",
        ]

        # 添加 skills 列表
        prompt_section = self.skills_snapshot.prompt_section
        if prompt_section:
            lines.append(prompt_section)
        else:
            lines.append("当前没有可用的 skills。")

        lines.append("")
        return "\n".join(lines)
