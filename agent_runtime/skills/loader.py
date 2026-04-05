#!/usr/bin/env python3
"""
Skills 加载器

扫描 skills 目录，加载所有 skill 定义
"""

import os
from pathlib import Path
from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any
from .parser import SkillParser, ParsedSkill


@dataclass
class LoadContext:
    """加载上下文"""
    workspace_dir: Optional[Path] = None
    config_dir: Optional[Path] = None
    bundle_dir: Optional[Path] = None

    # 额外配置
    max_skills_per_source: int = 200
    max_total_skills: int = 500


class SkillsLoader:
    """Skills 加载器"""

    def __init__(self, context: Optional[LoadContext] = None):
        self.context = context or LoadContext()
        self.parser = SkillParser()
        self.errors: List[str] = []
        self.warnings: List[str] = []

    def load(self, base_paths: List[str]) -> List[ParsedSkill]:
        """
        加载所有 skills

        加载顺序 (优先级从高到低):
        1. 工作区 skills
        2. 配置目录 skills
        3. 内置 skills

        Args:
            base_paths: 基础路径列表

        Returns:
            解析后的 skill 列表
        """
        all_skills: List[ParsedSkill] = []
        loaded_names: set = set()

        for base_path in base_paths:
            path = Path(base_path)
            if not path.exists():
                self.warnings.append(f"Skills path not found: {base_path}")
                continue

            skills = self._load_from_path(path)

            # 去重 (高优先级覆盖低优先级)
            for skill in skills:
                if skill.name not in loaded_names:
                    all_skills.append(skill)
                    loaded_names.add(skill.name)
                else:
                    self.warnings.append(
                        f"Skill '{skill.name}' from {skill.file_path} "
                        f"overrides previous definition"
                    )

        # 限制总数
        if len(all_skills) > self.context.max_total_skills:
            self.warnings.append(
                f"Too many skills ({len(all_skills)}), "
                f"truncating to {self.context.max_total_skills}"
            )
            all_skills = all_skills[:self.context.max_total_skills]

        return all_skills

    def _load_from_path(self, path: Path) -> List[ParsedSkill]:
        """从路径加载 skills"""
        skills: List[ParsedSkill] = []
        print(f"[SkillsLoader] Loading from path: {path}, is_dir={path.is_dir()}, is_file={path.is_file()}")

        if path.is_file() and path.name == "SKILL.md":
            # 直接加载单个 skill 文件
            skill = self.parser.parse(path.parent)
            if skill:
                skills.append(skill)
                print(f"[SkillsLoader] Loaded single skill file: {skill.name}")
            else:
                self.errors.extend(self.parser.get_errors())
                self.parser.clear_errors()
        elif path.is_dir():
            # 扫描目录下的所有 skill 子目录
            subdirs = [item for item in sorted(path.iterdir()) if item.is_dir()]
            print(f"[SkillsLoader] Scanning directory {path}, found {len(subdirs)} subdirectories")
            for item in subdirs:
                skill_file = item / "SKILL.md"
                if skill_file.exists():
                    print(f"[SkillsLoader] Found SKILL.md in {item.name}, parsing...")
                    skill = self.parser.parse(item)
                    if skill:
                        skills.append(skill)
                        print(f"[SkillsLoader] Parsed skill: {skill.name}")
                    else:
                        self.errors.extend(self.parser.get_errors())
                        self.parser.clear_errors()

        print(f"[SkillsLoader] Loaded {len(skills)} skills from {path}")
        # 限制每个来源的数量
        if len(skills) > self.context.max_skills_per_source:
            self.warnings.append(
                f"Too many skills in {path} ({len(skills)}), "
                f"truncating to {self.context.max_skills_per_source}"
            )
            skills = skills[:self.context.max_skills_per_source]

        return skills

    def load_single(self, skill_dir: str) -> Optional[ParsedSkill]:
        """
        加载单个 skill

        Args:
            skill_dir: Skill 目录路径

        Returns:
            ParsedSkill 或 None
        """
        path = Path(skill_dir)
        if not path.exists():
            self.errors.append(f"Skill directory not found: {skill_dir}")
            return None

        skill = self.parser.parse(path)
        if not skill:
            self.errors.extend(self.parser.get_errors())
            self.parser.clear_errors()

        return skill

    def get_errors(self) -> List[str]:
        """获取错误列表"""
        return self.errors.copy()

    def get_warnings(self) -> List[str]:
        """获取警告列表"""
        return self.warnings.copy()

    def clear_logs(self):
        """清除日志"""
        self.errors.clear()
        self.warnings.clear()
        self.parser.clear_errors()
