#!/usr/bin/env python3
"""模型后端统一接口"""

from abc import ABC, abstractmethod
from typing import Iterator, List, Dict, Any


class ModelBackend(ABC):
    """模型后端抽象基类

    所有模型后端（本地、API、未来其他）必须实现此接口。
    上层 ModelClient / AgentRuntime 只依赖此接口，不感知具体实现。
    """

    @property
    @abstractmethod
    def is_ready(self) -> bool:
        """后端是否就绪"""
        ...

    @property
    @abstractmethod
    def model_name(self) -> str:
        """当前加载的模型名称"""
        ...

    @abstractmethod
    def generate(
        self,
        messages: List[Dict[str, str]],
        max_new_tokens: int = 512,
        temperature: float = 0.7,
        top_p: float = 0.9,
        **kwargs,
    ) -> str:
        """同步生成文本

        Args:
            messages: OpenAI 标准 messages 格式
            max_new_tokens: 最大生成 token 数
            temperature: 温度
            top_p: top_p 采样

        Returns:
            生成的文本
        """
        ...

    @abstractmethod
    def stream_generate(
        self,
        messages: List[Dict[str, str]],
        max_new_tokens: int = 1024,
        temperature: float = 0.7,
        top_p: float = 0.9,
        **kwargs,
    ) -> Iterator[str]:
        """流式生成文本

        Args:
            messages: OpenAI 标准 messages 格式
            max_new_tokens: 最大生成 token 数
            temperature: 温度
            top_p: top_p 采样

        Yields:
            每次生成的文本片段
        """
        ...
