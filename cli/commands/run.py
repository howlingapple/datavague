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
        
    async def run(
        self, 
        query: str, 
        mode: str = "runtime", 
        agent_id: str = None,
        session_id: str = None, 
        config_path: str = None, 
        stream: bool = False,
        workflow: str = None,
    ):
        """
        执行单次查询
        
        Args:
            query: 查询内容
            mode: 运行模式 (runtime/bridge)
            agent_id: Agent ID
            session_id: 会话ID
            config_path: 配置文件路径
            stream: 是否流式输出
            workflow: 工作流名称（指定后走完整业务流程）
        """
        # 初始化客户端
        if mode == "bridge":
            # Bridge 模式：像外部输入一样走完整业务流程
            # 如果指定了 workflow，使用 RuntimeClient 的调度器模式
            # 否则使用传统的 BridgeClient
            if workflow:
                print(f"[INFO] Bridge 模式 + 工作流: {workflow}")
                client = RuntimeClient(
                    agent_id=agent_id,
                    workflow_name=workflow,
                    use_dispatcher=True,  # 强制使用调度器
                )
            else:
                client = BridgeClient(config_path)
        else:
            # Runtime 模式
            # 如果指定了 workflow，使用调度器模式
            # 否则使用直连模式
            if workflow:
                print(f"[INFO] Runtime 模式 + 工作流: {workflow}")
                client = RuntimeClient(
                    agent_id=agent_id,
                    workflow_name=workflow,
                    use_dispatcher=True,
                )
            else:
                print(f"[INFO] Runtime 直连模式")
                client = RuntimeClient(agent_id=agent_id)
        
        await client.initialize()
        
        try:
            if stream:
                # 流式输出
                print("[INFO] 流式输出...")
                response = await client.stream_chat(query, session_id)
            else:
                # 普通输出
                if mode == "bridge" and not workflow:
                    # 传统 BridgeClient 接口
                    response = await client.chat(query, agent_id=agent_id, session_id=session_id)
                else:
                    # RuntimeClient 统一接口
                    response = await client.chat(query, session_id=session_id)
            
            if response.get("success"):
                content = response.get("content", "")
                print(content)
                
                # 如果有会话ID，打印到stderr
                new_session_id = response.get("session_id")
                if new_session_id:
                    print(f"[INFO] 会话ID: {new_session_id}", file=sys.stderr)
                    
                # 如果有元数据，打印调试信息
                metadata = response.get("metadata")
                if metadata:
                    print(f"[DEBUG] 元数据: {metadata}", file=sys.stderr)
            else:
                error = response.get("error", "未知错误")
                print(f"[ERROR] {error}", file=sys.stderr)
                sys.exit(1)
                
        finally:
            await client.close()
