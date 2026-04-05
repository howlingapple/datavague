#!/usr/bin/env python3
"""
工具基础类型

定义工具的接口和数据结构
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Dict, Any, List, Optional, Callable, Awaitable
from enum import Enum


class ToolParameterType(str, Enum):
    """参数类型"""
    STRING = "string"
    INTEGER = "integer"
    NUMBER = "number"
    BOOLEAN = "boolean"
    ARRAY = "array"
    OBJECT = "object"


@dataclass
class ToolParameter:
    """工具参数定义"""
    name: str
    description: str
    type: ToolParameterType = ToolParameterType.STRING
    required: bool = True
    default: Any = None
    enum: Optional[List[Any]] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典 (用于 JSON Schema)"""
        result = {
            "type": self.type.value,
            "description": self.description,
        }
        if self.enum:
            result["enum"] = self.enum
        if self.default is not None:
            result["default"] = self.default
        return result


@dataclass
class ToolDefinition:
    """工具定义"""
    name: str
    description: str
    parameters: List[ToolParameter] = field(default_factory=list)
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典 (用于模型)"""
        properties = {}
        required = []
        
        for param in self.parameters:
            properties[param.name] = param.to_dict()
            if param.required:
                required.append(param.name)
        
        return {
            "name": self.name,
            "description": self.description,
            "parameters": {
                "type": "object",
                "properties": properties,
                "required": required,
            }
        }
    
    def to_prompt_text(self) -> str:
        """转换为提示词文本"""
        lines = [
            f"### {self.name}",
            f"{self.description}",
            "",
            "参数:",
        ]
        
        for param in self.parameters:
            req_mark = " (必填)" if param.required else " (可选)"
            lines.append(f"  - {param.name}: {param.description}{req_mark}")
        
        return "\n".join(lines)


@dataclass
class ToolResult:
    """工具执行结果"""
    success: bool
    data: Any = None
    error: Optional[str] = None
    
    # 元数据
    execution_time_ms: Optional[float] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    @classmethod
    def success_result(cls, data: Any, **kwargs) -> "ToolResult":
        """创建成功结果"""
        return cls(success=True, data=data, **kwargs)
    
    @classmethod
    def error_result(cls, error: str, **kwargs) -> "ToolResult":
        """创建错误结果"""
        return cls(success=False, error=error, **kwargs)
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "success": self.success,
            "data": self.data,
            "error": self.error,
        }


@dataclass
class ToolContext:
    """工具执行上下文"""
    
    # Agent 信息
    agent_id: Optional[str] = None
    session_id: Optional[str] = None
    
    # 运行时依赖
    model_client: Any = None
    memory_manager: Any = None
    vector_store: Any = None
    
    # 配置
    config: Dict[str, Any] = field(default_factory=dict)
    
    # 工作区
    workspace_dir: Optional[str] = None
    
    # 自定义数据
    custom: Dict[str, Any] = field(default_factory=dict)


class BaseTool(ABC):
    """工具基类"""
    
    def __init__(self, context: Optional[ToolContext] = None):
        self.context = context or ToolContext()
    
    @property
    @abstractmethod
    def definition(self) -> ToolDefinition:
        """工具定义"""
        pass
    
    @abstractmethod
    async def execute(self, arguments: Dict[str, Any]) -> ToolResult:
        """
        执行工具
        
        Args:
            arguments: 参数字典
        
        Returns:
            ToolResult
        """
        pass
    
    def validate_arguments(self, arguments: Dict[str, Any]) -> Optional[str]:
        """
        验证参数
        
        Returns:
            错误信息，如果验证通过返回 None
        """
        definition = self.definition
        
        for param in definition.parameters:
            if param.required and param.name not in arguments:
                return f"Missing required parameter: {param.name}"
            
            if param.name in arguments:
                value = arguments[param.name]
                
                # 类型检查
                if param.type == ToolParameterType.STRING and not isinstance(value, str):
                    return f"Parameter {param.name} must be a string"
                elif param.type == ToolParameterType.INTEGER and not isinstance(value, int):
                    return f"Parameter {param.name} must be an integer"
                elif param.type == ToolParameterType.NUMBER and not isinstance(value, (int, float)):
                    return f"Parameter {param.name} must be a number"
                elif param.type == ToolParameterType.BOOLEAN and not isinstance(value, bool):
                    return f"Parameter {param.name} must be a boolean"
                
                # 枚举检查
                if param.enum and value not in param.enum:
                    return f"Parameter {param.name} must be one of {param.enum}"
        
        return None
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return self.definition.to_dict()
