#!/usr/bin/env python3
"""
模型客户端
封装 ModelBackend，提供统一的模型交互接口
支持工具调用解析和执行
"""

import re
import json
import sys
from pathlib import Path
from typing import List, Dict, Any, Optional, AsyncGenerator
from dataclasses import dataclass

sys.path.insert(0, str(Path(__file__).parent.parent))

from model.backends.base import ModelBackend
from model.preloader import ModelPreloader


@dataclass
class GenerationResult:
    """生成结果"""
    content: str
    tool_calls: List[Dict[str, Any]] = None
    usage: Dict[str, int] = None
    finish_reason: str = "stop"

    def __post_init__(self):
        if self.tool_calls is None:
            self.tool_calls = []
        if self.usage is None:
            self.usage = {}


class ModelClient:
    """模型客户端"""

    def __init__(self, backend: ModelBackend = None):
        self.backend = backend
        self._tool_parser = ToolCallParser()

    async def generate(
        self,
        messages: List[Dict[str, str]],
        tools: List[Dict] = None,
        max_tokens: int = 512,
        temperature: float = 0.7,
        top_p: float = 0.9,
    ) -> GenerationResult:
        """
        生成回复

        Args:
            messages: 聊天历史（OpenAI 标准格式）
            tools: 可用工具列表
            max_tokens: 最大生成token数
            temperature: 温度
            top_p: top_p采样

        Returns:
            GenerationResult 包含内容和工具调用
        """
        if self.backend is None:
            raise RuntimeError("模型后端未初始化")

        if not self.backend.is_ready:
            raise RuntimeError("模型后端未就绪")

        print(f"[ModelClient] 开始生成，messages 数量: {len(messages)}")
        response = self.backend.generate(
            messages=messages,
            max_new_tokens=max_tokens,
            temperature=temperature,
            top_p=top_p,
        )
        print(f"[ModelClient] 生成完成，response长度: {len(response)}, 前100字符: {response[:100]!r}")

        # 解析工具调用
        content, tool_calls = self._tool_parser.parse(response)
        print(f"[ModelClient] 解析工具调用: 原始内容长度={len(response)}, 清理后长度={len(content)}, 工具调用数={len(tool_calls)}")

        return GenerationResult(
            content=content,
            tool_calls=tool_calls,
            usage={"prompt_tokens": sum(len(m.get('content', '')) for m in messages), "completion_tokens": len(response)},
        )

    async def stream_generate(
        self,
        messages: List[Dict[str, str]],
        tools: List[Dict] = None,
        max_tokens: int = 512,
        temperature: float = 0.7,
        top_p: float = 0.9,
    ) -> AsyncGenerator[str, None]:
        """
        流式生成回复

        Args:
            messages: 聊天历史（OpenAI 标准格式）
            tools: 可用工具列表
            max_tokens: 最大生成token数
            temperature: 温度
            top_p: top_p采样

        Yields:
            生成的文本片段
        """
        if self.backend is None:
            raise RuntimeError("模型后端未初始化")

        if not self.backend.is_ready:
            raise RuntimeError("模型后端未就绪")

        print(f"[ModelClient] 开始流式生成，messages 数量: {len(messages)}")

        for chunk in self.backend.stream_generate(
            messages=messages,
            max_new_tokens=max_tokens,
            temperature=temperature,
            top_p=top_p,
        ):
            yield chunk


class ToolCallParser:
    """工具调用解析器"""

    TOOL_CALL_PATTERN = re.compile(
        r'<tool_call>\s*(\{.*?\})\s*</tool_call>',
        re.DOTALL
    )

    def parse(self, text: str) -> tuple[str, List[Dict]]:
        """
        解析文本中的工具调用

        Args:
            text: 模型生成的文本

        Returns:
            (清理后的文本, 工具调用列表)
        """
        tool_calls = []

        # 查找所有工具调用
        matches = self.TOOL_CALL_PATTERN.findall(text)

        for match in matches:
            try:
                tool_call = json.loads(match)
                tool_calls.append(tool_call)
            except json.JSONDecodeError:
                # JSON解析失败，跳过
                continue

        # 移除工具调用标记，保留其他内容
        clean_text = self.TOOL_CALL_PATTERN.sub('', text).strip()

        return clean_text, tool_calls

    def has_tool_call(self, text: str) -> bool:
        """检查是否包含工具调用"""
        return bool(self.TOOL_CALL_PATTERN.search(text))


# 便捷函数
async def quick_generate(
    message: str,
    system_prompt: str = "",
    model_name: str = None,
) -> str:
    """快速生成回复"""
    backend = ModelPreloader.get_or_load_model(model_name) if model_name else None
    client = ModelClient(backend)

    messages = []
    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})
    messages.append({"role": "user", "content": message})

    result = await client.generate(messages)
    return result.content
