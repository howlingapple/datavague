#!/usr/bin/env python3
"""
工具执行器

解析模型输出的工具调用，执行工具并返回结果
"""

import re
import json
import time
from dataclasses import dataclass, field
from typing import Dict, Any, List, Optional
from .base import BaseTool, ToolResult
from .registry import ToolRegistry


@dataclass
class ToolCall:
    """工具调用"""
    name: str
    arguments: Dict[str, Any]
    call_id: Optional[str] = None
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ToolCall":
        """从字典创建"""
        return cls(
            name=data.get("name", ""),
            arguments=data.get("arguments", {}),
            call_id=data.get("id"),
        )

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        result = {
            "name": self.name,
            "arguments": self.arguments,
        }
        if self.call_id is not None:
            result["id"] = self.call_id
        return result


@dataclass
class ToolCallResult:
    """工具调用结果"""
    call: ToolCall
    result: ToolResult
    execution_time_ms: float = 0.0
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "call": {
                "name": self.call.name,
                "arguments": self.call.arguments,
            },
            "result": self.result.to_dict(),
            "execution_time_ms": self.execution_time_ms,
        }


class ToolExecutor:
    """工具执行器"""
    
    # 工具调用正则表达式 (匹配 <tool_call>{...}</tool_call>)
    TOOL_CALL_RE = re.compile(
        r'<tool_call>\s*(\{.*?\})\s*</tool_call>',
        re.DOTALL
    )
    
    def __init__(self, registry: Optional[ToolRegistry] = None):
        self.registry = registry or ToolRegistry()
        self.errors: List[str] = []
    
    def parse_tool_calls(self, text: str) -> List[ToolCall]:
        """
        从文本中解析工具调用
        
        Args:
            text: 模型输出的文本
        
        Returns:
            工具调用列表
        """
        calls = []
        
        # 查找所有 <tool_call>...</tool_call>
        for match in self.TOOL_CALL_RE.finditer(text):
            json_str = match.group(1)
            try:
                data = json.loads(json_str)
                calls.append(ToolCall.from_dict(data))
            except json.JSONDecodeError as e:
                self.errors.append(f"Failed to parse tool call: {e}")
        
        # 如果没有匹配到标签，尝试直接解析 JSON
        if not calls:
            try:
                data = json.loads(text)
                if isinstance(data, dict) and "name" in data:
                    calls.append(ToolCall.from_dict(data))
                elif isinstance(data, list):
                    for item in data:
                        if isinstance(item, dict) and "name" in item:
                            calls.append(ToolCall.from_dict(item))
            except json.JSONDecodeError:
                pass
        
        return calls
    
    async def execute(self, call: ToolCall) -> ToolCallResult:
        """
        执行单个工具调用

        Args:
            call: 工具调用

        Returns:
            工具调用结果
        """
        start_time = time.time()
        print(f"[ToolExecutor] Executing tool: {call.name}, arguments={call.arguments}")
        print(f"[ToolExecutor] Registry tool names: {self.registry.get_tool_names()[:20]}")

        # 获取工具
        tool = self.registry.get_tool(call.name)

        if not tool:
            print(f"[ToolExecutor] Tool not found: {call.name}")
            result = ToolResult.error_result(f"Tool not found: {call.name}")
            return ToolCallResult(
                call=call,
                result=result,
                execution_time_ms=(time.time() - start_time) * 1000,
            )

        # 验证参数
        validation_error = tool.validate_arguments(call.arguments)
        if validation_error:
            print(f"[ToolExecutor] Validation error for {call.name}: {validation_error}")
            result = ToolResult.error_result(validation_error)
            return ToolCallResult(
                call=call,
                result=result,
                execution_time_ms=(time.time() - start_time) * 1000,
            )

        # 执行工具
        try:
            result = await tool.execute(call.arguments)
            print(f"[ToolExecutor] Tool {call.name} executed successfully, success={result.success}, metadata={result.metadata}")
        except Exception as e:
            print(f"[ToolExecutor] Tool {call.name} execution failed: {e}")
            result = ToolResult.error_result(f"Tool execution failed: {str(e)}")

        execution_time = (time.time() - start_time) * 1000

        return ToolCallResult(
            call=call,
            result=result,
            execution_time_ms=execution_time,
        )
    
    async def execute_all(self, calls: List[ToolCall]) -> List[ToolCallResult]:
        """
        执行多个工具调用
        
        Args:
            calls: 工具调用列表
        
        Returns:
            工具调用结果列表
        """
        results = []
        for call in calls:
            result = await self.execute(call)
            results.append(result)
        return results
    
    async def execute_from_text(self, text: str) -> List[ToolCallResult]:
        """
        从文本解析并执行工具调用
        
        Args:
            text: 模型输出的文本
        
        Returns:
            工具调用结果列表
        """
        calls = self.parse_tool_calls(text)
        if not calls:
            return []
        return await self.execute_all(calls)
    
    def format_result_for_model(self, result: ToolCallResult) -> str:
        """
        将工具结果格式化为模型可读的文本
        
        Args:
            result: 工具调用结果
        
        Returns:
            格式化后的文本
        """
        lines = [
            f"<tool_result>",
            f"  <tool>{result.call.name}</tool>",
        ]
        
        if result.result.success:
            lines.append(f"  <success>true</success>")
            if result.result.data is not None:
                data_str = json.dumps(result.result.data, ensure_ascii=False, indent=2)
                lines.append(f"  <data>{data_str}</data>")
        else:
            lines.append(f"  <success>false</success>")
            if result.result.error:
                lines.append(f"  <error>{result.result.error}</error>")
        
        lines.append(f"</tool_result>")
        
        return "\n".join(lines)
    
    def format_results_for_model(self, results: List[ToolCallResult]) -> str:
        """格式化多个工具结果"""
        if not results:
            return ""
        
        sections = [self.format_result_for_model(r) for r in results]
        return "\n\n".join(sections)
    
    def get_errors(self) -> List[str]:
        """获取错误列表"""
        return self.errors.copy()
    
    def clear_errors(self):
        """清除错误"""
        self.errors.clear()
