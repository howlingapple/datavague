# DataVague - 智能数据处理服务

基于 Qwen3.5-0.8B 模型的智能数据处理服务，专注于个人信息去标识化（PII De-identification），遵循中国国家标准 GB/T 37964-2019。

## 项目特点

- **AI 驱动的 PII 处理**：使用大模型智能识别和脱敏个人敏感信息
- **分层架构设计**：API → Gateway → Bridge → Agent Dispatcher → Agent Runtime → Skills → Model
- **LangGraph 编排**：基于 LangGraph 的 Agent 工作流编排
- **OpenClaw-style Skills**：声明式 Skill 定义，支持动态加载
- **纯 CPU 运行**：无需 GPU，普通机器即可运行

## 快速开始

### 1. 环境准备

```bash
# 进入项目目录
cd datavague

# 安装依赖（如果尚未安装）
..\venv\Scripts\pip install -r requirements.txt
```

### 2. 启动服务

```bash
# 方式1：使用启动脚本（推荐）
python api\startup.py

# 方式2：直接启动 API 服务
python api\server.py

# 方式3：使用 uvicorn
uvicorn api.server:app --host 0.0.0.0 --port 8003
```

服务启动后访问：
- API 文档：http://localhost:8003/docs
- 健康检查：http://localhost:8003/health

### 3. 使用 CLI 工具

```bash
# 进入 datavague 目录
cd datavague

# 启动交互式对话（默认）
python -m cli

# 单次执行
python -m cli run "你好，请介绍一下自己"

# 列出所有 Skills
python -m cli skill list

# 列出会话
python -m cli session list

# 显示配置
python -m cli config show
```

### 4. 测试服务

```bash
# 运行 Skills 模块测试
..\venv\Scripts\python tests\unit\test_skills.py
```

## CLI 命令参考

| 命令 | 说明 | 示例 |
|------|------|------|
| `chat` | 交互式对话（默认） | `python -m cli chat` |
| `run` | 单次执行 | `python -m cli run "你好"` |
| `skill list` | 列出 Skills | `python -m cli skill list` |
| `session list` | 列出会话 | `python -m cli session list` |
| `config show` | 显示配置 | `python -m cli config show` |

### CLI 选项

```bash
python -m cli [选项] [命令]

选项:
  --mode {runtime,bridge}  运行模式: runtime(直连) 或 bridge(完整链路)
  --config PATH           配置文件路径
  --no-color             禁用彩色输出
  --version              显示版本

命令:
  chat                   交互式对话
  run                    单次执行
  skill                  Skill 管理
  session                会话管理
  config                 配置管理
```

## 核心功能

### PII 去标识化

系统自动识别并脱敏以下类型的个人敏感信息：

- **个人身份信息**：姓名、身份证号、手机号、邮箱、地址
- **金融信息**：银行卡号、账户信息
- **位置信息**：GPS 坐标、IP 地址
- **生物特征**：指纹、面部识别数据

### 双 Skill 架构

1. **pii-detector**：识别文本中的 PII
2. **pii-masker**：对识别的 PII 进行脱敏处理

## API 接口

### 同步对话

```bash
POST http://localhost:8003/chat
Content-Type: application/json

{
    "query": "张三的手机号是13812345678",
    "session_id": "可选，不传则创建新会话",
    "params": {
        "temperature": 0.7,
        "max_new_tokens": 512
    }
}
```

### 流式对话（SSE）

```bash
POST http://localhost:8003/chat/stream
Content-Type: application/json

{
    "query": "你好"
}
```

### Agent 执行

```bash
POST http://localhost:8003/agent
Content-Type: application/json

{
    "message": "需要处理的文本",
    "agent_id": "pii-agent"
}
```

### 获取状态

```bash
GET http://localhost:8003/status
GET http://localhost:8003/health
GET http://localhost:8003/ready
```

## 配置文件

编辑 `config/default.yaml` 调整参数：

```yaml
server:
  host: "0.0.0.0"
  port: 8003

model:
  path: "F:\\学习资料\\qwen3.5\\Qwen3.5-0.8B"
  device: "cpu"
  max_length: 2048

session:
  max_sessions: 100
  timeout: 3600
  context_window: 10

generation:
  max_new_tokens: 512
  temperature: 0.7
  top_p: 0.9

log:
  level: "INFO"
```

## 项目结构

datavague/
├── api/                      # API 入口层
│   ├── server.py             # FastAPI 主服务
│   └── startup.py            # 启动脚本
│
├── bridge/                   # 桥接层
│   └── gateway_agent.py      # Gateway ↔ Dispatcher 桥接
│
├── gateway/                  # 网关层
│   ├── server.py             # 网关服务器
│   ├── router.py             # 请求路由
│   ├── hooks/                # Hooks 处理
│   ├── auth/                 # 认证限流
│   └── probes/               # 健康检查
│
├── agent_dispatcher/         # Agent 调度层 (LangGraph)
│   ├── graph_handlers.py     # LangGraph 处理器
│   ├── registry.py           # Agent 注册表
│   ├── session.py            # 会话管理
│   └── runtime_bridge.py     # Runtime 桥接
│
├── agent_runtime/            # Agent 运行时层
│   ├── agent.py              # AgentRuntime 主类
│   ├── prompt/               # 提示词构建
│   ├── memory/               # 记忆管理
│   ├── model/                # 模型客户端
│   ├── skills/               # Skills 模块
│   │   ├── parser.py         # SKILL.md 解析器
│   │   ├── loader.py         # Skills 加载器
│   │   ├── gating.py         # Gating 引擎
│   │   ├── snapshot.py       # Skills 快照
│   │   └── registry.py       # Skills 注册表
│   └── tools/                # Tools 模块
│       ├── base.py           # 工具基类
│       ├── factory.py        # 工具工厂
│       ├── registry.py       # 工具注册表
│       └── executor.py       # 工具执行器
│
├── skills/                   # Skills 定义目录
│   ├── pii-detector/         # PII 识别 Skill
│   │   └── SKILL.md
│   ├── pii-masker/           # PII 脱敏 Skill
│   │   └── SKILL.md
│   └── calculator/           # 计算器 Skill
│       └── SKILL.md
│
├── model/                    # 模型层
│   └── manager.py            # 模型管理器
│
├── config/                   # 配置中心
│   ├── loader.py             # 配置加载器
│   └── default.yaml          # 默认配置
│
├── cli/                      # 命令行工具
│   ├── main.py               # CLI 主入口
│   ├── commands/             # 命令实现
│   │   ├── chat.py           # 交互式对话
│   │   ├── run.py            # 单次执行
│   │   ├── skill.py          # Skill 管理
│   │   ├── session.py        # 会话管理
│   │   └── config.py         # 配置管理
│   ├── core/                 # 核心功能
│   │   ├── bridge_client.py  # Bridge 客户端
│   │   ├── runtime_client.py # Runtime 客户端
│   │   └── history.py        # 历史记录
│   └── utils/                # 工具函数
│       ├── console.py        # 控制台输出
│       └── validators.py     # 输入验证
│
├── tests/                    # 测试目录
│   └── unit/                 # 单元测试
│       └── test_skills.py    # Skills 模块测试
│
└── docs/                     # 文档目录
    ├── README.md             # 本文件
    ├── AGENTS.md             # AI Agent 指南
    └── architecture.md       # 架构说明
```

## 开发指南

### 添加新 Skill

1. 在 `skills/` 目录下创建新文件夹
2. 创建 `SKILL.md` 文件：

```yaml
---
name: my-skill
description: |
  Skill 描述。
  说明何时使用此 Skill。
category: skill
metadata:
  version: "1.0.0"
  tags: ["tag1", "tag2"]
  tools: ["my_tool"]
---

# My Skill

## 功能说明
...
```

3. Skill 会自动被 `SkillsLoader` 加载

### 添加新 Tool

1. 创建工具类继承 `BaseTool`：

```python
from agent_runtime.tools import BaseTool, ToolDefinition, ToolParameter, ToolParameterType

class MyTool(BaseTool):
    @property
    def definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="my_tool",
            description="工具描述",
            parameters=[
                ToolParameter(name="input", type=ToolParameterType.STRING, required=True)
            ]
        )
    
    async def execute(self, arguments: Dict[str, Any]) -> str:
        return f"结果: {arguments.get('input')}"
```

2. 注册到工具工厂：

```python
from agent_runtime.tools import get_tool_factory_registry

factory_registry = get_tool_factory_registry()
factory_registry.register("my_tool", lambda ctx: MyTool())
```

## 命令行工具

```bash
# 基础 CLI（直接模型交互）
..\venv\Scripts\python cli\basic.py

# 高级 CLI（带 Agent 和 Skills）
..\venv\Scripts\python cli\advanced.py
```

## 环境变量

```bash
# 指定配置文件路径
set CONFIG_PATH=custom_config.yaml

# 启动服务
..\venv\Scripts\python api\server.py
```

## 测试

```bash
# 运行 Skills 模块测试
cd datavague
..\venv\Scripts\python tests\unit\test_skills.py
```

## 技术栈

| 层级 | 技术 |
|------|------|
| Web 框架 | FastAPI + Uvicorn |
| ML 框架 | PyTorch + Transformers |
| 模型来源 | ModelScope |
| 编排引擎 | LangGraph |
| Skills 系统 | OpenClaw-style SKILL.md |
| 配置管理 | YAML |

## 相关文档

- [AGENTS.md](AGENTS.md) - AI Agent 详细指南
- [architecture.md](architecture.md) - 架构设计说明

## 许可证

MIT License
