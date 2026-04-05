#!/usr/bin/env python3
"""
Skills 快照

构建发送给模型的 skills 信息，包括 skills 列表和关联的工具
"""

from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional
from .parser import ParsedSkill


@dataclass
class SkillsSnapshot:
    """Skills 快照"""
    
    # Skills 列表 (用于模型)
    skills: List[ParsedSkill]
    
    # Prompt 章节文本
    prompt_section: str
    
    # Skill 元数据列表
    skills_metadata: List[Dict[str, Any]]
    
    # Skill -> Tools 映射
    tool_bindings: Dict[str, List[str]]
    
    # 统计信息
    total_count: int = 0
    enabled_count: int = 0
    
    def __post_init__(self):
        """初始化统计信息"""
        self.total_count = len(self.skills)
        self.enabled_count = sum(1 for s in self.skills if s.enabled)
    
    def get_skill_names(self) -> List[str]:
        """获取所有 skill 名称"""
        return [s.name for s in self.skills]
    
    def get_enabled_skills(self) -> List[ParsedSkill]:
        """获取启用的 skills"""
        return [s for s in self.skills if s.enabled]
    
    def get_tools_for_skill(self, skill_name: str) -> List[str]:
        """获取 skill 关联的工具"""
        return self.tool_bindings.get(skill_name, [])
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "skills": [s.to_dict() for s in self.skills],
            "tool_bindings": self.tool_bindings,
            "stats": {
                "total": self.total_count,
                "enabled": self.enabled_count,
            }
        }


class SkillsSnapshotBuilder:
    """Skills 快照构建器"""
    
    def __init__(
        self,
        max_skills_in_prompt: int = 150,
        max_prompt_chars: int = 30000,
    ):
        self.max_skills_in_prompt = max_skills_in_prompt
        self.max_prompt_chars = max_prompt_chars
    
    def build(self, skills: List[ParsedSkill]) -> SkillsSnapshot:
        """
        构建 Skills 快照
        
        Args:
            skills: 解析后的 skill 列表
        
        Returns:
            SkillsSnapshot
        """
        # 只使用启用的 skills
        enabled_skills = [s for s in skills if s.enabled]
        
        # 限制数量
        if len(enabled_skills) > self.max_skills_in_prompt:
            enabled_skills = enabled_skills[:self.max_skills_in_prompt]
        
        # 构建元数据列表
        skills_metadata = [s.to_dict() for s in enabled_skills]
        
        # 构建 tool bindings
        tool_bindings = {}
        for skill in enabled_skills:
            if skill.metadata.tools:
                tool_bindings[skill.name] = skill.metadata.tools.copy()
        
        # 构建 prompt 章节
        prompt_section = self._build_prompt_section(enabled_skills)
        
        return SkillsSnapshot(
            skills=enabled_skills,
            prompt_section=prompt_section,
            skills_metadata=skills_metadata,
            tool_bindings=tool_bindings,
        )
    
    def _build_prompt_section(self, skills: List[ParsedSkill]) -> str:
        """
        构建轻量级 skills catalog prompt 章节

        只包含 metadata（名称、描述、关联工具），不暴露 SKILL.md 路径和完整内容。
        如需使用某个 skill 的完整指令，可通过 load_skill(name=...) 加载。
        """
        if not skills:
            return ""

        lines = ["<available_skills>"]

        for skill in skills:
            lines.append(f"  <skill>")
            lines.append(f"    <name>{skill.name}</name>")
            lines.append(f"    <description>{skill.description}</description>")
            lines.append(f"  </skill>")

        lines.append("</available_skills>")
        lines.append("")
        lines.append("使用说明：")
        lines.append("- 启动时仅能看到 skill 的名称和描述")
        lines.append("- skill 名称不是可调用工具，不要直接输出 <tool_call>{\"name\": \"skill名称\"}</tool_call>")
        lines.append("- 如需加载某个 skill 的完整指令，唯一正确方式是调用 load_skill(name=\"skill_name\", reason=\"...\")")
        lines.append("- 你可以连续调用多个工具，但请尽量在 3 轮内完成推理并给出回答")
        lines.append("- 当你准备好直接回答用户时，不要再调用任何工具，直接输出文本")

        section = "\n".join(lines)

        # 限制字符数
        if len(section) > self.max_prompt_chars:
            section = section[:self.max_prompt_chars - 50]
            section += "\n... (truncated)\n</available_skills>"

        return section
    
    def build_compact(self, skills: List[ParsedSkill]) -> str:
        """
        构建紧凑格式的 skills 列表
        
        用于 token 敏感的场景
        """
        if not skills:
            return ""
        
        lines = ["Available Skills:"]
        
        for skill in skills:
            line = f"- {skill.name}: {skill.description[:100]}"
            if len(skill.description) > 100:
                line += "..."
            lines.append(line)
        
        return "\n".join(lines)
