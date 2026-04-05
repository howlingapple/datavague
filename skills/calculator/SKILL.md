---
name: calculator
description: |
  数学计算器。
  
  当需要进行数学计算时调用此Skill。
  
  支持基本运算：
  - 加减乘除: +, -, *, /
  - 幂运算: **
  - 括号优先级
  
  确保使用此Skill当用户需要：
  - 进行数值计算
  - 验证数学结果
  - 处理财务计算
category: skill
metadata:
  {
    "version": "1.0.0",
    "author": "system",
    "tags": ["math", "calculation"],
    "requires": {},
    "tools": ["calculate"]
  }
---

# 计算器技能

## 功能说明

执行数学表达式计算。

## 使用方式

提供数学表达式，返回计算结果。

## 示例

- "1 + 2 * 3" → 7
- "(10 + 5) / 3" → 5.0
- "2 ** 10" → 1024
