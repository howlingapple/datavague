#!/usr/bin/env python3
"""
Skill 相关元工具

用于 Progressive Disclosure 模式下的 skill 按需加载
"""

from typing import Dict, Any, Optional
from ..tools.base import BaseTool, ToolDefinition, ToolParameter, ToolParameterType, ToolResult, ToolContext
from .registry import SkillsRegistry


class LoadSkillTool(BaseTool):
    """
    load_skill 元工具

    作用：激活并加载指定 skill 的完整指令。
    返回的 ToolResult.metadata 中包含 _skill_activated 标记，
    供 AgentRuntime 检测后重新构建增强版 system prompt。
    """

    def __init__(self, skills_registry: SkillsRegistry, context: Optional[ToolContext] = None):
        super().__init__(context)
        self.skills_registry = skills_registry

    @property
    def definition(self) -> ToolDefinition:
        available = self.skills_registry.get_skill_names()
        enum_values = available if available else None

        return ToolDefinition(
            name="load_skill",
            description="加载指定 skill 的完整指令到当前上下文。仅在需要使用某个 skill 的完整能力时调用。",
            parameters=[
                ToolParameter(
                    name="name",
                    description="Skill 名称，必须在 available_skills 中",
                    type=ToolParameterType.STRING,
                    required=True,
                    enum=enum_values,
                ),
                ToolParameter(
                    name="reason",
                    description="调用原因，用于审计",
                    type=ToolParameterType.STRING,
                    required=True,
                ),
            ],
        )

    async def execute(self, arguments: Dict[str, Any]) -> ToolResult:
        name = arguments.get("name", "")
        reason = arguments.get("reason", "")

        print(f"[LoadSkillTool] execute called: name='{name}', reason='{reason}'")
        print(f"[LoadSkillTool] available skills: {self.skills_registry.get_skill_names()}")

        skill = self.skills_registry.get(name)
        if not skill:
            print(f"[LoadSkillTool] ERROR: Skill '{name}' not found in registry")
            return ToolResult.error_result(f"Skill not found: '{name}'")

        print(f"[LoadSkillTool] Skill '{name}' found, content length={len(skill.content)}")

        # 返回短数据文本 + 特殊标记元数据
        return ToolResult.success_result(
            data=f"Skill '{name}' 已加载（原因：{reason}）。你现在可以使用该 skill 的完整指令。",
            metadata={
                "_skill_activated": True,
                "_skill_name": name,
                "_skill_instructions": skill.content,
                "_skill_reason": reason,
            },
        )
