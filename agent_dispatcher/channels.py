#!/usr/bin/env python3
"""
消息通道 (Message Channels)

支持：
- CLI: 本地命令行
- HTTP: HTTP 接口
"""

from typing import Dict, Any, Optional, Callable
from enum import Enum


class MessageChannel(str, Enum):
    """消息通道"""
    CLI = "cli"
    HTTP = "http"
    INTERNAL = "internal"


def is_deliverable_channel(channel: str) -> bool:
    """是否是可投递通道"""
    return channel in [MessageChannel.CLI.value, MessageChannel.HTTP.value]


def normalize_channel(channel: Optional[str]) -> Optional[str]:
    """规范化通道名称"""
    if not channel:
        return None
    
    channel_lower = channel.lower().strip()
    
    if channel_lower in ["cli", "terminal", "console"]:
        return MessageChannel.CLI.value
    
    if channel_lower in ["http", "web", "api"]:
        return MessageChannel.HTTP.value
    
    if channel_lower in ["internal", "none", "null"]:
        return MessageChannel.INTERNAL.value
    
    return channel_lower


class ChannelRouter:
    """
    通道路由器
    
    管理消息投递到不同通道。
    """
    
    def __init__(self):
        self._handlers: Dict[str, Callable[[Dict[str, Any]], None]] = {}
    
    def register_handler(
        self,
        channel: str,
        handler: Callable[[Dict[str, Any]], None]
    ):
        """
        注册通道处理器
        
        Args:
            channel: 通道名称
            handler: 处理函数
        """
        self._handlers[channel] = handler
    
    def route(
        self,
        channel: str,
        message: Dict[str, Any]
    ) -> bool:
        """
        路由消息到通道
        
        Args:
            channel: 通道名称
            message: 消息内容
            
        Returns:
            是否成功
        """
        handler = self._handlers.get(channel)
        if handler:
            try:
                handler(message)
                return True
            except Exception as e:
                print(f"[ChannelRouter] Failed to route to {channel}: {e}")
        
        return False


class DeliveryPlan:
    """
    投递计划
    
    规划消息如何投递。
    """
    
    def __init__(
        self,
        channel: Optional[str] = None,
        to: Optional[str] = None,
        account_id: Optional[str] = None,
        thread_id: Optional[str] = None,
        deliver: bool = False
    ):
        self.resolved_channel = channel or MessageChannel.INTERNAL.value
        self.resolved_to = to
        self.resolved_account_id = account_id
        self.resolved_thread_id = thread_id
        self.deliver = deliver
    
    @classmethod
    def resolve(
        cls,
        session_entry: Optional[Any],
        requested_channel: Optional[str],
        explicit_to: Optional[str],
        explicit_thread_id: Optional[str],
        account_id: Optional[str],
        wants_delivery: bool,
        turn_source_channel: Optional[str] = None,
        turn_source_to: Optional[str] = None,
        turn_source_account_id: Optional[str] = None
    ) -> "DeliveryPlan":
        """
        解析投递计划
        
        Args:
            session_entry: 会话条目
            requested_channel: 请求的通道
            explicit_to: 明确的目标
            explicit_thread_id: 明确的线程 ID
            account_id: 账户 ID
            wants_delivery: 是否希望投递
            turn_source_channel: 来源通道
            turn_source_to: 来源目标
            turn_source_account_id: 来源账户
            
        Returns:
            DeliveryPlan
        """
        # 确定通道
        resolved_channel = requested_channel
        if not resolved_channel and session_entry:
            resolved_channel = session_entry.last_channel
        if not resolved_channel:
            resolved_channel = turn_source_channel
        if not resolved_channel:
            resolved_channel = MessageChannel.INTERNAL.value
        
        resolved_channel = normalize_channel(resolved_channel)
        
        # 确定目标
        resolved_to = explicit_to
        if not resolved_to and session_entry:
            resolved_to = session_entry.last_to
        if not resolved_to:
            resolved_to = turn_source_to
        
        # 确定账户
        resolved_account_id = account_id
        if not resolved_account_id and session_entry:
            resolved_account_id = session_entry.last_account_id
        if not resolved_account_id:
            resolved_account_id = turn_source_account_id
        
        # 确定线程
        resolved_thread_id = explicit_thread_id
        
        # 确定是否投递
        deliver = wants_delivery and resolved_channel != MessageChannel.INTERNAL.value
        
        return cls(
            channel=resolved_channel,
            to=resolved_to,
            account_id=resolved_account_id,
            thread_id=resolved_thread_id,
            deliver=deliver
        )


def resolve_outbound_target(
    plan: DeliveryPlan,
    cfg: Optional[Dict] = None
) -> Dict[str, Any]:
    """
    解析出站目标
    
    Args:
        plan: 投递计划
        cfg: 配置
        
    Returns:
        目标信息
    """
    if not plan.deliver:
        return {"ok": False, "reason": "delivery not requested"}
    
    if not is_deliverable_channel(plan.resolved_channel):
        return {"ok": False, "reason": f"channel not deliverable: {plan.resolved_channel}"}
    
    return {
        "ok": True,
        "channel": plan.resolved_channel,
        "to": plan.resolved_to,
        "accountId": plan.resolved_account_id,
        "threadId": plan.resolved_thread_id
    }
