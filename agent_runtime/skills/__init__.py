#!/usr/bin/env python3
"""
Skills 运行时模块

参考 OpenClaw 设计，实现 Skills 的加载、解析、过滤和集成
"""

from .parser import SkillParser, ParsedSkill, SkillMetadata
from .loader import SkillsLoader, LoadContext
from .gating import GatingEngine, GatingContext
from .snapshot import SkillsSnapshot, SkillsSnapshotBuilder
from .registry import SkillsRegistry

__all__ = [
    "SkillParser",
    "ParsedSkill",
    "SkillMetadata",
    "SkillsLoader",
    "LoadContext",
    "GatingEngine",
    "GatingContext",
    "SkillsSnapshot",
    "SkillsSnapshotBuilder",
    "SkillsRegistry",
]
