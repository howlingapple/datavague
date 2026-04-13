# DataVague - 智能数据处理服务

基于 Qwen3.5-0.8B 模型的智能数据处理服务，专注于个人信息去标识化（PII De-identification），遵循中国国家标准 GB/T 37964-2019。

## 项目特点

- **AI 驱动的 PII 处理**：使用大模型智能识别和脱敏个人敏感信息
- **分层架构设计**：API → Gateway → Bridge → Agent Dispatcher → Agent Runtime → Skills → Model
- **配置驱动工作流**：YAML 定义工作流，LangGraph 执行编排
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

### 全局选项

```bash
python -m cli [全局选项] <命令> [命令选项]

全局选项:
  --mode {runtime,bridge}  运行模式: runtime(直连) 或 bridge(完整链路) [默认: runtime]
  --workflow, -w          工作流名称（指定后走完整业务流程）
  --config PATH           配置文件路径
  --no-color             禁用彩色输出
  --version              显示版本
```

### `chat` 命令 - 交互式对话

启动 REPL 风格的交互式对话界面（默认命令）。

```bash
python -m cli chat [选项]

选项:
  --agent ID      指定 Agent ID（默认从配置获取）
  --session ID    恢复指定会话ID

示例:
  python -m cli                    # 启动交互式对话
  python -m cli chat               # 同上
  python -m cli chat --agent pii   # 使用指定 Agent
  python -m cli chat --session abc123  # 恢复会话
```

**交互命令：**
- `/help` - 显示帮助
- `/exit` - 退出程序
- `/clear` - 清空当前会话
- `/skills` - 显示本次使用的 Skills
- `/sessions` - 列出所有会话
- `/switch <id>` - 切换到指定会话
- `/status` - 显示系统状态

### `run` 命令 - 单次执行

执行单次查询，适用于脚本调用和管道操作。

```bash
python -m cli run [选项] <query>

参数:
  query              查询内容（必需）- 要发送给 Agent 的消息

选项:
  --workflow, -w     工作流名称（指定后走完整业务流程）
  --mode {runtime,bridge}  运行模式 [默认: runtime]
  --agent ID         Agent ID
  --session ID       会话ID
  --stream           启用流式输出

示例:
  python -m cli run "你好"                    # 基础单次执行
  python -m cli run "需要脱敏的文本" --workflow pii   # 使用工作流
  python -m cli run "你好" --stream           # 流式输出
  python -m cli run "你好" --mode bridge      # Bridge 模式
```

**关于 `query` 参数：**
- `query` 是 `run` 命令的**位置参数**，表示要发送给 Agent 的查询内容
- 由于它是位置参数，必须放在命令选项之后
- 如果内容包含空格，需要用引号包裹
- 支持通过管道传入：`echo "查询内容" | python -m cli run -`

### `skill` 命令 - Skill 管理

```bash
python -m cli skill <子命令>

子命令:
  list              列出所有 Skills
  show <name>       显示指定 Skill 详情
  test <name>       测试指定 Skill

示例:
  python -m cli skill list              # 列出所有 Skills
  python -m cli skill show pii-detector # 显示 pii-detector 详情
  python -m cli skill test calculator   # 测试 calculator
```

### `session` 命令 - 会话管理

```bash
python -m cli session <子命令>

子命令:
  list [--limit N]      列出会话（默认最多20个）
  show <id>             显示会话详情
  remove <id>           删除指定会话
  clear [--force]       清空所有会话

示例:
  python -m cli session list            # 列出会话
  python -m cli session show abc123     # 显示会话详情
  python -m cli session remove abc123   # 删除会话
  python -m cli session clear --force   # 清空所有会话
```

### `config` 命令 - 配置管理

```bash
python -m cli config <子命令>

子命令:
  show              显示当前配置
  paths             显示配置搜索路径

示例:
  python -m cli config show             # 显示配置
  python -m cli config paths            # 显示搜索路径
```

### CLI 工作流模式

CLI 支持通过 `--workflow` 参数指定工作流，走完整的业务流程：

```bash
# 1. Runtime 直连模式（默认，快速测试）
python -m cli run "你好"

# 2. Runtime + 工作流（走完整业务流程）
python -m cli run --workflow default "你好"
python -m cli run -w pii "需要脱敏的文本：张三，手机号13812345678"

# 3. Bridge + 工作流（像外部 HTTP 请求一样）
python -m cli run --mode bridge --workflow default "你好"

# 4. 全局参数方式
python -m cli --workflow default run "你好"
```

**参数顺序说明：**
- 全局选项（如 `--workflow`）可以放在命令之前或之后
- 命令选项（如 `--stream`）必须紧跟在命令之后
- `query` 作为位置参数，必须放在所有选项之后

**模式对比：**

| 模式 | 路径 | 工作流支持 | 适用场景 |
|------|------|-----------|---------|
| `runtime` (默认) | CLI → RuntimeClient → AgentRuntime | ❌ 无 | 本地快速测试 |
| `runtime --workflow` | CLI → RuntimeClient → GraphAgentHandlers → Orchestrator | ✅ 有 | 测试工作流 |
| `bridge --workflow` | CLI → RuntimeClient → GraphAgentHandlers → Orchestrator | ✅ 有 | 模拟外部请求 |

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

## 配置规范

项目采用 **YAML 配置驱动** 设计，服务参数、模型路由、Agent 定义、工作流结构、Skill 声明等均可通过修改配置文件调整。但需要注意：**工作流节点的实际运行逻辑（`handler` 和 `condition`）仍需在 Python 代码中实现**，工作流配置仅负责编排节点与边，而非完全替代编码。因此，新增业务逻辑时需要“先编码实现函数，再在配置中引用注册”。

### 配置加载优先级

1. 环境变量 `CONFIG_PATH` 指定的自定义配置文件
2. `config/default.yaml`（默认主配置）
3. `config/dispatcher.yaml`（调度层配置）
4. `config/agents/*.yaml`（Agent 定义，自动加载）
5. `config/workflows/*.yaml`（工作流定义，自动加载）
6. `skills/*/SKILL.md`（Skill 声明，自动加载）

---

### 1. 主配置：`config/default.yaml`

负责服务端口、模型仓库、会话管理、生成参数、日志级别、业务流程和状态持久化。

```yaml
# ── Agent 全局配置 ──
agents:
  default_agent_id: "detector"          # 默认使用的 
  list: []                               # 内联 
server:
  host: "0.0.0.0"
  port: 8003
  workers: 1

# ── 模型仓库配置 ──
models:
  list:
    - name: "Qwen3.5-0.8B"
      provider: "local"                  # local | api
      path: "F:\\学习资料\\qwen3.5\\Qwen3.5-0.8B"
      device: "cpu"
      max_length: 2048
      description: "轻量级模型，适合快速响应"

    - name: "Kimi-API"
      provider: "api"
      api_base_url: "https://api-inference.modelscope.cn/v1"
      api_key: "your-api-key"
      api_model_id: "moonshotai/Kimi-K2.5"
      enable_thinking: false
      description: "Kimi模型"

  preload:
    enabled: true
    models:
      - "Kimi-API"

  default: "Kimi-API"                    # 默认使用的模型名称

# ── 会话配置 ──
session:
  max_sessions: 100
  timeout: 3600                          # 秒
  context_window: 10                     # 保留最近 N 轮对话

# ── 生成参数配置 ──
generation:
  max_new_tokens: 1024
  temperature: 0.7
  top_p: 0.9
  do_sample: true

# ── 日志配置 ──
log:
  level: "INFO"                          # DEBUG | INFO | WARNING | ERROR

# ── 业务流程配置（快捷流程定义） ──
workflow:
  default_flow:
    - node: "input"
    - node: "detect"
      agent: "detector"
    - node: "policy"
    - node: "transform"
      agent: "transformer"
      condition: "entities_found"
    - node: "audit"
    - node: "output"

# ── 状态持久化配置（Checkpoint） ──
checkpoint:
  enabled: true
  storage_type: "json"                   # json | sqlite | redis

  json:
    base_dir: "./checkpoints"
    max_history_per_session: 10
    auto_cleanup: true
    cleanup_after_days: 7

  sqlite:
    db_path: "./checkpoints.db"

  performance:
    async_write: true
    write_interval: 5                    # 批量写入间隔（秒）
```

**修改指导：**
- 切换模型：修改 `models.default` 为 `models.list` 中某个 `name`。
- 新增本地模型：在 `models.list` 中追加一个 `provider: local` 的条目。
- 调整生成效果：修改 `generation` 下的 `temperature`、`max_new_tokens` 等参数。
- 启用 sqlite 持久化：将 `checkpoint.storage_type` 改为 `sqlite`，并配置 `sqlite.db_path`。

---

### 2. 调度器配置：`config/dispatcher.yaml`

负责 LangGraph 工作流的 Handler/Condition 映射、工作流注册和运行时参数。

```yaml
dispatcher:
  default_workflow: "pii"                # 默认工作流名称

  # Handler 映射：配置名称 → Python 函数路径（模块:函数名）
  handlers:
    input_node: "agent_dispatcher.nodes.pii_nodes:input_node"
    detect_node: "agent_dispatcher.nodes.pii_nodes:detect_node"
    validate_detect_node: "agent_dispatcher.nodes.pii_nodes:validate_detect_node"
    transform_node: "agent_dispatcher.nodes.pii_nodes:transform_node"
    validate_transform_node: "agent_dispatcher.nodes.pii_nodes:validate_transform_node"
    audit_node: "agent_dispatcher.nodes.pii_nodes:audit_node"
    output_node: "agent_dispatcher.nodes.pii_nodes:output_node"

  # 条件函数映射：用于工作流中的分支判断
  conditions:
    route_after_validate_detect: "agent_dispatcher.nodes.pii_nodes:route_after_validate_detect"
    route_after_validate_transform: "agent_dispatcher.nodes.pii_nodes:route_after_validate_transform"

  # 工作流列表（对应 config/workflows/ 下的文件）
  workflows:
    - name: "pii"
      file: "pii.yaml"
      enabled: true

  # 编译配置
  compilation:
    debug: False

  # 运行时设置
  settings:
    max_concurrent: 100
    checkpoint_interval: 10
    status_query_enabled: true
    stream_mode: "updates"               # updates | values | debug
```

**修改指导：**
- 新增工作流：在 `workflows` 列表中注册，并在 `config/workflows/` 下创建同名 `.yaml` 文件。
- 新增节点 Handler：在 `handlers` 中增加映射，指向已实现的 Python 函数；然后在工作流配置中引用该 handler 名称。
- 新增分支条件：在 `conditions` 中注册条件函数，然后在工作流 `edges` 中通过 `condition` 引用。

---

### 3. Agent 配置：`config/agents/<agent_id>.yaml`

每个 Agent 独立一个配置文件，系统自动加载 `config/agents/` 目录下所有 `.yaml`。

```yaml
agent:
  id: "detector"                         # Agent 唯一标识（必须）
  name: "敏感信息检测器"
  role: "detection"                      # detection | transformation | general
  description: "识别多模态数据中的敏感信息，只检测不修改"
  identity: |                            # 系统提示词/角色设定
    你是敏感信息检测专家。
    任务：识别输入中的所有个人敏感信息（PII）。
    约束：只输出识别结果，严禁修改任何数据。

  capabilities: ["pii_detection", "multimodal_analysis"]

  # 功能开关
  enable_tools: true
  enable_memory: false
  enable_skills: true

  # 路径配置
  workspace: "./workspaces/detector"
  agent_dir: "./agents/detector"
  skills_dirs: ["./skills"]
  skills_allow: ["pii-detector"]         # 白名单，空列表表示允许全部

  # 模型配置（覆盖全局 default）
  model: "Kimi-API"
  temperature: 0.3
  max_tokens: 1024

  # 工具黑白名单
  tools:
    allow: ["detect_pii", "analyze_image", "extract_entities"]
    deny: ["mask_pii", "write_file"]

  # 输出格式约束
  output_schema:
    type: "entity_list"
    required: ["entities"]

  # 输入依赖（用于工作流节点间数据校验）
  input_requires: ["entity_list"]
```

**修改指导：**
- 新增 Agent：在 `config/agents/` 下新建 `<agent_id>.yaml`，填写上述结构。
- 限定 Skill：通过 `skills_allow` 白名单控制该 Agent 只能使用指定 Skill。
- 限定 Tool：通过 `tools.allow` / `tools.deny` 控制可用工具。
- 更换模型：修改 `model` 为 `config/default.yaml` 中 `models.list` 的某个 `name`。

---

### 4. 工作流配置：`config/workflows/<workflow_name>.yaml`

纯配置驱动的工作流定义，被 LangGraph 编译执行。

```yaml
workflow:
  name: "pii"
  description: "敏感信息检测与脱敏完整流程"
  state_type: "DeIdentificationState"    # 状态类名称
  context_type: "AgentContext"           # 上下文类名称
  entry_node: "input"
  exit_node: "output"

  compilation:
    debug: False

  nodes:
    - id: "input"
      type: "entry"                      # entry | process | agent | exit
      handler: "agent_dispatcher.nodes.pii_nodes:input_node"
      description: "初始化状态"

    - id: "detect"
      type: "agent"
      handler: "agent_dispatcher.nodes.pii_nodes:detect_node"
      description: "检测敏感信息"
      on_error: "audit"                   # 出错时跳转节点

    - id: "validate_detect"
      type: "process"
      handler: "agent_dispatcher.nodes.pii_nodes:validate_detect_node"
      description: "校验检测结果"

    - id: "transform"
      type: "agent"
      handler: "agent_dispatcher.nodes.pii_nodes:transform_node"
      description: "执行脱敏"
      on_error: "audit"

    - id: "output"
      type: "exit"
      handler: "agent_dispatcher.nodes.pii_nodes:output_node"
      description: "输出结果"

  edges:
    - from: "START"
      to: "input"

    - from: "input"
      to: "detect"

    - from: "detect"
      to: "validate_detect"

    # 分支边：targets + condition
    - from: "validate_detect"
      targets: ["transform", "audit"]
      condition: "agent_dispatcher.nodes.pii_nodes:route_after_validate_detect"

    - from: "transform"
      to: "validate_transform"

    - from: "validate_transform"
      targets: ["audit", "transform"]
      condition: "agent_dispatcher.nodes.pii_nodes:route_after_validate_transform"

    - from: "audit"
      to: "output"

    - from: "output"
      to: "END"
```

**节点类型说明：**

| 类型 | 说明 |
|------|------|
| `entry` | 工作流入口，初始化状态 |
| `process` | 普通处理节点，执行同步/异步逻辑 |
| `agent` | 调用 AgentRuntime 执行 Agent |
| `exit` | 工作流出口，整理输出结果 |

**边类型说明：**

- **普通边**：`from` → `to`，单一路径
- **分支边**：`from` → `targets`（数组）+ `condition`，由条件函数决定下一步跳到哪个节点

**修改指导：**
- 新增工作流：复制现有模板，修改 `name`、`nodes`、`edges`；在 `config/dispatcher.yaml` 中注册。
- 新增节点：在 `nodes` 数组追加条目，确保 `id` 唯一；在 `edges` 中连接该节点。
- 添加分支：将 `to` 改为 `targets`（数组），并指定 `condition`（需在 `dispatcher.yaml` 中注册）。
- 错误兜底：为关键节点设置 `on_error`，指向审计或降级处理节点。

---

### 5. Skill 配置：`skills/<skill_name>/SKILL.md`

基于 OpenClaw 的声明式 Skill 定义，采用 **YAML Frontmatter + Markdown** 格式。

```yaml
---
name: pii-detector
description: |
  PII检测技能。识别文本中的个人敏感信息。
  
  触发条件：用户需要识别文本中的个人信息时。
  
  执行：调用detect_pii工具，返回PII标记列表。
category: skill
metadata:
  version: "2.0.0"
  author: "system"
  tags: ["pii", "privacy", "detection"]
  tools: ["detect_pii"]
---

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
1. 重新读取用户输入的文本，将敏感数据按要求做成 markers
2. 输出 markers 列表

## 完成标准
- [ ] 所有PII类型已识别
- [ ] 每个 marker 包含 type/value/position/confidence
```

**Frontmatter 字段规范：**

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `name` | string | 是 | Skill 唯一标识，建议小写+连字符 |
| `description` | string | 是 | Skill 功能描述与触发条件（支持多行 `\|`) |
| `category` | string | 是 | 固定为 `skill` |
| `metadata.version` | string | 是 | 语义化版本号 |
| `metadata.author` | string | 否 | 作者标识 |
| `metadata.tags` | array | 否 | 搜索与分类标签 |
| `metadata.tools` | array | 否 | 该 Skill 依赖的工具列表 |

**修改指导：**
- 新增 Skill：在 `skills/` 下新建 `<skill_name>/SKILL.md`，按上述格式编写 Frontmatter 和 Markdown 说明。
- 关联工具：在 `metadata.tools` 中列出所需工具名称，确保工具已在 `agent_runtime/tools/` 中注册。
- 限定 Agent 使用：到对应 `config/agents/<agent>.yaml` 中，将 Skill 名加入 `skills_allow` 白名单。
- 无需重启：Skill 由 `SkillsLoader` 自动扫描加载（具体取决于运行时的加载策略）。

---

### 配置修改快速参考

| 需求 | 操作位置 | 关键字段 |
|------|---------|---------|
| 修改服务端口 | `config/default.yaml` | `server.port` |
| 切换默认模型 | `config/default.yaml` | `models.default` |
| 新增本地模型 | `config/default.yaml` | `models.list` |
| 调整生成温度 | `config/default.yaml` | `generation.temperature` |
| 新增 Agent | `config/agents/<id>.yaml` | 新建文件，填写 `agent.id` |
| Agent 换模型 | `config/agents/<id>.yaml` | `agent.model` |
| 新增工作流 | `config/workflows/<name>.yaml` + `config/dispatcher.yaml` | 新建工作流文件并在 `dispatcher.workflows` 注册 |
| 新增工作流节点 | `config/workflows/<name>.yaml` | `nodes` / `edges` |
| 新增 Skill | `skills/<name>/SKILL.md` | 按 Frontmatter 规范创建 |
| 调整持久化策略 | `config/default.yaml` | `checkpoint.storage_type` |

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
│   ├── workflow_engine.py    # 工作流执行引擎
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
│   ├── parser.py             # 配置解析器
│   ├── workflow_loader.py    # 工作流配置加载器
│   ├── default.yaml          # 默认配置
│   └── workflows/            # 工作流配置目录
│       ├── default.yaml      # 默认工作流
│       └── pii.yaml          # PII 工作流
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
