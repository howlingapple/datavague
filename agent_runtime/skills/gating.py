#!/usr/bin/env python3
"""
Gating 规则引擎

根据环境条件过滤 skills，决定是否加载
"""

import os
import sys
import shutil
from dataclasses import dataclass, field
from typing import List, Dict, Any, Set, Optional
from .parser import ParsedSkill


@dataclass
class GatingContext:
    """Gating 上下文"""
    # 操作系统
    os: str = field(default_factory=lambda: sys.platform)
    
    # 可用的命令
    bins: Set[str] = field(default_factory=set)
    
    # 环境变量
    env: Dict[str, str] = field(default_factory=lambda: dict(os.environ))
    
    # 配置项
    config: Dict[str, Any] = field(default_factory=dict)
    
    def __post_init__(self):
        """初始化时扫描可用的命令"""
        if not self.bins:
            self.bins = self._scan_bins()
    
    def _scan_bins(self) -> Set[str]:
        """扫描 PATH 中的可用命令"""
        bins = set()
        path = os.environ.get('PATH', '')
        
        for dir_path in path.split(os.pathsep):
            if os.path.isdir(dir_path):
                try:
                    for item in os.listdir(dir_path):
                        full_path = os.path.join(dir_path, item)
                        if os.path.isfile(full_path) and os.access(full_path, os.X_OK):
                            bins.add(item)
                except (PermissionError, OSError):
                    pass
        
        return bins
    
    def has_bin(self, bin_name: str) -> bool:
        """检查命令是否可用"""
        return bin_name in self.bins or shutil.which(bin_name) is not None
    
    def has_any_bin(self, bin_names: List[str]) -> bool:
        """检查是否有任意一个命令可用"""
        return any(self.has_bin(name) for name in bin_names)
    
    def has_env(self, env_name: str) -> bool:
        """检查环境变量是否存在"""
        return env_name in self.env
    
    def has_config(self, config_path: str) -> bool:
        """检查配置项是否存在 (支持点号路径如 'tools.enabled')"""
        keys = config_path.split('.')
        value = self.config
        
        for key in keys:
            if isinstance(value, dict) and key in value:
                value = value[key]
            else:
                return False
        
        return True


class GatingEngine:
    """Gating 规则引擎"""
    
    def check(self, skill: ParsedSkill, context: GatingContext) -> bool:
        """
        检查 skill 是否应该加载
        
        Args:
            skill: 解析后的 skill
            context: Gating 上下文
        
        Returns:
            True 表示应该加载，False 表示不应该加载
        """
        metadata = skill.metadata
        
        # 如果设置了 always=True，跳过所有检查
        if metadata.always:
            return True
        
        # 检查操作系统
        if not self._check_os(metadata.gating.get('os', []), context.os):
            return False
        
        # 检查命令依赖
        requires = metadata.requires
        
        # requires.bins: 所有命令都必须存在
        bins = requires.get('bins', [])
        if bins and not all(context.has_bin(b) for b in bins):
            return False
        
        # requires.anyBins: 至少一个命令存在
        any_bins = requires.get('anyBins', [])
        if any_bins and not context.has_any_bin(any_bins):
            return False
        
        # requires.env: 所有环境变量都必须存在
        envs = requires.get('env', [])
        if envs and not all(context.has_env(e) for e in envs):
            return False
        
        # requires.config: 所有配置项都必须存在
        configs = requires.get('config', [])
        if configs and not all(context.has_config(c) for c in configs):
            return False
        
        return True
    
    def _check_os(self, allowed_os: List[str], current_os: str) -> bool:
        """检查操作系统"""
        if not allowed_os:
            return True
        
        # 标准化操作系统名称
        os_map = {
            'win32': 'win32',
            'win64': 'win32',
            'windows': 'win32',
            'linux': 'linux',
            'linux2': 'linux',
            'darwin': 'darwin',
            'macos': 'darwin',
            'mac': 'darwin',
        }
        
        normalized_current = os_map.get(current_os.lower(), current_os)
        normalized_allowed = [os_map.get(o.lower(), o) for o in allowed_os]
        
        return normalized_current in normalized_allowed
    
    def filter_skills(
        self,
        skills: List[ParsedSkill],
        context: GatingContext
    ) -> List[ParsedSkill]:
        """
        过滤 skills
        
        Args:
            skills: 待过滤的 skill 列表
            context: Gating 上下文
        
        Returns:
            过滤后的 skill 列表
        """
        filtered = []
        
        for skill in skills:
            if self.check(skill, context):
                skill.enabled = True
                filtered.append(skill)
            else:
                skill.enabled = False
        
        return filtered
    
    def get_disabled_reason(
        self,
        skill: ParsedSkill,
        context: GatingContext
    ) -> Optional[str]:
        """
        获取 skill 被禁用的原因
        
        Args:
            skill: 解析后的 skill
            context: Gating 上下文
        
        Returns:
            禁用原因，如果没有被禁用则返回 None
        """
        metadata = skill.metadata
        
        if metadata.always:
            return None
        
        # 检查操作系统
        allowed_os = metadata.gating.get('os', [])
        if allowed_os and not self._check_os(allowed_os, context.os):
            return f"OS not supported: requires {allowed_os}, current is {context.os}"
        
        requires = metadata.requires
        
        # 检查命令
        bins = requires.get('bins', [])
        missing_bins = [b for b in bins if not context.has_bin(b)]
        if missing_bins:
            return f"Missing required binaries: {missing_bins}"
        
        # 检查环境变量
        envs = requires.get('env', [])
        missing_envs = [e for e in envs if not context.has_env(e)]
        if missing_envs:
            return f"Missing required environment variables: {missing_envs}"
        
        # 检查配置
        configs = requires.get('config', [])
        missing_configs = [c for c in configs if not context.has_config(c)]
        if missing_configs:
            return f"Missing required config: {missing_configs}"
        
        return None
