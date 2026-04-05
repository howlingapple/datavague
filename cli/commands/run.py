#!/usr/bin/env python3
"""
单次执行命令

支持管道和脚本调用
"""

import sys
import asyncio
from pathlib import Path

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from cli.utils.console import Console
from cli.core.runtime_client import RuntimeClient

# BridgeClient 动态导入（处理可选依赖）
BridgeClient = None
try:
    from cli.core.bridge_client import BridgeClient
except ImportError:
    from cli.core.bridge_client_stub import BridgeClient


class RunCommand:
    """单次执行命令"""
    
    def __init__(self, console: Console = None):
        self.console = console or Console()
        
    async def run(self, query: str, mode: str = "runtime", agent_id: str = None,
                  session_id: str = None, config_path: str = None, stream: bool = False):
        """
        执行单次查询
        
        Args:
            query: 查询内容
            mode: 运行模式
            agent_id: Agent ID
            session_id: 会话ID
            config_path: 配置文件路径
            stream: 是否流式输出
        """
        # 初始化客户端
        if mode == "bridge":
            client = BridgeClient(config_path)
        else:
            client = RuntimeClient(agent_id=agent_id)  # RuntimeClient 构造函数会处理默认值
        
        await client.initialize()
        
        try:
            if stream:
                # 流式输出
                print("[INFO] 流式输出...")
                response = await client.stream_chat(query, session_id)
            else:
                # 普通输出
                if mode == "bridge":
                    response = await client.chat(query, agent_id=agent_id, session_id=session_id)
                else:
                    response = await client.chat(query, session_id=session_id)
            
            if response.get("success"):
                content = response.get("content", "")
                print(content)
                
                # 如果有会话ID，打印到stderr
                new_session_id = response.get("session_id")
                if new_session_id:
                    print(f"[INFO] 会话ID: {new_session_id}", file=sys.stderr)
            else:
                error = response.get("error", "未知错误")
                print(f"[ERROR] {error}", file=sys.stderr)
                sys.exit(1)
                
        finally:
            await client.close()
