#!/usr/bin/env python3
"""
速率限制器 (Rate Limiter)

实现类似 OpenClaw 的 createAuthRateLimiter，支持：
- 滑动窗口计数
- 自动锁定机制
- 按客户端 IP 限流
"""

import time
import threading
from typing import Dict, Optional, List
from dataclasses import dataclass, field
from collections import defaultdict


@dataclass
class RateLimitEntry:
    """速率限制条目"""
    attempts: List[float] = field(default_factory=list)  # 尝试时间戳列表
    locked_until: Optional[float] = None  # 锁定直到时间
    
    def clean_old_attempts(self, window_ms: float):
        """清理过期尝试记录"""
        cutoff = time.time() - (window_ms / 1000)
        self.attempts = [t for t in self.attempts if t > cutoff]
    
    def is_locked(self) -> bool:
        """检查是否被锁定"""
        if self.locked_until is None:
            return False
        return time.time() < self.locked_until
    
    def get_retry_after_ms(self) -> int:
        """获取剩余锁定时间（毫秒）"""
        if self.locked_until is None:
            return 0
        remaining = self.locked_until - time.time()
        return max(0, int(remaining * 1000))


@dataclass
class RateLimitResult:
    """速率限制检查结果"""
    allowed: bool
    retry_after_ms: int = 0
    attempts_remaining: int = 0
    is_locked: bool = False


class RateLimiter:
    """
    速率限制器
    
    基于滑动窗口实现，支持：
    - 最大尝试次数限制
    - 时间窗口限制
    - 自动锁定机制
    - 定期清理过期记录
    """
    
    def __init__(
        self,
        max_attempts: int = 20,
        window_ms: float = 60_000,  # 60秒
        lockout_ms: float = 60_000,  # 锁定60秒
        exempt_loopback: bool = True
    ):
        self.max_attempts = max_attempts
        self.window_ms = window_ms
        self.lockout_ms = lockout_ms
        self.exempt_loopback = exempt_loopback
        
        # 存储客户端记录
        self._entries: Dict[str, RateLimitEntry] = {}
        self._lock = threading.RLock()
    
    def check(self, client_key: str, scope: str = "default") -> RateLimitResult:
        """
        检查是否允许请求
        
        Args:
            client_key: 客户端标识（通常是 IP）
            scope: 限流作用域
            
        Returns:
            RateLimitResult
        """
        # 本地地址豁免
        if self.exempt_loopback and self._is_loopback(client_key):
            return RateLimitResult(allowed=True)
        
        key = f"{scope}:{client_key}"
        
        with self._lock:
            entry = self._entries.get(key)
            if entry is None:
                return RateLimitResult(
                    allowed=True,
                    attempts_remaining=self.max_attempts
                )
            
            # 清理过期记录
            entry.clean_old_attempts(self.window_ms)
            
            # 检查锁定状态
            if entry.is_locked():
                return RateLimitResult(
                    allowed=False,
                    retry_after_ms=entry.get_retry_after_ms(),
                    attempts_remaining=0,
                    is_locked=True
                )
            
            # 检查尝试次数
            if len(entry.attempts) >= self.max_attempts:
                # 锁定客户端
                entry.locked_until = time.time() + (self.lockout_ms / 1000)
                return RateLimitResult(
                    allowed=False,
                    retry_after_ms=self.lockout_ms,
                    attempts_remaining=0,
                    is_locked=True
                )
            
            return RateLimitResult(
                allowed=True,
                attempts_remaining=self.max_attempts - len(entry.attempts)
            )
    
    def record_failure(self, client_key: str, scope: str = "default"):
        """记录失败尝试"""
        if self.exempt_loopback and self._is_loopback(client_key):
            return
        
        key = f"{scope}:{client_key}"
        
        with self._lock:
            entry = self._entries.get(key)
            if entry is None:
                entry = RateLimitEntry()
                self._entries[key] = entry
            
            entry.attempts.append(time.time())
    
    def record_success(self, client_key: str, scope: str = "default"):
        """记录成功（可选：重置计数）"""
        # 可以选择在成功时重置计数
        # self.reset(client_key, scope)
        pass
    
    def reset(self, client_key: str, scope: str = "default"):
        """重置客户端限制"""
        key = f"{scope}:{client_key}"
        
        with self._lock:
            if key in self._entries:
                del self._entries[key]
    
    def _is_loopback(self, client_key: str) -> bool:
        """检查是否为本地地址"""
        loopback_prefixes = [
            "127.",
            "::1",
            "localhost",
        ]
        return any(client_key.startswith(prefix) for prefix in loopback_prefixes)
    
    def prune_expired(self):
        """清理过期记录"""
        cutoff = time.time() - (self.window_ms / 1000)
        
        with self._lock:
            expired_keys = []
            for key, entry in self._entries.items():
                entry.clean_old_attempts(self.window_ms)
                if not entry.attempts and not entry.is_locked():
                    expired_keys.append(key)
            
            for key in expired_keys:
                del self._entries[key]


def normalize_client_ip(
    ip: Optional[str],
    trusted_proxies: Optional[List[str]] = None
) -> str:
    """
    规范化客户端 IP
    
    处理代理转发的情况，提取真实客户端 IP。
    """
    if not ip:
        return "unknown"
    
    # 处理 IPv6 映射的 IPv4
    if ip.startswith("::ffff:"):
        ip = ip[7:]
    
    return ip


def is_local_request(ip: str) -> bool:
    """检查是否为本地请求"""
    local_prefixes = [
        "127.",
        "10.",
        "192.168.",
        "172.16.",
        "172.17.",
        "172.18.",
        "172.19.",
        "172.20.",
        "172.21.",
        "172.22.",
        "172.23.",
        "172.24.",
        "172.25.",
        "172.26.",
        "172.27.",
        "172.28.",
        "172.29.",
        "172.30.",
        "172.31.",
        "::1",
        "localhost",
    ]
    return any(ip.startswith(prefix) for prefix in local_prefixes)
