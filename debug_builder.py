#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Debug workflow builder"""

import traceback
import sys
sys.path.insert(0, 'f:\学习资料\qwen3.5')

try:
    from agent_dispatcher.workflow_builder import WorkflowBuilder
    print('[OK] WorkflowBuilder 导入成功')
    
    builder = WorkflowBuilder()
    print('[OK] Builder 创建成功')
    
    config = builder.get_dispatcher_config()
    print('[OK] Config 加载成功')
    print(f'  Workflows: {list(config.workflows.keys())}')
except Exception as e:
    print(f'[ERR] 错误: {e}')
    traceback.print_exc()
