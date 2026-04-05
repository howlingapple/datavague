#!/usr/bin/env python3
"""
Checkpoint 存储基类
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from typing import Optional, List, Dict, Any


@dataclass
class CheckpointRecord:
    """状态检查点记录"""
    thread_id: str           # 线程/会话ID
    checkpoint_ns: str       # 命名空间
    checkpoint_id: str       # 检查点ID
    parent_checkpoint_id: Optional[str]  # 父检查点
    
    state: Dict[str, Any]    # 状态数据
    metadata: Dict[str, Any] # 元数据
    
    created_at: datetime
    updated_at: datetime
    node_name: str           # 当前节点
    step_count: int          # 执行步数


class CheckpointStorage(ABC):
    """状态持久化存储基类"""
    
    @abstractmethod
    def get(self, thread_id: str, checkpoint_id: Optional[str] = None) -> Optional[CheckpointRecord]:
        """获取指定检查点，默认最新"""
        pass
    
    @abstractmethod
    def put(self, record: CheckpointRecord) -> None:
        """保存检查点"""
        pass
    
    @abstractmethod
    def list_checkpoints(self, thread_id: str, limit: int = 10) -> List[CheckpointRecord]:
        """列出历史检查点"""
        pass
    
    @abstractmethod
    def delete(self, thread_id: str, checkpoint_id: Optional[str] = None) -> None:
        """删除检查点"""
        pass
    
    @abstractmethod
    def list_threads(self) -> List[str]:
        """列出所有会话ID"""
        pass
