#!/usr/bin/env python3
"""
工具注册表

管理工具的注册和查询
"""

from typing import Dict, List, Optional, Any
from .base import BaseTool, ToolContext, ToolDefinition
from .factory import ToolFactoryRegistry, get_tool_factory_registry


class ToolRegistry:
    """工具注册表"""
    
    def __init__(self):
        # 工具工厂注册表
        self._factory_registry = get_tool_factory_registry()
        
        # 工具实例缓存
        self._instances: Dict[str, BaseTool] = {}
        
        # 工具上下文
        self._context: Optional[ToolContext] = None
    
    def set_context(self, context: ToolContext):
        """设置工具上下文"""
        self._context = context
        # 清除缓存，因为上下文变了
        self._instances.clear()
    
    def register_factory(
        self,
        name: str,
        factory,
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
        self._factory_registry.register(
            name=name,
            factory=factory,
            skill_dependencies=skill_dependencies,
            optional=optional,
        )
    
    def unregister(self, name: str):
        """注销工具"""
        self._factory_registry.unregister(name)
        self._instances.pop(name, None)
    
    def get_tool(self, name: str) -> Optional[BaseTool]:
        """
        获取工具实例
        
        优先从缓存获取，如果没有则创建
        """
        # 检查缓存
        if name in self._instances:
            return self._instances[name]
        
        # 创建新实例
        tool = self._factory_registry.create_tool(name, self._context)
        if tool:
            self._instances[name] = tool
        
        return tool
    
    def get_definition(self, name: str) -> Optional[ToolDefinition]:
        """获取工具定义"""
        tool = self.get_tool(name)
        if tool:
            return tool.definition
        return None
    
    def has_tool(self, name: str) -> bool:
        """检查是否存在工具"""
        return self._factory_registry.has_factory(name)
    
    def get_all_tools(self) -> List[BaseTool]:
        """获取所有工具实例"""
        tools = []
        for name in self._factory_registry.get_all_names():
            tool = self.get_tool(name)
            if tool:
                tools.append(tool)
        return tools
    
    def get_all_definitions(self) -> List[ToolDefinition]:
        """获取所有工具定义"""
        definitions = []
        for tool in self.get_all_tools():
            definitions.append(tool.definition)
        return definitions
    
    def get_tools_for_skill(self, skill_name: str) -> List[BaseTool]:
        """获取 skill 关联的工具"""
        tool_names = self._factory_registry.get_tools_for_skill(skill_name)
        tools = []
        for name in tool_names:
            tool = self.get_tool(name)
            if tool:
                tools.append(tool)
        return tools
    
    def get_tool_names(self) -> List[str]:
        """获取所有工具名称"""
        return self._factory_registry.get_all_names()
    
    def get_skill_dependencies(self, tool_name: str) -> List[str]:
        """获取工具依赖的 skills"""
        return self._factory_registry.get_skill_dependencies(tool_name)
    
    def to_prompt_section(self) -> str:
        """
        构建工具 prompt 章节
        
        格式:
        <available_tools>
          <tool>
            <name>tool_name</name>
            <description>...</description>
            <parameters>...</parameters>
          </tool>
        </available_tools>
        """
        definitions = self.get_all_definitions()
        
        if not definitions:
            return ""
        
        lines = ["<available_tools>"]
        
        for definition in definitions:
            lines.append(f"  <tool>")
            lines.append(f"    <name>{definition.name}</name>")
            lines.append(f"    <description>{definition.description}</description>")
            
            if definition.parameters:
                lines.append(f"    <parameters>")
                for param in definition.parameters:
                    req = "required" if param.required else "optional"
                    lines.append(f"      - {param.name} ({param.type.value}, {req}): {param.description}")
                lines.append(f"    </parameters>")
            
            lines.append(f"  </tool>")
        
        lines.append("</available_tools>")
        
        return "\n".join(lines)
    
    def clear_cache(self):
        """清除工具实例缓存"""
        self._instances.clear()
    
    def clear(self):
        """清空注册表"""
        self._factory_registry.clear()
        self._instances.clear()


# 全局工具注册表
_global_tool_registry: Optional[ToolRegistry] = None


def get_tool_registry() -> ToolRegistry:
    """获取全局工具注册表"""
    global _global_tool_registry
    if _global_tool_registry is None:
        _global_tool_registry = ToolRegistry()
    return _global_tool_registry
