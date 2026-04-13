#!/usr/bin/env python3
"""魔搭社区 / OpenAI 兼容 API 模型后端"""

from typing import Iterator, List, Dict, Any
from openai import OpenAI

from .base import ModelBackend


class APIModelBackend(ModelBackend):
    """在线 API 模型后端

    基于 OpenAI 兼容接口，支持魔搭社区等在线模型服务。
    """

    def __init__(self, base_url: str, api_key: str, model_id: str, enable_thinking: bool = False):
        self._client = OpenAI(base_url=base_url, api_key=api_key)
        self._model_id = model_id
        self._enable_thinking = enable_thinking
        self._ready = True

    @property
    def is_ready(self) -> bool:
        return self._ready

    @property
    def model_name(self) -> str:
        return self._model_id

    def _get_extra_body(self) -> Dict[str, Any]:
        """获取 extra_body 参数"""
        return {
            "enable_thinking": self._enable_thinking,
        }

    def generate(
        self,
        messages: List[Dict[str, str]],
        max_new_tokens: int = 512,
        temperature: float = 0.7,
        top_p: float = 0.9,
        **kwargs,
    ) -> str:
        response = self._client.chat.completions.create(
            model=self._model_id,
            messages=messages,
            max_tokens=max_new_tokens,
            temperature=temperature,
            top_p=top_p,
            stream=False,
            extra_body=self._get_extra_body(),
        )
        if not response.choices:
            print(f"[APIModelBackend] Warning: Empty response from API")
            return ""
        return response.choices[0].message.content or ""

    def stream_generate(
        self,
        messages: List[Dict[str, str]],
        max_new_tokens: int = 512,
        temperature: float = 0.7,
        top_p: float = 0.9,
        **kwargs,
    ) -> Iterator[str]:
        response = self._client.chat.completions.create(
            model=self._model_id,
            messages=messages,
            max_tokens=max_new_tokens,
            temperature=temperature,
            top_p=top_p,
            stream=True,
            extra_body=self._get_extra_body(),
        )
        for chunk in response:
            if chunk.choices:
                delta = chunk.choices[0].delta
                # 处理思考内容
                if hasattr(delta, 'reasoning_content') and delta.reasoning_content:
                    yield f"<think>{delta.reasoning_content}</think>"
                # 处理最终答案
                if delta.content:
                    yield delta.content
