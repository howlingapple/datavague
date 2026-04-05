#!/usr/bin/env python3
"""
API 服务器主入口

整合 Gateway 和 Agent Dispatcher，提供 HTTP API 服务。
"""

import sys
from pathlib import Path

# 添加项目根目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent))

from fastapi import FastAPI
from gateway import GatewayConfig
from bridge import GatewayAgentBridge
from config.loader import load_config


def create_app(config_path: str = None) -> FastAPI:
    """
    创建 FastAPI 应用
    
    Args:
        config_path: 配置文件路径
        
    Returns:
        FastAPI 应用实例
    """
    # 加载配置
    config_dict = load_config(config_path)
    server_config = config_dict.get("server", {})
    
    # 创建 GatewayConfig
    gateway_config = GatewayConfig(
        host=server_config.get("host", "0.0.0.0"),
        port=server_config.get("port", 8003),
        rate_limit_max_attempts=server_config.get("rate_limit_max_attempts", 20),
        rate_limit_window_ms=server_config.get("rate_limit_window_ms", 60000)
    )
    
    # 创建桥接器
    bridge = GatewayAgentBridge(gateway_config)
    
    # 返回 FastAPI 应用
    return bridge.gateway.app


# 全局应用实例（延迟加载）
_app = None

def get_app() -> FastAPI:
    """获取或创建 FastAPI 应用实例"""
    global _app
    if _app is None:
        # 默认使用 config/default.yaml
        default_config = Path(__file__).parent.parent / "config" / "default.yaml"
        _app = create_app(str(default_config))
    return _app

# 兼容导出
app = get_app()


if __name__ == "__main__":
    import uvicorn
    
    config = load_config()
    server_config = config.get("server", {})
    
    uvicorn.run(
        "api.server:app",
        host=server_config.get("host", "0.0.0.0"),
        port=server_config.get("port", 8003),
        workers=server_config.get("workers", 1)
    )
