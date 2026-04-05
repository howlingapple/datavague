#!/usr/bin/env python3
"""
CLI 模块入口

允许通过 `python -m cli` 直接运行
"""

import asyncio
import sys
from cli.main import main

if __name__ == "__main__":
    asyncio.run(main())
