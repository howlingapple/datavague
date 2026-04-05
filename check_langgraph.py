#!/usr/bin/env python3
"""检查 LangGraph 内置功能"""

print("=== LangGraph 内置 Checkpointer ===")

try:
    from langgraph.checkpoint.memory import MemorySaver
    print("[OK] MemorySaver - 内存存储")
except ImportError as e:
    print(f"[ERR] MemorySaver: {e}")

try:
    from langgraph.checkpoint.sqlite import SqliteSaver
    print("[OK] SqliteSaver - SQLite存储")
except ImportError as e:
    print(f"[ERR] SqliteSaver: {e}")

try:
    from langgraph.checkpoint.base import BaseCheckpointSaver
    print("[OK] BaseCheckpointSaver - 基类接口")
except ImportError as e:
    print(f"[ERR] BaseCheckpointSaver: {e}")

print("\n=== LangGraph 状态管理 ===")

try:
    from langgraph.graph import StateGraph
    from typing import TypedDict
    
    class TestState(TypedDict):
        message: str
    
    graph = StateGraph(TestState)
    print("[OK] StateGraph - 状态图构建")
    print("[OK] TypedDict - 状态类型定义")
except ImportError as e:
    print(f"[ERR] StateGraph: {e}")

print("\n=== 我们的自定义实现 ===")

try:
    from checkpoint.json import JSONCheckpointStorage
    print("[WARN] JSONCheckpointStorage - 自定义实现（可能与LangGraph重叠）")
except ImportError as e:
    print(f"[INFO] JSONCheckpointStorage: {e}")

try:
    from checkpoint.base import CheckpointStorage
    print("[WARN] CheckpointStorage - 自定义基类（可能与LangGraph重叠）")
except ImportError as e:
    print(f"[INFO] CheckpointStorage: {e}")
