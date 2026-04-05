#!/usr/bin/env python3
"""
输入验证工具
"""

import re
from typing import Optional


def validate_agent_id(agent_id: str) -> bool:
    """
    验证 Agent ID 格式
    
    规则：
    - 只能包含字母、数字、连字符、下划线
    - 长度 1-64
    """
    if not agent_id:
        return False
    if len(agent_id) > 64:
        return False
    return bool(re.match(r'^[a-zA-Z0-9_-]+$', agent_id))


def validate_session_id(session_id: str) -> bool:
    """
    验证 Session ID 格式
    
    规则：
    - 只能包含字母、数字、连字符、下划线
    - 长度 1-128
    """
    if not session_id:
        return False
    if len(session_id) > 128:
        return False
    return bool(re.match(r'^[a-zA-Z0-9_-]+$', session_id))


def validate_query(query: str) -> Optional[str]:
    """
    验证查询内容
    
    Returns:
        错误信息，如果验证通过返回 None
    """
    if not query:
        return "查询内容不能为空"
    if len(query) > 10000:
        return "查询内容过长（最大10000字符）"
    return None
