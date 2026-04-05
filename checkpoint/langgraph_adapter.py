#!/usr/bin/env python3
"""
LangGraph CheckpointSaver 适配器

将 JSONCheckpointStorage 适配为 LangGraph 的 BaseCheckpointSaver 接口
"""

from typing import Any, Optional
from datetime import datetime
from uuid import uuid4

from langgraph.checkpoint.base import BaseCheckpointSaver, Checkpoint

from .base import CheckpointRecord
from .json import JSONCheckpointStorage


class LangGraphCheckpointAdapter(BaseCheckpointSaver):
    """
    LangGraph 检查点存储适配器
    
    包装 JSONCheckpointStorage 以符合 LangGraph 接口
    """
    
    def __init__(self, storage: Optional[JSONCheckpointStorage] = None, base_dir: str = "./checkpoints"):
        super().__init__()
        self.storage = storage or JSONCheckpointStorage(base_dir)
    
    def get(self, config: dict) -> Optional[Checkpoint]:
        """
        获取检查点
        
        LangGraph 调用方式：
        - config["configurable"]["thread_id"] 获取会话ID
        - config["configurable"].get("checkpoint_id") 获取指定版本
        """
        thread_id = config.get("configurable", {}).get("thread_id")
        checkpoint_id = config.get("configurable", {}).get("checkpoint_id")
        
        if not thread_id:
            return None
        
        record = self.storage.get(thread_id, checkpoint_id)
        if not record:
            return None
        
        # 转换为 LangGraph Checkpoint 格式
        return Checkpoint(
            thread_id=record.thread_id,
            checkpoint_ns=record.checkpoint_ns,
            checkpoint_id=record.checkpoint_id,
            parent_checkpoint_id=record.parent_checkpoint_id,
            state=record.state,
            metadata=record.metadata,
        )
    
    def put(self, config: dict, checkpoint: Checkpoint) -> None:
        """
        保存检查点
        """
        thread_id = config.get("configurable", {}).get("thread_id")
        if not thread_id:
            # 生成临时 thread_id
            thread_id = str(uuid4())
        
        # 从 checkpoint 中提取信息
        record = CheckpointRecord(
            thread_id=thread_id,
            checkpoint_ns=getattr(checkpoint, 'checkpoint_ns', ''),
            checkpoint_id=getattr(checkpoint, 'checkpoint_id', str(uuid4())),
            parent_checkpoint_id=getattr(checkpoint, 'parent_checkpoint_id', None),
            state=getattr(checkpoint, 'state', {}),
            metadata=getattr(checkpoint, 'metadata', {}),
            created_at=datetime.now(),
            updated_at=datetime.now(),
            node_name=getattr(checkpoint, 'metadata', {}).get('node_name', 'unknown'),
            step_count=getattr(checkpoint, 'metadata', {}).get('step', 0),
        )
        
        self.storage.put(record)
    
    def list(self, config: dict, limit: int = 10, before: Optional[dict] = None) -> list:
        """
        列出历史检查点
        """
        thread_id = config.get("configurable", {}).get("thread_id")
        if not thread_id:
            return []
        
        records = self.storage.list_checkpoints(thread_id, limit)
        
        # 转换为 Checkpoint 对象
        checkpoints = []
        for record in records:
            if before and record.checkpoint_id == before.get("checkpoint_id"):
                break
            checkpoints.append(Checkpoint(
                thread_id=record.thread_id,
                checkpoint_ns=record.checkpoint_ns,
                checkpoint_id=record.checkpoint_id,
                parent_checkpoint_id=record.parent_checkpoint_id,
                state=record.state,
                metadata=record.metadata,
            ))
        
        return checkpoints
    
    def delete(self, config: dict) -> None:
        """
        删除检查点
        """
        thread_id = config.get("configurable", {}).get("thread_id")
        checkpoint_id = config.get("configurable", {}).get("checkpoint_id")
        
        if thread_id:
            self.storage.delete(thread_id, checkpoint_id)
