#!/usr/bin/env python3
"""
CLI 模块

提供命令行交互界面，支持：
- 交互式对话 (chat)
- 单次执行 (run)
- Skill 管理 (skill)
- 会话管理 (session)
- 配置查看 (config)

使用方式:
    python -m cli                    # 启动交互式对话
    python -m cli run "query"        # 单次执行
    python -m cli skill list         # 列出 Skills
    python -m cli session list       # 列出会话
    python -m cli config show        # 显示配置
"""

__version__ = "1.0.0"
__all__ = ["main"]
