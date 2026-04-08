#!/usr/bin/env python3
"""
CLI 主入口

提供命令行参数解析和命令分发
"""

import sys
import asyncio
import argparse
from pathlib import Path
from typing import List, Optional

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from cli.utils.console import Console, console
from cli.commands.chat import ChatCommand
from cli.commands.run import RunCommand
from cli.commands.skill import SkillCommand
from cli.commands.session import SessionCommand
from cli.commands.config import ConfigCommand


def create_parser() -> argparse.ArgumentParser:
    """创建参数解析器"""
    parser = argparse.ArgumentParser(
        prog="datavague-cli",
        description="DataVague CLI - 命令行交互工具",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python -m cli                          # 启动交互式对话
  python -m cli run "你好"                # 单次执行
  python -m cli skill list               # 列出所有 Skills
  python -m cli session list             # 列出会话
  python -m cli config show              # 显示配置
        """
    )
    
    parser.add_argument(
        "--version",
        action="version",
        version="%(prog)s 1.0.0"
    )
    
    parser.add_argument(
        "--mode",
        choices=["runtime", "bridge"],
        default="bridge",
        dest="global_mode",
        help="运行模式: runtime(直连) 或 bridge(完整链路)"
    )
    
    parser.add_argument(
        "--workflow", "-w",
        default=None,
        dest="global_workflow",
        help="工作流名称（指定后走完整业务流程）"
    )
    
    parser.add_argument(
        "--config",
        help="配置文件路径"
    )
    
    parser.add_argument(
        "--no-color",
        action="store_true",
        help="禁用彩色输出"
    )
    
    subparsers = parser.add_subparsers(dest="command", help="可用命令")
    
    # chat 命令（默认）
    chat_parser = subparsers.add_parser(
        "chat",
        help="启动交互式对话（默认命令）"
    )
    chat_parser.add_argument(
        "--agent",
        default=None,
        help="Agent ID (默认从配置获取)"
    )
    chat_parser.add_argument(
        "--session",
        help="初始会话ID"
    )
    
    # run 命令
    run_parser = subparsers.add_parser(
        "run",
        help="单次执行查询"
    )
    run_parser.add_argument(
        "--agent",
        default=None,
        help="Agent ID (默认从配置获取)"
    )
    run_parser.add_argument(
        "--session",
        help="会话ID"
    )
    run_parser.add_argument(
        "--stream",
        action="store_true",
        help="流式输出"
    )
    run_parser.add_argument(
        "query",
        help="查询内容"
    )
    
    # skill 命令
    skill_parser = subparsers.add_parser(
        "skill",
        help="Skill 管理"
    )
    skill_subparsers = skill_parser.add_subparsers(dest="skill_cmd")
    
    skill_subparsers.add_parser("list", help="列出所有 Skills")
    skill_subparsers.add_parser("show", help="显示 Skill 详情").add_argument("name", help="Skill 名称")
    skill_test = skill_subparsers.add_parser("test", help="测试 Skill")
    skill_test.add_argument("name", help="Skill 名称")
    
    # session 命令
    session_parser = subparsers.add_parser(
        "session",
        help="会话管理"
    )
    session_subparsers = session_parser.add_subparsers(dest="session_cmd")
    
    session_list = session_subparsers.add_parser("list", help="列出会话")
    session_list.add_argument("--limit", type=int, default=20, help="最大显示数量")
    
    session_show = session_subparsers.add_parser("show", help="显示会话详情")
    session_show.add_argument("id", help="会话ID")
    
    session_remove = session_subparsers.add_parser("remove", help="删除会话")
    session_remove.add_argument("id", help="会话ID")
    
    session_clear = session_subparsers.add_parser("clear", help="清空所有会话")
    session_clear.add_argument("--force", action="store_true", help="强制清空")
    
    # config 命令
    config_parser = subparsers.add_parser(
        "config",
        help="配置管理"
    )
    config_subparsers = config_parser.add_subparsers(dest="config_cmd")
    config_subparsers.add_parser("show", help="显示当前配置")
    config_subparsers.add_parser("paths", help="显示配置搜索路径")
    
    return parser


def _get_effective_mode(parsed) -> str:
    """
    获取有效的运行模式
    
    优先级：全局 mode > 默认值 runtime
    """
    return getattr(parsed, 'global_mode', None) or "runtime"


def _get_effective_workflow(parsed) -> Optional[str]:
    """
    获取有效的工作流名称
    
    优先级：子命令 workflow > 全局 workflow
    """
    # 子命令的 workflow（如果子命令定义了 --workflow）
    subcommand_workflow = getattr(parsed, 'workflow', None)
    # 全局的 workflow
    global_workflow = getattr(parsed, 'global_workflow', None)
    
    return subcommand_workflow or global_workflow


async def main(args: Optional[List[str]] = None):
    """
    主入口
    
    Args:
        args: 命令行参数列表
    """
    parser = create_parser()
    parsed = parser.parse_args(args)
    
    # 更新控制台颜色设置
    if parsed.no_color:
        global console
        console = Console(use_color=False)
    
    # 如果没有命令，默认启动 chat
    command = parsed.command or "chat"
    
    # 获取有效的 mode 和 workflow（支持全局和子命令的优先级合并）
    effective_mode = _get_effective_mode(parsed)
    effective_workflow = _get_effective_workflow(parsed)
    
    try:
        if command == "chat":
            cmd = ChatCommand(console)
            await cmd.run(
                mode=effective_mode,
                agent_id=getattr(parsed, 'agent', 'cli-agent'),
                session_id=getattr(parsed, 'session', None),
                config_path=parsed.config
            )
            
        elif command == "run":
            cmd = RunCommand(console)
            await cmd.run(
                query=parsed.query,
                mode=effective_mode,
                agent_id=parsed.agent,
                session_id=parsed.session,
                config_path=parsed.config,
                stream=parsed.stream,
                workflow=effective_workflow
            )
            
        elif command == "skill":
            cmd = SkillCommand(console)
            skill_cmd = parsed.skill_cmd or "list"
            
            if skill_cmd == "list":
                cmd.list()
            elif skill_cmd == "show":
                cmd.show(parsed.name)
            elif skill_cmd == "test":
                await cmd.test(parsed.name)
                
        elif command == "session":
            cmd = SessionCommand(console)
            session_cmd = parsed.session_cmd or "list"
            
            if session_cmd == "list":
                cmd.list(limit=getattr(parsed, 'limit', 20))
            elif session_cmd == "show":
                cmd.show(parsed.id)
            elif session_cmd == "remove":
                cmd.remove(parsed.id)
            elif session_cmd == "clear":
                cmd.clear(force=parsed.force)
                
        elif command == "config":
            cmd = ConfigCommand(console)
            config_cmd = parsed.config_cmd or "show"
            
            if config_cmd == "show":
                cmd.show(parsed.config)
            elif config_cmd == "paths":
                cmd.paths()
                
    except KeyboardInterrupt:
        console.print("\n已取消")
        sys.exit(130)
    except Exception as e:
        console.error(f"错误: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
