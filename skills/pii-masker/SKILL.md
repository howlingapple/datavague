---
name: pii-masker
description: |
  PII脱敏技能。对识别的敏感信息进行脱敏处理。
  
  触发条件：用户需要对已识别的PII进行脱敏时。
  
  执行：调用mask_pii工具，返回脱敏后文本。
category: skill
metadata:
  version: "2.0.0"
  author: "system"
  tags: ["pii", "privacy", "masking", "deidentification"]
  tools: ["mask_pii"]
---

## 输入
- text: string - 原始文本
- markers: array - PII标记列表（来自pii-detector）
- strategy: string - 脱敏策略（generalize|partial_mask|replacement）

## 输出
```json
{
  "masked_text": "脱敏后的文本",
  "applied_rules": ["phone_partial_mask", "name_replacement"]
}
```

## 脱敏策略
| 策略 | 说明 | 示例 |
|------|------|------|
| generalize | 泛化 | 25岁 → 20-30岁 |
| partial_mask | 部分掩盖 | 13812345678 → 138****5678 |
| replacement | 标记替换 | 张三 → [张X] |

## 执行步骤
1. 接收text、markers、strategy参数
2. 按要求将markers进行脱敏处理
3. 回填覆盖到原始文本中
4. 返回masked_text

## 完成标准
- [ ] 所有markers已脱敏
- [ ] 脱敏后文本可正常阅读
- [ ] 原始PII无法逆向恢复
- [ ] 数据格式和结构保持完整
