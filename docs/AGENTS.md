# DataVague - AI Agent Guide

## Project Overview

**DataVague** 是一个基于 Qwen3.5-0.8B 的智能数据处理服务，采用分层架构设计。项目专注于个人信息去标识化（PII De-identification），遵循中国国家标准 GB/T 37964-2019。

### Key Characteristics

- **Model**: Qwen3.5-0.8B (Alibaba's lightweight multimodal LLM)
- **Runtime**: Pure CPU environment (no GPU required)
- **Architecture**: Layered design with Gateway, Agent Dispatcher (LangGraph), Agent Runtime, and Skills
- **Language**: Chinese (项目使用中文注释和文档)
- **Domain Focus**: Personal Information De-identification (PII masking following Chinese national standards GB/T 37964-2019)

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

Key packages (installed in `venv/`):
- `fastapi` - Web framework
- `uvicorn` - ASGI server
- `transformers` - Model loading and inference
- `torch` - Deep learning framework
- `pydantic` - Data validation
- `pyyaml` - YAML parsing
- `langgraph` - Agent workflow orchestration
- `modelscope` - Model download (optional, for `download_model.py`)

## Project Structure (v2.0 - Restructured)

```
qwen3.5/
├── datavague/                    # 核心代码目录 (新)
│   ├── docs/                     # 文档目录
│   │   ├── AGENTS.md             # AI agent guide (this file)
│   │   └── architecture.md       # 架构说明
│   │
│   ├── api/                      # API入口层
│   │   ├── __init__.py
│   │   ├── server.py             # FastAPI server
│   │   └── startup.py            # Startup script
│   │
│   ├── cli/                      # 命令行工具
│   │   ├── __init__.py
│   │   └── main.py               # CLI入口
│   │
│   ├── bridge/                   # 桥接层
│   │   ├── __init__.py
│   │   └── gateway_agent.py      # Gateway ↔ Dispatcher bridge
│   │
│   ├── gateway/                  # 网关层
│   │   ├── __init__.py           # Gateway exports
│   │   ├── server.py             # Gateway server main entry
│   │   ├── router.py             # Request routing system
│   │   ├── hooks/                # Hooks handlers
│   │   │   ├── handler.py        # Hooks request handler
│   │   │   └── dedupe.py         # Deduplication cache
│   │   ├── auth/                 # Authentication
│   │   │   └── rate_limit.py     # Rate limiting
│   │   └── probes/               # Health checks
│   │       └── health.py         # Health check endpoints
│   │
│   ├── agent_dispatcher/         # Agent调度层 (LangGraph)
│   │   ├── __init__.py           # Package exports
│   │   ├── graph_handlers.py     # LangGraph Agent Handlers
│   │   ├── registry.py           # Agent registry
│   │   ├── session.py            # Session management
│   │   ├── channels.py           # Message channel routing
│   │   ├── selector.py           # Agent selector
│   │   ├── health.py             # Agent health checks
│   │   ├── handlers.py           # Legacy handlers (deprecated)
│   │   └── runtime_bridge.py     # Bridge to Agent Runtime
│   │
│   ├── agent_runtime/            # Agent运行时层
│   │   ├── __init__.py           # Package exports
│   │   ├── agent.py              # AgentRuntime main class
│   │   ├── dispatcher.py         # Runtime dispatcher
│   │   ├── prompt/               # Prompt building
│   │   │   ├── builder.py        # System prompt builder
│   │   │   └── sections.py       # Prompt sections
│   │   ├── memory/               # Memory management
│   │   │   ├── manager.py        # Memory manager
│   │   │   └── store.py          # Memory store
│   │   ├── model/                # Model client
│   │   │   └── client.py         # Model client
│   │   ├── skills/               # Skills module (OpenClaw-style)
│   │   │   ├── parser.py         # SKILL.md parser
│   │   │   ├── loader.py         # Skills loader
│   │   │   ├── gating.py         # Gating engine
│   │   │   ├── snapshot.py       # Skills snapshot
│   │   │   └── registry.py       # Skills registry
│   │   └── tools/                # Tools module
│   │       ├── base.py           # Tool base classes
│   │       ├── factory.py        # Tool factory
│   │       ├── registry.py       # Tool registry
│   │       └── executor.py       # Tool executor
│   │
│   ├── skills/                   # Skills层 (OpenClaw-style)
│   │   ├── pii-detector/
│   │   │   └── SKILL.md          # PII detection skill definition
│   │   ├── pii-masker/
│   │   │   └── SKILL.md          # PII masking skill definition
│   │   ├── calculator/
│   │   │   └── SKILL.md          # Calculator skill definition
│   │   └── README.md             # Skills documentation
│   │
│   ├── model/                    # 模型层
│   │   ├── __init__.py
│   │   └── manager.py            # Model manager (from model_manager.py)
│   │
│   ├── config/                   # 配置中心
│   │   ├── __init__.py
│   │   ├── loader.py             # Config loader
│   │   └── default.yaml          # Default config (from config.yaml)
│   │
│   └── tests/                    # 统一测试目录
│       ├── unit/                 # 单元测试
│       │   └── test_skills.py    # Skills模块测试
│       ├── integration/          # 集成测试
│       └── conftest.py           # Pytest配置
│
├── venv/                         # Python virtual environment
├── Qwen3.5-0.8B/                 # Model directory
├── config.yaml                   # 根目录配置 (兼容旧版)
├── README.md                     # 项目说明
└── migrate_to_datavague.py       # 迁移脚本 (一次性使用)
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
python -m datavague.api.server

# 或使用 uvicorn
uvicorn datavague.api.server:app --host 0.0.0.0 --port 8003
```

### 2. Gateway Layer (`gateway/`)

网关层，负责请求路由、认证、限流、去重等。

**Key Components:**
- `GatewayServer` - 网关服务器主入口
- `RequestRouter` - 请求路由系统
- `HooksHandler` - Hooks请求处理
- `RateLimiter` - 速率限制
- `DedupeCache` - 去重缓存

**Key Endpoints:**
- `POST /agent` - Execute agent
- `POST /agent.identity.get` - Get agent identity
- `POST /agent.wait` - Wait for agent completion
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
from datavague.agent_dispatcher import GraphAgentHandlers, AgentRequest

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

**Usage Pattern:**
```python
from datavague.agent_runtime import AgentRuntime, AgentConfig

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

基于OpenClaw设计的声明式Skills系统。

**SKILL.md Format:**
```yaml
---
name: pii-detector
description: |
  个人敏感信息（PII）识别器。
  当需要从文本中识别个人敏感信息时调用此Skill。
category: skill
metadata:
  {
    "version": "1.0.0",
    "tags": ["pii", "privacy", "detection"],
    "tools": ["detect_pii"]
  }
---

# PII Detector Skill

## 功能说明
...
```

**Available Skills:**
- `pii-detector` - PII detection (AI-driven)
- `pii-masker` - PII masking (AI-driven)
- `calculator` - Mathematical expression evaluation

**Skills Module Components (`agent_runtime/skills/`):**
- `parser.py` - Parses SKILL.md YAML frontmatter and Markdown
- `loader.py` - Scans and loads skills from directories
- `gating.py` - Filters skills based on environment conditions
- `snapshot.py` - Builds prompt-friendly skill representations
- `registry.py` - Manages loaded skills

### 7. Tools Layer (`agent_runtime/tools/`)

工具模块，支持工厂模式创建和注册工具。

**Key Components:**
- `BaseTool` - 工具基类
- `ToolFactory` - 工具工厂
- `ToolRegistry` - 工具注册表
- `ToolExecutor` - 工具执行器

**Usage Pattern:**
```python
from datavague.agent_runtime.tools import BaseTool, ToolDefinition, ToolParameter

class MyTool(BaseTool):
    @property
    def definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="my_tool",
            description="My tool description",
            parameters=[
                ToolParameter(name="input", type=ToolParameterType.STRING, required=True)
            ]
        )
    
    async def execute(self, arguments: Dict[str, Any]) -> str:
        return f"Result: {arguments.get('input')}"
```

### 8. Model Layer (`model/`)

模型管理层，使用单例模式管理Qwen3.5-0.8B。

**Key Features:**
- Lazy loading (loaded on first request)
- Thread-safe singleton
- Supports both sync and streaming generation
- Memory usage tracking

### 9. Config Layer (`config/`)

配置管理中心。

**Key Components:**
- `loader.py` - 配置加载器
- `default.yaml` - 默认配置

## LangGraph Integration

### State Definition (配置驱动)

```python
@dataclass
class WorkflowState:
    """工作流状态 - 配置驱动"""
    input: str = ""                    # 输入消息
    output: str = ""                   # 输出结果
    steps: Dict[str, Dict] = field(default_factory=dict)  # 步骤状态
    current_step: str = ""             # 当前步骤
    error: Optional[str] = None        # 错误信息
    completed: bool = False            # 是否完成
    session_id: Optional[str] = None   # Session ID
    agent_id: Optional[str] = None     # Agent ID
    should_retry: bool = False         # 是否重试
    request: Dict[str, Any] = field(default_factory=dict)  # 原始请求
```

### Graph Workflow (配置驱动)

工作流通过 YAML 配置定义，而非硬编码：

```yaml
# config/workflows/default.yaml
workflow:
  name: "default"
  state_type: "WorkflowState"
  entry_node: "validate"
  exit_node: "finalize"
  
  nodes:
    - id: "validate"
      type: "process"
      handler: "validate_request"
    
    - id: "execute"
      type: "process"
      handler: "execute_agent"
    
    - id: "finalize"
      type: "exit"
      handler: "finalize"
  
  edges:
    - from: "validate"
      to: "execute"
    - from: "execute"
      to: "finalize"
      condition: "completed"
```

```python
# 从配置构建图
from config.workflow_loader import load_workflow
from agent_dispatcher.workflow_engine import ConfigurableWorkflowBuilder

config = load_workflow("default")
builder = ConfigurableWorkflowBuilder()
graph = builder.build(config)
```

## Layer Integration

### Gateway ↔ Dispatcher Bridge

```python
# bridge/gateway_agent.py
class GatewayAgentBridge:
    """网关-Agent桥接器"""
    
    def __init__(self, gateway_config: Optional[GatewayConfig] = None):
        # Gateway层
        self.gateway = GatewayServer(gateway_config)
        
        # Agent调度层
        self.registry = AgentRegistry()
        self.session_manager = SessionManager()
        self.handlers = AgentHandlers(self.registry, self.session_manager)
```

### Dispatcher ↔ Runtime Bridge

```python
# agent_dispatcher/runtime_bridge.py
class RuntimeBridge:
    """Dispatcher与Runtime的桥接层"""
    
    async def execute(self, request: ExecutionRequest) -> ExecutionResult:
        """执行Agent请求"""
        runtime = self.instance_manager.get_or_create(
            request.agent_id,
            self._create_config(request)
        )
        
        response = await runtime.run(request.message)
        
        return ExecutionResult(
            content=response.content,
            success=True,
            tool_calls=response.tool_calls,
            tool_results=response.tool_results
        )
```

## Configuration

### `config/default.yaml` Structure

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

### Environment Variables

- `CONFIG_PATH` - Path to custom configuration file (default: `config.yaml`)

## Build and Run Commands

### Install Dependencies

```bash
# Install LangGraph
.\venv\Scripts\pip install langgraph
```

### Start the Server

```bash
# Method 1: Using startup script (推荐)
cd datavague
.\..\venv\Scripts\python api\startup.py

# Method 2: Direct start with venv Python
cd datavague
.\..\venv\Scripts\python api\server.py

# Method 3: Using uvicorn directly
cd datavague
.\..\venv\Scripts\uvicorn api.server:app --host 0.0.0.0 --port 8003
```

### Run Tests

```bash
# Run Skills module tests
cd datavague
.\..\venv\Scripts\python tests\unit\test_skills.py
```

### CLI Interaction

```bash
# Basic CLI (direct model)
cd datavague
.\..\venv\Scripts\python cli\basic.py

# Advanced CLI (with Agent and Skills)
cd datavague
.\..\venv\Scripts\python cli\advanced.py
```

### Download Model

```bash
# Download from ModelScope (if not present locally)
cd datavague
.\..\venv\Scripts\python download_model.py
```

## Development Guidelines

### Code Style

- **Comments**: Use Chinese (简体中文) for all comments and docstrings
- **Naming**: Use snake_case for functions/variables, PascalCase for classes
- **Type Hints**: Use type annotations (Python 3.8+ style)
- **Architecture**: Follow the layered architecture (API → Gateway → Bridge → Agent Dispatcher → Agent Runtime → Skills → Model)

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
from datavague.agent_runtime.tools import BaseTool, ToolDefinition, ToolParameter, ToolParameterType

class MyTool(BaseTool):
    @property
    def definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="my_tool",
            description="My tool",
            parameters=[
                ToolParameter(name="input", type=ToolParameterType.STRING, required=True)
            ]
        )
    
    async def execute(self, arguments: Dict[str, Any]) -> str:
        return f"Result: {arguments.get('input')}"
```

2. Register in tool factory:

```python
from datavague.agent_runtime.tools import get_tool_factory_registry

factory_registry = get_tool_factory_registry()
factory_registry.register("my_tool", lambda ctx: MyTool())
```

### Adding a New Agent

1. Register in `AgentRegistry`:

```python
from datavague.agent_dispatcher import AgentRegistry, AgentInfo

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
from datavague.agent_dispatcher import GraphAgentHandlers

handlers = GraphAgentHandlers()
handlers.set_agent_factory(lambda agent_id: MyAgent())
```

## Testing Strategy

### Unit Tests

- `tests/unit/test_skills.py` - Skills模块单元测试

### Integration Tests

- Integration tests to be added in `tests/integration/`

### Running Tests

```bash
cd datavague

# Run Skills module tests
.\..\venv\Scripts\python tests\unit\test_skills.py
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

## Migration Notes

### From v1.0 to v2.0

The project has been restructured to use a modular `datavague/` directory:

1. **Old structure**: All files in root directory
2. **New structure**: Core code in `datavague/` directory

**Migration Script:**
```bash
# Run migration script (one-time use)
python migrate_to_datavague.py
```

**Import Path Changes:**
- Old: `from gateway import ...`
- New: `from datavague.gateway import ...`

**Running Commands:**
- Old: `.\venv\Scripts\python api_server.py`
- New: `cd datavague && .\..\venv\Scripts\python api\server.py`

## Troubleshooting

### Import Errors

If you encounter `ModuleNotFoundError`, ensure you're running from the correct directory:

```bash
# Correct
cd datavague
.\..\venv\Scripts\python tests\unit\test_skills.py

# Incorrect (from root)
.\venv\Scripts\python datavague\tests\unit\test_skills.py
```

### Skills Not Loading

Check that skills are in the correct location:
```
datavague/skills/
├── pii-detector/SKILL.md
├── pii-masker/SKILL.md
└── calculator/SKILL.md
```

## License

MIT License - See LICENSE file for details.
