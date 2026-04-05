# DataVague - AI Agent Guide

## Project Overview

**DataVague** is an intelligent data processing service based on Qwen3.5-0.8B, designed for Personal Information (PII) de-identification following Chinese national standard GB/T 37964-2019.

### Key Characteristics

- **Model**: Qwen3.5-0.8B (Alibaba's lightweight multimodal LLM)
- **Runtime**: Pure CPU environment (no GPU required)
- **Architecture**: Layered design with Gateway, Agent Dispatcher (LangGraph), Agent Runtime, and Skills
- **Language**: Chinese (项目使用中文注释和文档)
- **Domain Focus**: Personal Information De-identification (PII masking)

## Technology Stack

| Layer | Technology |
|-------|------------|
| Web Framework | FastAPI + Uvicorn |
| ML Framework | PyTorch + Transformers (HuggingFace) |
| Model Source | ModelScope (modelscope.cn) |
| Configuration | YAML |
| HTTP Client | httpx |
| **Orchestration** | **LangGraph** |
| **Skills System** | **OpenClaw-style SKILL.md** |
| Language | Python 3.8+ |

### Dependencies

Key packages (defined in `docs/requirements.txt`):
- `fastapi>=0.135.0` - Web framework
- `uvicorn>=0.41.0` - ASGI server
- `transformers>=5.3.0` - Model loading and inference
- `torch>=2.10.0` - Deep learning framework
- `pydantic>=2.12.0` - Data validation
- `pyyaml>=6.0.0` - YAML parsing
- `langgraph>=1.1.0` - Agent workflow orchestration
- `langchain-core>=1.2.0` - LangChain core components

## Project Structure

```
datavague/
├── api/                      # API入口层
│   ├── server.py             # FastAPI主服务
│   ├── startup.py            # 启动脚本
│   └── __init__.py
│
├── bridge/                   # 桥接层
│   ├── gateway_agent.py      # Gateway ↔ Dispatcher桥接
│   └── __init__.py
│
├── gateway/                  # 网关层
│   ├── server.py             # 网关服务器主入口
│   ├── router.py             # 请求路由
│   ├── auth/                 # 认证限流
│   │   ├── rate_limit.py     # 速率限制
│   │   └── __init__.py
│   ├── hooks/                # Hooks处理
│   │   ├── handler.py        # Hooks请求处理器
│   │   ├── dedupe.py         # 去重缓存
│   │   └── __init__.py
│   ├── probes/               # 健康检查
│   │   ├── health.py         # 健康检查端点
│   │   └── __init__.py
│   └── __init__.py
│
├── agent_dispatcher/         # Agent调度层 (LangGraph)
│   ├── graph_handlers.py     # LangGraph处理器
│   ├── registry.py           # Agent注册表
│   ├── session.py            # 会话管理
│   ├── runtime_bridge.py     # Runtime桥接
│   ├── channels.py           # 消息通道路由
│   ├── selector.py           # Agent选择器
│   ├── health.py             # Agent健康检查
│   └── __init__.py
│
├── agent_runtime/            # Agent运行时层
│   ├── agent.py              # AgentRuntime主类
│   ├── dispatcher.py         # Runtime调度器
│   ├── prompt/               # 提示词构建
│   │   ├── builder.py        # 系统提示词构建器
│   │   ├── sections.py       # 提示词章节
│   │   └── __init__.py
│   ├── memory/               # 记忆管理
│   │   ├── manager.py        # 记忆管理器
│   │   ├── store.py          # 记忆存储
│   │   └── __init__.py
│   ├── model/                # 模型客户端
│   │   ├── client.py         # 模型客户端
│   │   └── __init__.py
│   ├── skills/               # Skills模块 (OpenClaw-style)
│   │   ├── parser.py         # SKILL.md解析器
│   │   ├── loader.py         # Skills加载器
│   │   ├── gating.py         # Gating引擎
│   │   ├── snapshot.py       # Skills快照
│   │   ├── registry.py       # Skills注册表
│   │   └── __init__.py
│   ├── tools/                # 工具模块
│   │   ├── base.py           # 工具基类
│   │   ├── factory.py        # 工具工厂
│   │   ├── registry.py       # 工具注册表
│   │   ├── executor.py       # 工具执行器
│   │   └── __init__.py
│   └── __init__.py
│
├── skills/                   # Skills定义目录
│   ├── pii-detector/         # PII识别Skill
│   │   └── SKILL.md
│   ├── pii-masker/           # PII脱敏Skill
│   │   └── SKILL.md
│   └── calculator/           # 计算器Skill
│       └── SKILL.md
│
├── model/                    # 模型层
│   ├── manager.py            # 模型管理器 (单例模式)
│   └── __init__.py
│
├── config/                   # 配置中心
│   ├── loader.py             # 配置加载器
│   ├── default.yaml          # 默认配置
│   └── __init__.py
│
├── cli/                      # 命令行工具
│   ├── main.py               # CLI主入口
│   ├── __main__.py           # CLI模块入口
│   ├── commands/             # 命令实现
│   │   ├── chat.py           # 交互式对话
│   │   ├── run.py            # 单次执行
│   │   ├── skill.py          # Skill管理
│   │   ├── session.py        # 会话管理
│   │   ├── config.py         # 配置管理
│   │   └── __init__.py
│   ├── core/                 # 核心功能
│   │   ├── bridge_client.py  # Bridge客户端
│   │   ├── bridge_client_abc.py  # Bridge客户端抽象
│   │   ├── bridge_client_stub.py # Bridge客户端存根
│   │   ├── runtime_client.py # Runtime客户端
│   │   ├── history.py        # 历史记录
│   │   └── __init__.py
│   ├── utils/                # 工具函数
│   │   ├── console.py        # 控制台输出
│   │   ├── validators.py     # 输入验证
│   │   └── __init__.py
│   └── __init__.py
│
├── tests/                    # 测试目录
│   ├── unit/                 # 单元测试
│   │   ├── test_skills.py    # Skills模块测试
│   │   ├── test_api.py       # API测试
│   │   ├── agent_dispatcher/ # Agent调度层测试
│   │   │   ├── run_all_tests.py
│   │   │   ├── test_channels.py
│   │   │   ├── test_graph_handlers.py
│   │   │   ├── test_registry.py
│   │   │   ├── test_runtime_bridge.py
│   │   │   ├── test_selector.py
│   │   │   └── test_session.py
│   │   ├── agent_runtime/    # Agent运行时层测试
│   │   │   ├── run_all_tests.py
│   │   │   ├── test_agent.py
│   │   │   ├── test_memory.py
│   │   │   ├── test_model.py
│   │   │   ├── test_prompt.py
│   │   │   ├── test_skills.py
│   │   │   └── test_tools.py
│   │   └── gateway/          # 网关层测试
│   │       ├── run_all_tests.py
│   │       ├── test_gateway_server.py
│   │       ├── test_health.py
│   │       └── test_hooks.py
│   └── integration/          # 集成测试
│
├── docs/                     # 文档目录
│   ├── README.md             # 项目说明
│   ├── AGENTS.md             # AI Agent指南
│   └── requirements.txt      # 依赖列表
│
├── test_prompt_assembly.py   # 提示词组装测试
├── test_prompt_summary.md    # 提示词测试总结
└── test_skills_parser.py     # Skills解析器测试
```

## Architecture Layers

### 1. API Layer (`api/`)

HTTP接口入口层，提供FastAPI应用实例。

**Key Components:**
- `server.py` - 主FastAPI服务器
- `startup.py` - 启动脚本

**Usage:**
```python
# 启动服务
python api/server.py

# 或使用uvicorn
uvicorn api.server:app --host 0.0.0.0 --port 8003
```

### 2. Gateway Layer (`gateway/`)

网关层，负责请求路由、认证、限流、去重等。

**Key Components:**
- `GatewayServer` - 网关服务器主入口
- `RequestRouter` - 请求路由系统
- `HooksHandler` - Hooks请求处理
- `RateLimiter` - 速率限制

**Key Endpoints:**
- `POST /agent` - Execute agent
- `POST /agent/identity` - Get agent identity
- `POST /agent/wait` - Wait for agent completion
- `GET /health` - Health check
- `GET /ready` - Readiness probe

### 3. Bridge Layer (`bridge/`)

桥接层，连接Gateway和Agent Dispatcher。

**Key Components:**
- `GatewayAgentBridge` - 网关与Agent调度层的桥接器

### 4. Agent Dispatcher Layer (`agent_dispatcher/`)

基于LangGraph的Agent编排层。

**Key Features:**
- **LangGraph状态机** - 可视化工作流编排
- **自动重试机制** - 失败自动重试
- **Session管理** - 完整的会话生命周期
- **Agent选择** - 基于能力的Agent路由

**Graph Nodes:**
```
validate → idempotency → resolve_session → handle_reset → detect_agent → execute → finalize
                                              ↑______________retry______________|
```

**Usage Pattern:**
```python
from agent_dispatcher import GraphAgentHandlers, AgentRequest

handlers = GraphAgentHandlers()
request = AgentRequest(
    message="张三的手机号是13812345678",
    agent_id="pii-agent"
)

await handlers.handle_agent(request, respond)
```

### 5. Agent Runtime Layer (`agent_runtime/`)

Agent执行层，整合提示词组装、记忆管理、模型交互、工具调用和Skills管理。

**Key Components:**
- `AgentRuntime` - Agent运行时主类
- `SystemPromptBuilder` - 系统提示词构建器
- `MemoryManager` - 记忆管理器
- `ModelClient` - 模型客户端
- `SkillsRegistry` - Skills注册表
- `ToolRegistry` - 工具注册表
- `ToolExecutor` - 工具执行器

**Two-Round Execution Flow:**

```
Round 1 (Skill Loading):
  System: 基础身份 + 只有 load_skill 工具可用
  User: 原始输入
  Assistant: 调用 load_skill(name="pii-detector")
  
Round 2 (Skill Execution):
  System: 身份定义 + 完整 Skill 内容 + 任务指令
  User: 原始输入
  Assistant: 直接生成检测结果（纯 prompt 驱动，无需工具）
```

**Usage Pattern:**
```python
from agent_runtime import AgentRuntime, AgentConfig

config = AgentConfig(
    agent_id="pii-agent",
    identity="你是一个PII处理助手",
    enable_skills=True,
    skills_dirs=["./skills"]
)

runtime = AgentRuntime(config)
response = await runtime.run("张三的手机号是13812345678")
```

### 6. Skills Layer (`skills/`)

基于OpenClaw设计的声明式Skills系统，采用**纯 Prompt 驱动**模式。

**SKILL.md Format:**
```yaml
---
name: pii-detector
description: |
  个人敏感信息（PII）识别器。
  当需要从文本中识别个人敏感信息时调用此Skill。
category: skill
metadata:
  version: "1.0.0"
  tags: ["pii", "privacy", "detection"]
  tools: ["detect_pii"]
---

# PII Detector Skill

## 输入
- text: string - 待检测文本

## 输出
```json
{
  "markers": [
    {
      "type": "phone|id_card|name|email|bank_card|address",
      "value": "原始值",
      "position": [start, end],
      "confidence": 0.95
    }
  ]
}
```

## 执行步骤
1. 接收text参数
2. 识别所有PII类型
3. 返回markers列表

## 完成标准
- [ ] 所有PII类型已识别
- [ ] 每个marker包含type/value/position/confidence
- [ ] confidence >= 0.7
```

**Pure Prompt-Driven Execution:**

Skills 不依赖工具调用，而是通过完整的 prompt 内容指导模型直接生成结果：

```
Round 2 System Prompt:
  # 身份定义
  你是敏感信息检测专家...
  
  # 已加载的 Skill
  ## pii-detector
  （完整的 SKILL.md 内容，包括输入、输出、执行步骤）
  
  # 当前任务
  Skill 已加载完成，请你：
  1. 按照上述 Skill 的要求处理用户输入
  2. 严格遵循 Skill 的输出格式
  3. 直接给出结果，不需要再调用工具
```

**Available Skills:**
- `pii-detector` - PII detection (识别个人敏感信息)
- `pii-masker` - PII masking (脱敏处理)
- `calculator` - Mathematical expression evaluation

**Skills Module Components (`agent_runtime/skills/`):**
- `parser.py` - Parses SKILL.md YAML frontmatter and Markdown
- `loader.py` - Scans and loads skills from directories
- `gating.py` - Filters skills based on environment conditions
- `snapshot.py` - Builds prompt-friendly skill representations
- `registry.py` - Manages loaded skills
- `tool.py` - `LoadSkillTool` for dynamic skill loading

### 7. Tools Layer (`agent_runtime/tools/`)

工具模块，支持工厂模式创建和注册工具。

**Key Components:**
- `BaseTool` - 工具基类
- `ToolFactory` - 工具工厂
- `ToolRegistry` - 工具注册表
- `ToolExecutor` - 工具执行器

**Usage Pattern:**
```python
from agent_runtime.tools import BaseTool, ToolDefinition, ToolParameter

class MyTool(BaseTool):
    @property
    def definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="my_tool",
            description="My tool description",
            parameters=[
                ToolParameter(name="input", type="string", required=True)
            ]
        )
    
    async def execute(self, arguments: dict) -> str:
        return f"Result: {arguments.get('input')}"
```

### 8. Model Layer (`model/`)

模型管理层，支持本地模型和在线API两种模式。

**Supported Backends:**

| Backend | Provider | Use Case |
|---------|----------|----------|
| Local | Qwen3.5-0.8B | 本地CPU运行，无需网络 |
| API | ModelScope / OpenAI-compatible | 在线服务，更高性能 |

**Key Features:**
- **Lazy loading** - 首次请求时加载
- **Thread-safe singleton** - 本地模型使用单例模式
- **Dual backend support** - 本地模型 + 在线API
- **Streaming support** - 支持同步和流式生成
- **Memory usage tracking** - 内存使用监控

**Configuration:**

```yaml
# config/default.yaml
models:
  list:
    - name: "Qwen3.5-0.8B"
      provider: "local"
      path: "F:\\学习资料\\qwen3.5\\Qwen3.5-0.8B"
      device: "cpu"
      max_length: 2048
      
    - name: "Qwen3-API"
      provider: "api"
      api_base_url: "https://api-inference.modelscope.cn/v1"
      api_key: "your-api-key"
      api_model_id: "Qwen/Qwen3-8B"
      enable_thinking: false
```

**Usage Pattern:**

```python
from model.preloader import ModelPreloader

# 通过配置名称加载模型
backend = ModelPreloader.get_or_load_model("Qwen3-API")

# 同步生成
response = backend.generate("你好")

# 流式生成
for chunk in backend.stream_generate("你好"):
    print(chunk, end="")
```

### 9. Config Layer (`config/`)

配置管理中心。

**Key Components:**
- `loader.py` - 配置加载器，支持优先级：环境变量 CONFIG_PATH → ./config/local.yaml → ./config/default.yaml
- `default.yaml` - 默认配置

**Configuration Structure:**
```yaml
server:
  host: "0.0.0.0"
  port: 8003
  workers: 1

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
  do_sample: true

log:
  level: "INFO"
```

### 10. CLI Layer (`cli/`)

命令行交互工具。

**Commands:**
- `chat` - 交互式对话（默认）
- `run` - 单次执行
- `skill` - Skill管理（list/show/test）
- `session` - 会话管理
- `config` - 配置管理

**Usage:**
```bash
# 启动交互式对话
python -m cli

# 单次执行
python -m cli run "你好"

# 列出所有Skills
python -m cli skill list

# 显示配置
python -m cli config show
```

## Build and Test Commands

### Install Dependencies

```bash
# 安装依赖
pip install -r docs/requirements.txt

# 或单独安装LangGraph
pip install langgraph
```

### Start the Server

```bash
# Method 1: Direct start with Python
cd datavague
python api/server.py

# Method 2: Using uvicorn directly
cd datavague
uvicorn api.server:app --host 0.0.0.0 --port 8003
```

**Endpoints:**
- API文档: http://localhost:8003/docs
- 健康检查: http://localhost:8003/health

### Run Tests

```bash
# 运行所有单元测试
cd datavague

# Skills模块测试
python tests/unit/test_skills.py

# Agent调度层测试
python tests/unit/agent_dispatcher/run_all_tests.py

# Agent运行时层测试
python tests/unit/agent_runtime/run_all_tests.py

# 网关层测试
python tests/unit/gateway/run_all_tests.py
```

### CLI Interaction

```bash
# 交互式对话
cd datavague
python -m cli

# 单次执行
python -m cli run "张三的手机号是13812345678"

# 流式输出
python -m cli run "你好" --stream

# Skill管理
python -m cli skill list
python -m cli skill show pii-detector

# 会话管理
python -m cli session list
python -m cli session show <session_id>
```

## Development Guidelines

### Code Style

- **Comments**: Use Chinese (简体中文) for all comments and docstrings
- **Naming**: Use snake_case for functions/variables, PascalCase for classes
- **Type Hints**: Use type annotations (Python 3.8+ style)
- **Architecture**: Follow the layered architecture strictly:
  ```
  API → Gateway → Bridge → Agent Dispatcher → Agent Runtime → Skills → Model
  ```

### Adding a New Skill

1. Create a new directory in `skills/` (e.g., `skills/my_skill/`)
2. Create `SKILL.md` with YAML frontmatter:

```yaml
---
name: my-skill
description: |
  My skill description.
  When to use this skill.
category: skill
metadata:
  {
    "version": "1.0.0",
    "tags": ["tag1", "tag2"],
    "tools": ["my_tool"]
  }
---

# My Skill

## 功能说明
...
```

3. The skill will be automatically loaded by `SkillsLoader`

### Adding a New Tool

1. Create a tool class inheriting from `BaseTool`:

```python
from agent_runtime.tools import BaseTool, ToolDefinition, ToolParameter

class MyTool(BaseTool):
    @property
    def definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="my_tool",
            description="My tool description",
            parameters=[
                ToolParameter(name="input", type="string", required=True)
            ]
        )
    
    async def execute(self, arguments: dict) -> str:
        return f"Result: {arguments.get('input')}"
```

2. Register in tool factory:

```python
from agent_runtime.tools import get_tool_factory_registry

factory_registry = get_tool_factory_registry()
factory_registry.register("my_tool", lambda ctx: MyTool())
```

### Adding a New Agent

1. Register in `AgentRegistry`:

```python
from agent_dispatcher import AgentRegistry, AgentInfo

registry = AgentRegistry()
registry.register(AgentInfo(
    agent_id="my-agent",
    name="My Agent",
    description="My custom agent",
    capabilities=["my_capability"]
))
```

2. Set agent factory:

```python
from agent_dispatcher import GraphAgentHandlers

handlers = GraphAgentHandlers()
handlers.set_agent_factory(lambda agent_id: MyAgent())
```

## Testing Strategy

### Unit Tests Structure

Tests are organized by layer:

```
tests/
├── unit/
│   ├── test_skills.py           # Skills模块单元测试
│   ├── test_api.py              # API测试
│   ├── agent_dispatcher/        # Agent调度层测试
│   │   ├── run_all_tests.py
│   │   ├── test_channels.py
│   │   ├── test_graph_handlers.py
│   │   ├── test_registry.py
│   │   ├── test_runtime_bridge.py
│   │   ├── test_selector.py
│   │   └── test_session.py
│   ├── agent_runtime/           # Agent运行时层测试
│   │   ├── run_all_tests.py
│   │   ├── test_agent.py
│   │   ├── test_memory.py
│   │   ├── test_model.py
│   │   ├── test_prompt.py
│   │   ├── test_skills.py
│   │   └── test_tools.py
│   └── gateway/                 # 网关层测试
│       ├── run_all_tests.py
│       ├── test_gateway_server.py
│       ├── test_health.py
│       └── test_hooks.py
└── integration/                 # 集成测试 (待添加)
```

### Running Tests

```bash
cd datavague

# 运行特定测试
python tests/unit/test_skills.py

# 运行某层的所有测试
python tests/unit/agent_runtime/run_all_tests.py
```

## Domain Knowledge: PII De-identification

### GB/T 37964-2019 Standard

The Chinese national standard for personal information de-identification specifies:

1. **De-identification Levels**: From basic masking to k-anonymity
2. **Techniques**: 
   - Masking (掩码): Replace parts with *
   - Pseudonymization (假名化): Replace with fake names
   - Generalization (泛化): Reduce precision
   - Suppression (抑制): Remove completely

### PII Types Supported

- **Personal Info**: Name, ID number, phone, email, address
- **Financial Info**: Bank card numbers, account numbers
- **Location Info**: GPS coordinates, IP addresses
- **Biometric Info**: Fingerprints, facial recognition data

### Workflow

```
Input Text → PII Detection → PII Masking → Output
                ↓                ↓
           AI-driven        AI-driven
           Identification   Masking
```

## Environment Variables

- `CONFIG_PATH` - Path to custom configuration file (overrides default)

## Troubleshooting

### Import Errors

If you encounter `ModuleNotFoundError`, ensure you're running from the correct directory:

```bash
# Correct
cd datavague
python tests/unit/test_skills.py

# Incorrect (from root)
python datavague/tests/unit/test_skills.py
```

### Model Loading Issues

Ensure the model path in `config/default.yaml` is correct:
```yaml
model:
  path: "F:\\学习资料\\qwen3.5\\Qwen3.5-0.8B"
```

### Skills Not Loading

Check that skills are in the correct location:
```
skills/
├── pii-detector/SKILL.md
├── pii-masker/SKILL.md
└── calculator/SKILL.md
```

## License

MIT License
