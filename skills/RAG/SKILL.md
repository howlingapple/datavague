---
name: rag-pii-reader
description: |
  RAG个人信息处理文档阅读技能。阅读隐私政策、用户协议等文件，提取关键信息并回答用户问题。
  
  触发条件：用户需要理解个人信息处理文件内容，或针对此类文件提出分析、摘要、合规性查询时调用。
category: skill
metadata:
  version: "1.0.0"
  author: "system"
  tags: ["rag", "pii", "privacy", "document-reading", "compliance"]
  tools: ["read_document", "retrieve_chunks", "generate_answer"]
---

## 目标
阅读用户提供的个人信息处理相关文件（隐私政策、用户协议、个人信息保护政策、数据收集说明、Cookie政策），提取关键条款，回答用户问题，评估合规性要点。

## 输入标准
1. 文档输入（以下至少提供一项）
   - `document_path`: string - 本地文件路径（支持 .txt/.pdf/.md/.docx）
   - `document_url`: string - 可访问的在线文档URL
   - `document_text`: string - 直接粘贴的文档全文
2. `query`: string - 用户的具体问题或分析需求
3. `focus_areas`: array<string> (可选) - 重点关注领域，如 ["数据收集范围", "存储期限", "第三方共享", "用户权利", "跨境传输"]

## 执行流程
1. **文档加载**：根据输入路径/URL/文本，读取并解析原始文档内容
2. **分块与索引**：将文档按语义段落切分为chunk，建立临时检索索引
3. **检索**：依据 `query` 和 `focus_areas` 检索最相关的Top-K chunk（默认K=5）
4. **分析与生成**：结合检索到的上下文，生成针对 `query` 的结构化回答
5. **输出校验**：检查输出是否完整回答了 `query`，是否在文档中有明确依据
6. **返回结果**：输出结构化JSON及摘要说明

## 输出标准
```json
{
  "query": "用户的原始问题",
  "summary": "用2-3句话回答核心问题",
  "details": [
    {
      "point": "数据收集范围",
      "evidence": ["文档第X章第Y条：..."],
      "assessment": "文档明确说明/文档未明确说明/存在合规风险"
    }
  ],
  "relevant_chunks": [
    {
      "chunk_id": "chunk_3",
      "content": "相关原文摘要（100字以内）",
      "relevance_score": 0.92
    }
  ],
  "confidence": 0.85,
  "missing_info": ["文档未提及删除期限"]
}
```

## 目标完成退出标准
- [ ] 文档内容已成功加载并解析
- [ ] 针对 `query` 生成了直接、准确的回答
- [ ] 每个结论均有文档原文作为依据（evidence），或明确标注"文档未明确说明"
- [ ] 输出JSON格式符合上述标准，无关键字段缺失
- [ ] 当文档中信息不足以回答问题时，`missing_info` 字段已列出缺失点
