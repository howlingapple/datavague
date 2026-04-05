#!/usr/bin/env python3
"""
配置管理命令

提供配置查看功能
"""

import sys
import yaml
from pathlib import Path

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from cli.utils.console import Console
from config.loader import load_config, Config


class ConfigCommand:
    """配置管理命令"""
    
    def __init__(self, console: Console = None):
        self.console = console or Console()
        
    def show(self, config_path: str = None):
        """
        显示当前配置
        
        Args:
            config_path: 配置文件路径
        """
        try:
            config_dict = load_config(config_path)
            config = Config(config_dict)
            
            self.console.header("Configuration", width=50)
            
            # 服务器配置
            self.console.print(f"\n{self.console.bold('Server:')}")
            self.console.print(f"  Host: {config.get('server.host', 'N/A')}")
            self.console.print(f"  Port: {config.get('server.port', 'N/A')}")
            
            # 模型配置
            self.console.print(f"\n{self.console.bold('Models:')}")
            models_list = config.get('models.list', [])
            if models_list:
                for model in models_list:
                    self.console.print(f"  - {model.get('name', 'N/A')}: {model.get('path', 'N/A')}")
            else:
                self.console.print("  [无模型配置]")

            # 预加载配置
            preload = config.get('models.preload', {})
            if preload:
                self.console.print(f"\n{self.console.bold('Preload:')}")
                self.console.print(f"  Enabled: {preload.get('enabled', False)}")
                preload_models = preload.get('models', [])
                if preload_models:
                    self.console.print(f"  Models: {', '.join(preload_models)}")
            
            # 生成配置
            self.console.print(f"\n{self.console.bold('Generation:')}")
            self.console.print(f"  Max New Tokens: {config.get('generation.max_new_tokens', 'N/A')}")
            self.console.print(f"  Temperature: {config.get('generation.temperature', 'N/A')}")
            self.console.print(f"  Top P: {config.get('generation.top_p', 'N/A')}")
            
            # 会话配置
            self.console.print(f"\n{self.console.bold('Session:')}")
            self.console.print(f"  Max Sessions: {config.get('session.max_sessions', 'N/A')}")
            self.console.print(f"  Timeout: {config.get('session.timeout', 'N/A')}")
            
        except Exception as e:
            self.console.error(f"加载配置失败: {e}")
            
    def paths(self):
        """显示配置文件搜索路径"""
        import os
        
        self.console.header("Config Paths", width=50)
        
        self.console.print(f"\n{self.console.bold('搜索优先级:')}")
        self.console.print("  1. 环境变量 CONFIG_PATH")
        if os.getenv("CONFIG_PATH"):
            self.console.print(f"     → {os.getenv('CONFIG_PATH')} {'[存在]' if Path(os.getenv('CONFIG_PATH')).exists() else '[不存在]'}")
        else:
            self.console.print("     (未设置)")
            
        self.console.print("  2. ./config/local.yaml")
        local_path = Path("./config/local.yaml")
        self.console.print(f"     → {local_path.absolute()} {'[存在]' if local_path.exists() else '[不存在]'}")
        
        self.console.print("  3. ./config/default.yaml")
        default_path = Path("./config/default.yaml")
        self.console.print(f"     → {default_path.absolute()} {'[存在]' if default_path.exists() else '[不存在]'}")
