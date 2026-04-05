#!/usr/bin/env python3
"""
控制台输出工具

提供彩色输出、表格渲染等功能
"""

import sys
from typing import List, Dict, Any, Optional
from datetime import datetime


class Colors:
    """ANSI 颜色代码"""
    RESET = "\033[0m"
    BOLD = "\033[1m"
    DIM = "\033[2m"
    
    # 前景色
    BLACK = "\033[30m"
    RED = "\033[31m"
    GREEN = "\033[32m"
    YELLOW = "\033[33m"
    BLUE = "\033[34m"
    MAGENTA = "\033[35m"
    CYAN = "\033[36m"
    WHITE = "\033[37m"
    
    # 背景色
    BG_BLACK = "\033[40m"
    BG_RED = "\033[41m"
    BG_GREEN = "\033[42m"
    BG_YELLOW = "\033[43m"
    BG_BLUE = "\033[44m"
    BG_MAGENTA = "\033[45m"
    BG_CYAN = "\033[46m"
    BG_WHITE = "\033[47m"


class Console:
    """控制台输出类"""
    
    def __init__(self, use_color: bool = True):
        self.use_color = use_color and sys.platform != "win32"
        
    def print(self, text: str = "", end: str = "\n", color: str = None):
        """打印文本"""
        if color and self.use_color:
            text = f"{color}{text}{Colors.RESET}"
        print(text, end=end)
        
    def info(self, text: str):
        """信息输出"""
        self.print(f"[INFO] {text}", color=Colors.BLUE)
        
    def success(self, text: str):
        """成功输出"""
        self.print(f"[OK] {text}", color=Colors.GREEN)
        
    def warning(self, text: str):
        """警告输出"""
        self.print(f"[WARN] {text}", color=Colors.YELLOW)
        
    def error(self, text: str):
        """错误输出"""
        self.print(f"[ERROR] {text}", color=Colors.RED)
        
    def bold(self, text: str) -> str:
        """加粗文本"""
        if self.use_color:
            return f"{Colors.BOLD}{text}{Colors.RESET}"
        return text
        
    def dim(self, text: str) -> str:
        """暗淡文本"""
        if self.use_color:
            return f"{Colors.DIM}{text}{Colors.RESET}"
        return text
        
    def header(self, text: str, width: int = 60):
        """打印标题"""
        self.print()
        self.print("=" * width, color=Colors.CYAN)
        self.print(text.center(width), color=Colors.CYAN + Colors.BOLD)
        self.print("=" * width, color=Colors.CYAN)
        
    def separator(self, width: int = 60):
        """分隔线"""
        self.print("-" * width, color=Colors.DIM)
        
    def table(self, headers: List[str], rows: List[List[str]], widths: List[int] = None):
        """
        打印简单表格
        
        Args:
            headers: 表头
            rows: 行数据
            widths: 列宽度（可选，自动计算）
        """
        if not rows:
            self.print("(无数据)")
            return
            
        # 自动计算列宽
        if widths is None:
            widths = []
            for i, header in enumerate(headers):
                max_width = len(header)
                for row in rows:
                    if i < len(row):
                        max_width = max(max_width, len(str(row[i])))
                widths.append(min(max_width + 2, 50))  # 最大50字符
        
        # 打印表头
        header_line = "|"
        for i, header in enumerate(headers):
            header_line += f" {self.bold(header):<{widths[i]}}|"
        self.print(header_line)
        
        # 分隔线
        sep = "+"
        for w in widths:
            sep += "-" * (w + 2) + "+"
        self.print(sep, color=Colors.DIM)
        
        # 打印行
        for row in rows:
            line = "|"
            for i, cell in enumerate(row):
                if i < len(widths):
                    text = str(cell)[:widths[i]]  # 截断
                    line += f" {text:<{widths[i]}}|"
            self.print(line)
            
    def session_badge(self, session_id: str, is_active: bool = False) -> str:
        """会话标签"""
        if is_active:
            return f"{Colors.GREEN}[●]{Colors.RESET} {session_id[:8]}..."
        return f"{Colors.DIM}[○]{Colors.RESET} {session_id[:8]}..."
        
    def skill_badge(self, skill_name: str) -> str:
        """Skill 标签"""
        return f"{Colors.CYAN}[{skill_name}]{Colors.RESET}"
        
    def assistant(self, text: str):
        """助手输出"""
        self.print(f"{Colors.GREEN}助手:{Colors.RESET} {text}")
        
    def user_prompt(self) -> str:
        """用户提示符"""
        return f"{Colors.YELLOW}用户:{Colors.RESET} "


# 全局控制台实例
console = Console()
