#!/usr/bin/env python3
"""
配置数据结构定义

参考 OpenClaw 的 agent-scope.ts 设计
"""

from dataclasses import dataclass, field
from typing import List, Dict, Optional, Any, Union


@dataclass
class DetectionRule:
    """检测规则"""
    type: str
    pattern: str = ""  # 正则或其他模式
    model: str = ""    # 模型名称（用于AI检测）
    confidence_threshold: float = 0.8
    description: str = ""
    context_window: int = 0  # 上下文窗口大小


@dataclass
class MaskingPolicy:
    """脱敏策略"""
    entity_type: str
    default_strategy: str = "replacement"  # partial_mask, generalize, blur, replacement
    config: Dict[str, Any] = field(default_factory=dict)
    alternatives: List[str] = field(default_factory=list)
    template: str = ""  # 替换模板，如 "[{{type}}]"


@dataclass
class ToolConfig:
    """工具配置"""
    allow: List[str] = field(default_factory=list)
    deny: List[str] = field(default_factory=list)


@dataclass
class OutputSchema:
    """输出格式约束"""
    type: str = "text"
    required: List[str] = field(default_factory=list)


@dataclass
class AgentEntry:
    """
    Agent 配置条目
    """
    id: str
    name: str = ""
    description: str = ""
    identity: str = ""
    role: str = "general"  # detection, transformation, general
    default: bool = False
    capabilities: List[str] = field(default_factory=list)
    
    # 功能开关
    enable_tools: bool = True
    enable_memory: bool = True
    enable_skills: bool = True
    
    # 路径配置
    workspace: str = ""
    agent_dir: str = ""
    skills_dirs: List[str] = field(default_factory=lambda: ["./skills"])
    skills_allow: List[str] = field(default_factory=list)

    # 模型配置
    model: str = "Qwen3.5-0.8B"
    temperature: float = 0.7
    max_tokens: int = 1024
    
    # 工具配置
    tools: ToolConfig = field(default_factory=ToolConfig)
    
    # 输入/输出约束
    input_requires: List[str] = field(default_factory=list)
    output_schema: OutputSchema = field(default_factory=OutputSchema)
    
    # 业务规则配置
    detection_rules: List[DetectionRule] = field(default_factory=list)
    masking_policies: List[MaskingPolicy] = field(default_factory=list)
    
    # 高级配置
    sandbox: Optional[Dict[str, Any]] = None
    
    def __post_init__(self):
        """初始化后处理"""
        if not self.name:
            self.name = self.id
        
        # 确保 tools 是 ToolConfig 对象
        if isinstance(self.tools, dict):
            self.tools = ToolConfig(**self.tools)
        
        # 确保 output_schema 是 OutputSchema 对象
        if isinstance(self.output_schema, dict):
            self.output_schema = OutputSchema(**self.output_schema)
        
        # 转换 detection_rules
        if self.detection_rules and isinstance(self.detection_rules[0], dict):
            self.detection_rules = [DetectionRule(**r) for r in self.detection_rules]
        
        # 转换 masking_policies
        if self.masking_policies and isinstance(self.masking_policies[0], dict):
            self.masking_policies = [MaskingPolicy(**p) for p in self.masking_policies]


@dataclass
class AgentsConfig:
    """Agents 配置根节点"""
    default_agent_id: str = "main"
    list: List[AgentEntry] = field(default_factory=list)

    def __post_init__(self):
        """初始化后处理：去重，后加载的优先"""
        if self.list:
            # 使用 dict 去重，保留最后出现的（后加载的优先）
            seen = {}
            for agent in self.list:
                seen[agent.id.lower()] = agent
            self.list = list(seen.values())

    def get_agent(self, agent_id: str) -> Optional[AgentEntry]:
        """根据 ID 获取 Agent 配置"""
        agent_id = agent_id.lower().strip()
        for agent in self.list:
            if agent.id.lower() == agent_id:
                return agent
        return None
    
    def get_default_agent(self) -> Optional[AgentEntry]:
        """获取默认 Agent"""
        defaults = [a for a in self.list if a.default]
        if defaults:
            return defaults[0]
        
        agent = self.get_agent(self.default_agent_id)
        if agent:
            return agent
        
        if self.list:
            return self.list[0]
        
        return None
    
    def get_agents_by_role(self, role: str) -> List[AgentEntry]:
        """根据角色获取 Agent 列表"""
        return [a for a in self.list if a.role == role]
    
    def list_agent_ids(self) -> List[str]:
        """获取所有 agent ID 列表"""
        return [a.id for a in self.list]


@dataclass
class WorkflowNode:
    """工作流节点配置"""
    node: str
    agent: str = ""
    condition: str = ""


@dataclass
class WorkflowConfig:
    """工作流配置"""
    default_flow: List[WorkflowNode] = field(default_factory=list)


@dataclass
class CheckpointJsonConfig:
    """JSON 存储配置"""
    base_dir: str = "./checkpoints"
    max_history_per_session: int = 10
    auto_cleanup: bool = True
    cleanup_after_days: int = 7


@dataclass
class CheckpointSqliteConfig:
    """SQLite 存储配置"""
    db_path: str = "./checkpoints.db"


@dataclass
class CheckpointPerformanceConfig:
    """性能配置"""
    async_write: bool = True
    write_interval: int = 5


@dataclass
class CheckpointConfig:
    """状态持久化配置"""
    enabled: bool = True
    storage_type: str = "json"  # json | sqlite | redis
    json: CheckpointJsonConfig = field(default_factory=CheckpointJsonConfig)
    sqlite: CheckpointSqliteConfig = field(default_factory=CheckpointSqliteConfig)
    performance: CheckpointPerformanceConfig = field(default_factory=CheckpointPerformanceConfig)


@dataclass
class ServerConfig:
    """服务器配置"""
    host: str = "0.0.0.0"
    port: int = 8003
    workers: int = 1


@dataclass
class ModelEntry:
    """模型条目"""
    name: str
    provider: str = "local"          # local | api
    path: str = ""                   # local 时必填
    device: str = "cpu"              # local 时有效
    api_base_url: str = ""           # api 时必填
    api_key: str = ""                # api 时必填
    api_model_id: str = ""           # api 时必填
    max_length: int = 2048
    description: str = ""


@dataclass
class ModelsConfig:
    """模型配置"""
    list: List[ModelEntry] = field(default_factory=list)
    preload: Dict[str, Any] = field(default_factory=dict)
    default: str = ""


@dataclass
class SessionConfig:
    """会话配置"""
    max_sessions: int = 100
    timeout: int = 3600
    context_window: int = 10


@dataclass
class GenerationConfig:
    """生成配置"""
    max_new_tokens: int = 512
    temperature: float = 0.7
    top_p: float = 0.9
    do_sample: bool = True


@dataclass
class LogConfig:
    """日志配置"""
    level: str = "INFO"


@dataclass
class AppConfig:
    """应用配置根节点"""
    agents: AgentsConfig = field(default_factory=AgentsConfig)
    models: ModelsConfig = field(default_factory=ModelsConfig)
    workflow: WorkflowConfig = field(default_factory=WorkflowConfig)
    checkpoint: CheckpointConfig = field(default_factory=CheckpointConfig)
    server: ServerConfig = field(default_factory=ServerConfig)
    session: SessionConfig = field(default_factory=SessionConfig)
    generation: GenerationConfig = field(default_factory=GenerationConfig)
    log: LogConfig = field(default_factory=LogConfig)
    
    def get_model_info(self, model_name: str) -> Optional[ModelEntry]:
        """根据名称获取模型信息"""
        for model in self.models.list:
            if model.name == model_name:
                return model
        return None
    
    def get_default_model(self) -> Optional[ModelEntry]:
        """获取默认模型"""
        if self.models.default:
            return self.get_model_info(self.models.default)
        if self.models.list:
            return self.models.list[0]
        return None
