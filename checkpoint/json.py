#!/usr/bin/env python3
"""
JSON 文件存储实现
"""

import json
import os
import shutil
from datetime import datetime
from pathlib import Path
from typing import Optional, List, Dict, Any
from uuid import uuid4

from .base import CheckpointStorage, CheckpointRecord


class JSONCheckpointStorage(CheckpointStorage):
    """JSON 文件持久化实现"""
    
    def __init__(self, base_dir: str = "./checkpoints"):
        self.base_dir = Path(base_dir)
        self.base_dir.mkdir(parents=True, exist_ok=True)
        
        # 创建索引文件
        self.index_file = self.base_dir / "index.jsonl"
    
    def _get_thread_dir(self, thread_id: str) -> Path:
        """获取会话目录"""
        # 使用哈希避免特殊字符
        safe_id = thread_id.replace("/", "_").replace("\\", "_")
        return self.base_dir / "sessions" / safe_id
    
    def _record_to_dict(self, record: CheckpointRecord) -> Dict[str, Any]:
        """记录转字典"""
        return {
            "thread_id": record.thread_id,
            "checkpoint_ns": record.checkpoint_ns,
            "checkpoint_id": record.checkpoint_id,
            "parent_checkpoint_id": record.parent_checkpoint_id,
            "state": record.state,
            "metadata": record.metadata,
            "created_at": record.created_at.isoformat(),
            "updated_at": record.updated_at.isoformat(),
            "node_name": record.node_name,
            "step_count": record.step_count,
        }
    
    def _dict_to_record(self, data: Dict[str, Any]) -> CheckpointRecord:
        """字典转记录"""
        return CheckpointRecord(
            thread_id=data["thread_id"],
            checkpoint_ns=data.get("checkpoint_ns", ""),
            checkpoint_id=data["checkpoint_id"],
            parent_checkpoint_id=data.get("parent_checkpoint_id"),
            state=data["state"],
            metadata=data.get("metadata", {}),
            created_at=datetime.fromisoformat(data["created_at"]),
            updated_at=datetime.fromisoformat(data["updated_at"]),
            node_name=data["node_name"],
            step_count=data["step_count"],
        )
    
    def put(self, record: CheckpointRecord) -> None:
        """保存检查点"""
        thread_dir = self._get_thread_dir(record.thread_id)
        thread_dir.mkdir(parents=True, exist_ok=True)
        
        # 保存到历史文件
        filename = f"{record.step_count:04d}_{record.checkpoint_id}.json"
        filepath = thread_dir / filename
        
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(self._record_to_dict(record), f, ensure_ascii=False, indent=2)
        
        # 更新当前状态文件（软链接/复制）
        state_file = thread_dir / "state.json"
        shutil.copy2(filepath, state_file)
        
        # 更新索引
        self._update_index(record)
    
    def _update_index(self, record: CheckpointRecord) -> None:
        """更新索引文件"""
        index_entry = {
            "thread_id": record.thread_id,
            "checkpoint_id": record.checkpoint_id,
            "node_name": record.node_name,
            "step_count": record.step_count,
            "updated_at": record.updated_at.isoformat(),
            "status": record.metadata.get("status", "running"),
        }
        
        # 追加写入索引
        with open(self.index_file, 'a', encoding='utf-8') as f:
            f.write(json.dumps(index_entry, ensure_ascii=False) + '\n')
    
    def get(self, thread_id: str, checkpoint_id: Optional[str] = None) -> Optional[CheckpointRecord]:
        """获取检查点"""
        thread_dir = self._get_thread_dir(thread_id)
        
        if checkpoint_id:
            # 查找指定检查点
            for file in thread_dir.glob("*.json"):
                if file.name == "state.json":
                    continue
                if checkpoint_id in file.name:
                    with open(file, 'r', encoding='utf-8') as f:
                        return self._dict_to_record(json.load(f))
        else:
            # 返回最新（state.json）
            state_file = thread_dir / "state.json"
            if state_file.exists():
                with open(state_file, 'r', encoding='utf-8') as f:
                    return self._dict_to_record(json.load(f))
        
        return None
    
    def list_checkpoints(self, thread_id: str, limit: int = 10) -> List[CheckpointRecord]:
        """列出历史检查点"""
        thread_dir = self._get_thread_dir(thread_id)
        if not thread_dir.exists():
            return []
        
        records = []
        for file in sorted(thread_dir.glob("[0-9]*_*.json"), reverse=True):
            with open(file, 'r', encoding='utf-8') as f:
                records.append(self._dict_to_record(json.load(f)))
            if len(records) >= limit:
                break
        
        return records
    
    def delete(self, thread_id: str, checkpoint_id: Optional[str] = None) -> None:
        """删除检查点"""
        thread_dir = self._get_thread_dir(thread_id)
        
        if checkpoint_id:
            # 删除指定检查点
            for file in thread_dir.glob(f"*_{checkpoint_id}.json"):
                file.unlink()
        else:
            # 删除整个会话
            if thread_dir.exists():
                shutil.rmtree(thread_dir)
    
    def list_threads(self) -> List[str]:
        """列出所有会话ID"""
        sessions_dir = self.base_dir / "sessions"
        if not sessions_dir.exists():
            return []
        
        return [d.name for d in sessions_dir.iterdir() if d.is_dir()]
    
    def get_latest_state(self, thread_id: str) -> Optional[Dict[str, Any]]:
        """获取最新状态（便捷方法）"""
        record = self.get(thread_id)
        return record.state if record else None
