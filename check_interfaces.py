#!/usr/bin/env python3
"""检查 LangGraph 接口定义"""

from langgraph.checkpoint.base import BaseCheckpointSaver
import inspect

print("=== BaseCheckpointSaver 方法 ===")
for name, method in inspect.getmembers(BaseCheckpointSaver, predicate=inspect.isfunction):
    sig = inspect.signature(method)
    print(f"  {name}{sig}")

print("\n=== BaseCheckpointSaver 继承树 ===")
print(BaseCheckpointSaver.__mro__)

print("\n=== Checkpoint 类型 ===")
try:
    from langgraph.checkpoint.base import Checkpoint
    print(f"Checkpoint: {Checkpoint}")
    print(f"Fields: {Checkpoint.__annotations__ if hasattr(Checkpoint, '__annotations__') else 'N/A'}")
except ImportError as e:
    print(f"Checkpoint not available: {e}")

print("\n=== MemorySaver 实现参考 ===")
from langgraph.checkpoint.memory import MemorySaver
for name, method in inspect.getmembers(MemorySaver, predicate=inspect.isfunction):
    if not name.startswith('_'):
        sig = inspect.signature(method)
        print(f"  {name}{sig}")
