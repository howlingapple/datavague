#!/usr/bin/env python3
"""
交互式对话命令

提供 REPL 风格的交互界面
"""

import sys
import asyncio
from typing import Optional
from pathlib import Path

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from cli.utils.console import Console, Colors
from cli.core.runtime_client import RuntimeClient
from cli.core.history import HistoryManager

# BridgeClient 动态导入（处理可选依赖）
BridgeClient = None
try:
    from cli.core.bridge_client import BridgeClient
except ImportError:
    from cli.core.bridge_client_stub import BridgeClient


class ChatCommand:
    """交互式对话命令"""
    
    def __init__(self, console: Console = None):
        self.console = console or Console()
        self.history = HistoryManager()
        self.client = None
        self.current_session_id: Optional[str] = None
        self.current_agent_id: Optional[str] = None  # 从配置获取默认 agent
        
    def _get_default_agent_id(self) -> str:
        """从配置获取默认 agent ID"""
        try:
            from config.loader import load_config
            cfg = load_config()
            # 使用配置中的 default_agent_id 或第一个 agent
            if cfg.agents and cfg.agents.default_agent_id:
                return cfg.agents.default_agent_id
            if cfg.agents and cfg.agents.list:
                return cfg.agents.list[0].id
        except Exception as e:
            print(f"[ChatCommand] 警告: 获取默认 agent 失败: {e}")
        return "main"  # 最终回退
        
    async def run(self, mode: str = "runtime", agent_id: str = None,
                  session_id: str = None, config_path: str = None):
        """
        运行交互式对话
        
        Args:
            mode: 运行模式 (runtime|bridge)
            agent_id: Agent ID
            session_id: 初始会话ID
            config_path: 配置文件路径
        """
        # 如果没有指定 agent_id，从配置获取默认 agent
        if agent_id is None:
            agent_id = self._get_default_agent_id()
        self.current_agent_id = agent_id
        
        # 初始化客户端
        if mode == "bridge":
            self.console.info("使用 Bridge 模式（完整链路）")
            self.client = BridgeClient(config_path)
        else:
            self.console.info("使用 Runtime 模式（直连）")
            self.client = RuntimeClient(agent_id=agent_id)
        
        await self.client.initialize()
        
        # 恢复会话
        if session_id:
            self.current_session_id = session_id
            self.console.info(f"恢复会话: {session_id[:8]}...")
        
        # 打印欢迎信息
        self._print_welcome(mode)
        
        # 对话循环
        await self._chat_loop(mode)
        
        # 清理
        await self.client.close()
        
    def _print_welcome(self, mode: str):
        """打印欢迎信息"""
        self.console.header("DataVague CLI", width=60)
        self.console.print(f"模式: {self.console.bold(mode)}")
        self.console.print(f"Agent: {self.console.bold(self.current_agent_id)}")
        if self.current_session_id:
            self.console.print(f"会话: {self.console.bold(self.current_session_id[:8] + '...')}")
        self.console.print()
        self.console.print("可用命令:")
        self.console.print("  /help    - 显示帮助")
        self.console.print("  /exit    - 退出")
        self.console.print("  /clear   - 清空当前会话")
        self.console.print("  /skills  - 显示本次使用的 Skills")
        self.console.print("  /sessions- 列出所有会话")
        self.console.print("  /switch  - 切换会话")
        self.console.print("  /status  - 显示系统状态")
        self.console.separator()
        
    async def _chat_loop(self, mode: str):
        """对话主循环"""
        while True:
            try:
                # 用户输入
                user_input = input(self.console.user_prompt()).strip()
                
                if not user_input:
                    continue
                
                # 处理命令
                if user_input.startswith("/"):
                    should_continue = await self._handle_command(user_input, mode)
                    if not should_continue:
                        break
                    continue
                
                # 发送消息
                await self._send_message(user_input, mode)
                
            except KeyboardInterrupt:
                self.console.print("\n")
                break
            except EOFError:
                break
            except Exception as e:
                self.console.error(f"错误: {e}")
        
        self.console.print("再见！")
        
    async def _handle_command(self, cmd: str, mode: str) -> bool:
        """
        处理内置命令
        
        Returns:
            是否继续循环
        """
        cmd = cmd.lower()
        
        if cmd == "/exit":
            return False
            
        elif cmd == "/help":
            self._print_help()
            
        elif cmd == "/clear":
            self.current_session_id = None
            self.console.success("会话已清空")
            
        elif cmd == "/skills":
            self._show_skills()
            
        elif cmd == "/sessions":
            self._list_sessions()
            
        elif cmd.startswith("/switch "):
            session_id = cmd[8:].strip()
            self._switch_session(session_id)
            
        elif cmd == "/status":
            self._show_status()
            
        else:
            self.console.warning(f"未知命令: {cmd}")
            
        return True
    
    async def _send_message(self, message: str, mode: str):
        """发送消息"""
        self.console.print(f"{Colors.DIM}[处理中...]{Colors.RESET}")
        
        try:
            print(f"[DEBUG] _send_message: mode={mode}, agent_id={self.current_agent_id}, session_id={self.current_session_id}")
            
            if mode == "bridge":
                print(f"[DEBUG] 调用 BridgeClient.chat()")
                response = await self.client.chat(
                    message, 
                    agent_id=self.current_agent_id,
                    session_id=self.current_session_id
                )
            else:
                print(f"[DEBUG] 调用 RuntimeClient.chat()")
                response = await self.client.chat(
                    message, 
                    session_id=self.current_session_id
                )
            
            print(f"[DEBUG] 收到响应: success={response.get('success')}, content_len={len(response.get('content', ''))}")
            
            if response.get("success"):
                content = response.get("content", "")
                print(f"[DEBUG] 显示助手回复: {content[:100]}...")
                self.console.assistant(content)
                
                # 更新会话ID
                new_session_id = response.get("session_id")
                if new_session_id:
                    is_new = self.current_session_id != new_session_id
                    self.current_session_id = new_session_id
                    
                    # 更新历史
                    if is_new:
                        self.history.add_session(new_session_id, self.current_agent_id)
                    else:
                        turn_count = response.get("turn_count", 0)
                        self.history.update_session(new_session_id, turn_count)
                
                # 显示使用的 skills
                tool_calls = response.get("tool_calls", [])
                if tool_calls:
                    skill_names = [tc.get("name", "unknown") for tc in tool_calls]
                    self.console.print(f"      {Colors.DIM}[使用了: {', '.join(skill_names)}]{Colors.RESET}")
            else:
                error = response.get("error", "未知错误")
                self.console.error(error)
                
        except Exception as e:
            self.console.error(f"请求失败: {e}")
    
    def _print_help(self):
        """打印帮助"""
        self.console.print()
        self.console.print("内置命令:")
        self.console.print("  /help      显示此帮助")
        self.console.print("  /exit      退出程序")
        self.console.print("  /clear     清空当前会话历史")
        self.console.print("  /skills    显示本次对话使用的 Skills")
        self.console.print("  /sessions  列出所有会话")
        self.console.print("  /switch <id> 切换到指定会话")
        self.console.print("  /status    显示系统状态")
        self.console.print()
        
    def _show_skills(self):
        """显示 Skills"""
        status = self.client.get_status()
        self.console.print(f"状态: {status}")
        
    def _list_sessions(self):
        """列出会话"""
        sessions = self.history.list_sessions()
        if not sessions:
            self.console.print("(无会话记录)")
            return
            
        self.console.print()
        self.console.print("会话列表:")
        for meta in sessions[:10]:  # 最多显示10个
            is_active = meta.session_id == self.current_session_id
            badge = self.console.session_badge(meta.session_id, is_active)
            self.console.print(f"  {badge} - {meta.agent_id} - {meta.turn_count}轮")
        self.console.print()
        
    def _switch_session(self, session_id: str):
        """切换会话"""
        # 尝试完整匹配
        meta = self.history.get_session(session_id)
        
        # 尝试前缀匹配
        if not meta:
            for sid in self.history._sessions:
                if sid.startswith(session_id):
                    meta = self.history.get_session(sid)
                    session_id = sid
                    break
        
        if meta:
            self.current_session_id = session_id
            self.current_agent_id = meta.agent_id
            self.console.success(f"切换到会话: {session_id[:8]}...")
        else:
            self.console.error("会话未找到")
            
    def _show_status(self):
        """显示状态"""
        status = self.client.get_status()
        self.console.print()
        self.console.print("系统状态:")
        for key, value in status.items():
            self.console.print(f"  {key}: {value}")
        if self.current_session_id:
            self.console.print(f"  当前会话: {self.current_session_id[:8]}...")
        self.console.print()
