#!/usr/bin/env python3
"""
Skills 注册表

管理已加载的 skills，提供查询和检索功能
"""

from pathlib import Path
from typing import List, Dict, Optional, Any
from .parser import ParsedSkill
from .loader import SkillsLoader, LoadContext
from .gating import GatingEngine, GatingContext
from .snapshot import SkillsSnapshot, SkillsSnapshotBuilder


class SkillsRegistry:
    """Skills 注册表"""

    def __init__(
        self,
        gating_context: Optional[GatingContext] = None,
        load_context: Optional[LoadContext] = None,
    ):
        self.loader = SkillsLoader(load_context)
        self.gating = GatingEngine()
        self.snapshot_builder = SkillsSnapshotBuilder()

        self.gating_context = gating_context or GatingContext()

        # 存储的 skills
        self._skills: Dict[str, ParsedSkill] = {}
        self._snapshot: Optional[SkillsSnapshot] = None

        # 加载路径
        self._load_paths: List[str] = []

    def load(self, paths: List[str]) -> int:
        """
        加载 skills

        Args:
            paths: skills 目录路径列表

        Returns:
            加载的 skill 数量
        """
        self._load_paths = paths
        print(f"[SkillsRegistry] Loading skills from paths: {paths}")

        # 加载所有 skills
        skills = self.loader.load(paths)
        print(f"[SkillsRegistry] Raw skills loaded: {len(skills)}, names={[s.name for s in skills]}")

        # 应用 gating 规则
        filtered_skills = self.gating.filter_skills(skills, self.gating_context)
        print(f"[SkillsRegistry] After gating: {len(filtered_skills)}, names={[s.name for s in filtered_skills]}")

        # 存储到注册表
        self._skills = {s.name: s for s in filtered_skills}

        # 清除缓存的快照
        self._snapshot = None

        return len(self._skills)

    def reload(self) -> int:
        """重新加载 skills"""
        self._skills.clear()
        self._snapshot = None
        self.loader.clear_logs()
        return self.load(self._load_paths)

    def get(self, name: str) -> Optional[ParsedSkill]:
        """获取指定 skill"""
        return self._skills.get(name)

    def get_all(self) -> List[ParsedSkill]:
        """获取所有 skills"""
        return list(self._skills.values())

    def get_enabled(self) -> List[ParsedSkill]:
        """获取启用的 skills"""
        return [s for s in self._skills.values() if s.enabled]

    def get_by_category(self, category: str) -> List[ParsedSkill]:
        """按类别获取 skills"""
        return [s for s in self._skills.values() if s.category == category]

    def get_by_tag(self, tag: str) -> List[ParsedSkill]:
        """按标签获取 skills"""
        return [
            s for s in self._skills.values()
            if tag in s.metadata.tags
        ]

    def get_by_tool(self, tool_name: str) -> List[ParsedSkill]:
        """获取使用指定工具的 skills"""
        return [
            s for s in self._skills.values()
            if tool_name in s.metadata.tools
        ]

    def has_skill(self, name: str) -> bool:
        """检查是否存在指定 skill"""
        return name in self._skills

    def get_snapshot(self) -> SkillsSnapshot:
        """获取 skills 快照"""
        if self._snapshot is None:
            self._snapshot = self.snapshot_builder.build(self.get_all())
        return self._snapshot

    def get_prompt_section(self) -> str:
        """获取 skills prompt 章节"""
        return self.get_snapshot().prompt_section

    def get_tools_for_skill(self, skill_name: str) -> List[str]:
        """获取 skill 关联的工具"""
        skill = self.get(skill_name)
        if skill:
            return skill.metadata.tools.copy()
        return []

    def get_skill_names(self) -> List[str]:
        """获取所有 skill 名称"""
        return list(self._skills.keys())

    def get_stats(self) -> Dict[str, Any]:
        """获取统计信息"""
        total = len(self._skills)
        enabled = sum(1 for s in self._skills.values() if s.enabled)

        categories = {}
        for s in self._skills.values():
            categories[s.category] = categories.get(s.category, 0) + 1

        return {
            "total": total,
            "enabled": enabled,
            "disabled": total - enabled,
            "categories": categories,
        }

    def get_errors(self) -> List[str]:
        """获取加载错误"""
        return self.loader.get_errors()

    def get_warnings(self) -> List[str]:
        """获取加载警告"""
        return self.loader.get_warnings()

    def clear(self):
        """清空注册表"""
        self._skills.clear()
        self._snapshot = None
        self._load_paths.clear()
