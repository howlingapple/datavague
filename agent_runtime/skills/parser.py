#!/usr/bin/env python3
"""
SKILL.md 解析器

解析 Skills 目录中的 SKILL.md 文件，提取 YAML frontmatter 和 Markdown 内容
"""

import re
import yaml
from pathlib import Path
from dataclasses import dataclass, field
from typing import Dict, Any, List, Optional, Tuple


@dataclass
class SkillMetadata:
    """Skill 元数据 (来自 YAML frontmatter)"""
    version: str = "1.0.0"
    author: str = "system"
    tags: List[str] = field(default_factory=list)
    
    # Gating 规则
    requires: Dict[str, List[str]] = field(default_factory=dict)
    gating: Dict[str, Any] = field(default_factory=dict)
    
    # 关联工具
    tools: List[str] = field(default_factory=list)
    
    # 其他元数据
    always: bool = False  # 总是启用，跳过 gating
    emoji: Optional[str] = None
    homepage: Optional[str] = None


@dataclass
class ParsedSkill:
    """解析后的 Skill"""
    name: str
    description: str
    category: str  # "skill" | "rag" | "system"
    content: str   # Markdown 内容 (不含 frontmatter)
    metadata: SkillMetadata
    file_path: Path
    base_dir: Path
    
    # 运行时信息
    enabled: bool = True
    load_error: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "name": self.name,
            "description": self.description,
            "category": self.category,
            "metadata": {
                "version": self.metadata.version,
                "author": self.metadata.author,
                "tags": self.metadata.tags,
                "tools": self.metadata.tools,
            },
            "file_path": str(self.file_path),
            "enabled": self.enabled,
        }
    
    def to_prompt_text(self) -> str:
        """转换为提示词文本 (用于模型)"""
        lines = [
            f"- {self.name}: {self.description}",
        ]
        if self.metadata.tags:
            lines.append(f"  标签: {', '.join(self.metadata.tags)}")
        if self.metadata.tools:
            lines.append(f"  关联工具: {', '.join(self.metadata.tools)}")
        return "\n".join(lines)


class SkillParser:
    """SKILL.md 解析器"""
    
    # YAML frontmatter 正则表达式
    FRONTMATTER_RE = re.compile(
        r'^---\s*\n(.*?)\n---\s*\n(.*)$',
        re.DOTALL
    )
    
    def __init__(self):
        self.errors: List[str] = []
    
    def parse(self, skill_dir: Path) -> Optional[ParsedSkill]:
        """
        解析 skill 目录
        
        Args:
            skill_dir: Skill 目录路径
        
        Returns:
            ParsedSkill 或 None (解析失败)
        """
        skill_file = skill_dir / "SKILL.md"
        
        if not skill_file.exists():
            self.errors.append(f"SKILL.md not found in {skill_dir}")
            return None
        
        try:
            content = skill_file.read_text(encoding='utf-8')
            return self.parse_content(content, skill_file)
        except Exception as e:
            self.errors.append(f"Failed to parse {skill_file}: {e}")
            return None
    
    def parse_content(self, content: str, file_path: Path) -> Optional[ParsedSkill]:
        """
        解析 SKILL.md 内容
        
        Args:
            content: 文件内容
            file_path: 文件路径 (用于错误报告)
        
        Returns:
            ParsedSkill 或 None
        """
        # 提取 frontmatter
        frontmatter, markdown_content = self._extract_frontmatter(content)
        
        if not frontmatter:
            self.errors.append(f"No frontmatter found in {file_path}")
            return None
        
        # 解析 YAML
        try:
            yaml_data = yaml.safe_load(frontmatter)
        except yaml.YAMLError as e:
            self.errors.append(f"Invalid YAML in {file_path}: {e}")
            return None
        
        # 提取必需字段
        name = yaml_data.get('name')
        description = yaml_data.get('description', '')
        category = yaml_data.get('category', 'skill')
        
        if not name:
            self.errors.append(f"Missing 'name' in {file_path}")
            return None
        
        # 解析元数据
        metadata = self._parse_metadata(yaml_data)
        
        return ParsedSkill(
            name=name,
            description=description,
            category=category,
            content=markdown_content.strip(),
            metadata=metadata,
            file_path=file_path,
            base_dir=file_path.parent,
        )
    
    def _extract_frontmatter(self, content: str) -> Tuple[str, str]:
        """
        提取 YAML frontmatter
        
        Returns:
            (frontmatter, markdown_content)
        """
        match = self.FRONTMATTER_RE.match(content)
        if match:
            return match.group(1), match.group(2)
        return "", content
    
    def _parse_metadata(self, yaml_data: Dict) -> SkillMetadata:
        """解析元数据"""
        # 处理 metadata 字段 (可能是嵌套 JSON 字符串)
        raw_metadata = yaml_data.get('metadata', {})
        
        # 如果 metadata 是字符串，尝试解析 JSON
        if isinstance(raw_metadata, str):
            import json
            try:
                raw_metadata = json.loads(raw_metadata)
            except json.JSONDecodeError:
                raw_metadata = {}
        
        # 提取 requires
        requires = raw_metadata.get('requires', {})
        if isinstance(requires, str):
            import json
            try:
                requires = json.loads(requires)
            except:
                requires = {}
        
        # 提取 gating
        gating = raw_metadata.get('gating', {})
        if isinstance(gating, str):
            import json
            try:
                gating = json.loads(gating)
            except:
                gating = {}
        
        return SkillMetadata(
            version=raw_metadata.get('version', '1.0.0'),
            author=raw_metadata.get('author', 'system'),
            tags=raw_metadata.get('tags', []),
            requires=requires,
            gating=gating,
            tools=raw_metadata.get('tools', []),
            always=raw_metadata.get('always', False),
            emoji=raw_metadata.get('emoji'),
            homepage=raw_metadata.get('homepage'),
        )
    
    def get_errors(self) -> List[str]:
        """获取解析错误列表"""
        return self.errors.copy()
    
    def clear_errors(self):
        """清除错误列表"""
        self.errors.clear()
