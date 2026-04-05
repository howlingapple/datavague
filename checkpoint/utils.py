#!/usr/bin/env python3
"""
Checkpoint 工具函数

提供便捷的状态持久化操作
"""

from typing import Optional
from config import AppConfig, load_config
from .json import JSONCheckpointStorage
from .langgraph_adapter import LangGraphCheckpointAdapter


def create_checkpointer(config: Optional[AppConfig] = None) -> Optional[LangGraphCheckpointAdapter]:
    """
    创建 Checkpoint 适配器
    
    Args:
        config: 应用配置（可选）
        
    Returns:
        LangGraphCheckpointAdapter 或 None（如果禁用）
    """
    if config is None:
        config = load_config()
    
    checkpoint_config = config.checkpoint
    
    # 检查是否启用
    if not checkpoint_config.enabled:
        return None
    
    # 根据存储类型创建
    if checkpoint_config.storage_type == "json":
        storage = JSONCheckpointStorage(checkpoint_config.json.base_dir)
        return LangGraphCheckpointAdapter(storage)
    
    # 其他类型预留
    # elif checkpoint_config.storage_type == "sqlite":
    #     from .sqlite import SQLiteCheckpointStorage
    #     storage = SQLiteCheckpointStorage(checkpoint_config.sqlite.db_path)
    #     return LangGraphCheckpointAdapter(storage)
    
    return None


def get_checkpoint_storage(config: Optional[AppConfig] = None) -> Optional[JSONCheckpointStorage]:
    """
    获取原始存储对象（用于直接操作）
    
    Args:
        config: 应用配置（可选）
        
    Returns:
        JSONCheckpointStorage 或 None
    """
    if config is None:
        config = load_config()
    
    if not config.checkpoint.enabled:
        return None
    
    if config.checkpoint.storage_type == "json":
        return JSONCheckpointStorage(config.checkpoint.json.base_dir)
    
    return None
