#!/usr/bin/env python3
"""
工具工厂

参考 OpenClaw 设计，使用工厂模式创建工具实例
"""

from typing import Dict, List, Optional, Callable, Any
from .base import BaseTool, ToolContext


# 工具工厂类型
ToolFactory = Callable[[ToolContext], BaseTool]


class ToolFactoryRegistry:
    """工具工厂注册表"""
    
    def __init__(self):
        self._factories: Dict[str, ToolFactory] = {}
        self._metadata: Dict[str, Dict[str, Any]] = {}
    
    def register(
        self,
        name: str,
        factory: ToolFactory,
        skill_dependencies: Optional[List[str]] = None,
        optional: bool = False,
    ):
        """
        注册工具工厂
        
        Args:
            name: 工具名称
            factory: 工具工厂函数
            skill_dependencies: 依赖的 skills
            optional: 是否为可选工具
        """
        self._factories[name] = factory
        self._metadata[name] = {
            "skill_dependencies": skill_dependencies or [],
            "optional": optional,
        }
    
    def unregister(self, name: str):
        """注销工具工厂"""
        self._factories.pop(name, None)
        self._metadata.pop(name, None)
    
    def get_factory(self, name: str) -> Optional[ToolFactory]:
        """获取工具工厂"""
        return self._factories.get(name)
    
    def has_factory(self, name: str) -> bool:
        """检查是否存在工具工厂"""
        return name in self._factories
    
    def create_tool(self, name: str, context: Optional[ToolContext] = None) -> Optional[BaseTool]:
        """
        创建工具实例
        
        Args:
            name: 工具名称
            context: 工具上下文
        
        Returns:
            工具实例或 None
        """
        factory = self.get_factory(name)
        if factory:
            return factory(context or ToolContext())
        return None
    
    def get_all_names(self) -> List[str]:
        """获取所有工具名称"""
        return list(self._factories.keys())
    
    def get_skill_dependencies(self, name: str) -> List[str]:
        """获取工具依赖的 skills"""
        return self._metadata.get(name, {}).get("skill_dependencies", [])
    
    def get_tools_for_skill(self, skill_name: str) -> List[str]:
        """获取 skill 关联的工具"""
        tools = []
        for name, meta in self._metadata.items():
            if skill_name in meta.get("skill_dependencies", []):
                tools.append(name)
        return tools
    
    def clear(self):
        """清空注册表"""
        self._factories.clear()
        self._metadata.clear()


# 全局工厂注册表
_global_factory_registry: Optional[ToolFactoryRegistry] = None


def get_tool_factory_registry() -> ToolFactoryRegistry:
    """获取全局工具工厂注册表"""
    global _global_factory_registry
    if _global_factory_registry is None:
        _global_factory_registry = ToolFactoryRegistry()
    return _global_factory_registry
