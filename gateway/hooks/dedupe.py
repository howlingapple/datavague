#!/usr/bin/env python3
"""
去重缓存 (Dedupe Cache)

实现类似 OpenClaw 的 hookReplayCache，支持：
- 基于 TTL 的自动过期
- 最大容量限制
- LRU 淘汰策略
"""

import time
import threading
from typing import Optional, Dict, Any
from dataclasses import dataclass, field
from collections import OrderedDict


@dataclass
class DedupeEntry:
    """去重缓存条目"""
    run_id: str
    timestamp_ms: int
    metadata: Dict[str, Any] = field(default_factory=dict)


class DedupeCache:
    """
    去重缓存
    
    用于实现幂等性，防止重复处理相同的请求。
    基于 LRU 策略，支持 TTL 过期。
    """
    
    def __init__(
        self,
        ttl_ms: int = 300_000,  # 默认5分钟
        max_size: int = 1000
    ):
        self.ttl_ms = ttl_ms
        self.max_size = max_size
        
        # 使用 OrderedDict 实现 LRU
        self._cache: OrderedDict[str, DedupeEntry] = OrderedDict()
        self._lock = threading.RLock()
    
    def get(self, key: Optional[str], now_ms: Optional[int] = None) -> Optional[str]:
        """
        获取缓存的 runId
        
        Args:
            key: 缓存 key
            now_ms: 当前时间戳（毫秒），不传则自动获取
            
        Returns:
            缓存的 runId，不存在或已过期则返回 None
        """
        if not key:
            return None
        
        if now_ms is None:
            now_ms = int(time.time() * 1000)
        
        with self._lock:
            entry = self._cache.get(key)
            if entry is None:
                return None
            
            # 检查是否过期
            if now_ms - entry.timestamp_ms > self.ttl_ms:
                # 过期，删除
                del self._cache[key]
                return None
            
            # 移动到末尾（最近使用）
            self._cache.move_to_end(key)
            
            return entry.run_id
    
    def set(
        self,
        key: Optional[str],
        run_id: str,
        now_ms: Optional[int] = None,
        metadata: Optional[Dict[str, Any]] = None
    ):
        """
        设置缓存
        
        Args:
            key: 缓存 key
            run_id: 运行 ID
            now_ms: 当前时间戳（毫秒）
            metadata: 额外元数据
        """
        if not key:
            return
        
        if now_ms is None:
            now_ms = int(time.time() * 1000)
        
        with self._lock:
            # 如果已存在，先删除
            if key in self._cache:
                del self._cache[key]
            
            # 检查容量，淘汰最旧的
            while len(self._cache) >= self.max_size:
                self._cache.popitem(last=False)
            
            # 添加新条目
            self._cache[key] = DedupeEntry(
                run_id=run_id,
                timestamp_ms=now_ms,
                metadata=metadata or {}
            )
    
    def delete(self, key: str) -> bool:
        """
        删除缓存条目
        
        Returns:
            是否成功删除
        """
        with self._lock:
            if key in self._cache:
                del self._cache[key]
                return True
            return False
    
    def prune(self, now_ms: Optional[int] = None) -> int:
        """
        清理过期条目
        
        Returns:
            清理的条目数量
        """
        if now_ms is None:
            now_ms = int(time.time() * 1000)
        
        expired_keys = []
        
        with self._lock:
            for key, entry in self._cache.items():
                if now_ms - entry.timestamp_ms > self.ttl_ms:
                    expired_keys.append(key)
            
            for key in expired_keys:
                del self._cache[key]
        
        return len(expired_keys)
    
    def clear(self):
        """清空缓存"""
        with self._lock:
            self._cache.clear()
    
    def size(self) -> int:
        """获取当前缓存大小"""
        with self._lock:
            return len(self._cache)
    
    def get_stats(self) -> Dict[str, Any]:
        """获取缓存统计信息"""
        with self._lock:
            now_ms = int(time.time() * 1000)
            
            total = len(self._cache)
            expired = sum(
                1 for entry in self._cache.values()
                if now_ms - entry.timestamp_ms > self.ttl_ms
            )
            
            return {
                "total_entries": total,
                "expired_entries": expired,
                "valid_entries": total - expired,
                "max_size": self.max_size,
                "ttl_ms": self.ttl_ms,
                "usage_percent": round(total / self.max_size * 100, 2) if self.max_size > 0 else 0
            }


class InMemoryCache:
    """
    通用内存缓存
    
    可用于缓存各种临时数据。
    """
    
    def __init__(
        self,
        ttl_ms: int = 60_000,  # 默认1分钟
        max_size: int = 1000
    ):
        self.ttl_ms = ttl_ms
        self.max_size = max_size
        self._cache: OrderedDict[str, Any] = OrderedDict()
        self._timestamps: Dict[str, int] = {}
        self._lock = threading.RLock()
    
    def get(self, key: str) -> Optional[Any]:
        """获取缓存值"""
        with self._lock:
            if key not in self._cache:
                return None
            
            # 检查过期
            timestamp = self._timestamps.get(key, 0)
            now_ms = int(time.time() * 1000)
            
            if now_ms - timestamp > self.ttl_ms:
                # 过期
                del self._cache[key]
                del self._timestamps[key]
                return None
            
            # 移动到末尾
            self._cache.move_to_end(key)
            
            return self._cache[key]
    
    def set(self, key: str, value: Any):
        """设置缓存值"""
        with self._lock:
            # 检查容量
            while len(self._cache) >= self.max_size:
                old_key, _ = self._cache.popitem(last=False)
                del self._timestamps[old_key]
            
            # 设置值
            self._cache[key] = value
            self._timestamps[key] = int(time.time() * 1000)
    
    def delete(self, key: str) -> bool:
        """删除缓存值"""
        with self._lock:
            if key in self._cache:
                del self._cache[key]
                del self._timestamps[key]
                return True
            return False
