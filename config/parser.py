#!/usr/bin/env python3
"""
配置解析器

将 YAML 配置字典解析为结构化数据类
"""

from typing import Dict, Any, Optional, List
from .schemas import (
    AppConfig, AgentsConfig, AgentEntry, 
    DetectionRule, MaskingPolicy, ToolConfig, OutputSchema,
    WorkflowConfig, WorkflowNode,
    CheckpointConfig, CheckpointJsonConfig, CheckpointSqliteConfig, CheckpointPerformanceConfig,
    ServerConfig, ModelEntry, ModelsConfig,
    SessionConfig, GenerationConfig, LogConfig,
)


def parse_config(config_dict: Dict[str, Any]) -> AppConfig:
    """解析配置字典为结构化 AppConfig"""
    return AppConfig(
        agents=_parse_agents_config(config_dict.get("agents", {})),
        models=_parse_models_config(config_dict.get("models", {})),
        workflow=_parse_workflow_config(config_dict.get("workflow", {})),
        checkpoint=_parse_checkpoint_config(config_dict.get("checkpoint", {})),
        server=_parse_server_config(config_dict.get("server", {})),
        session=_parse_session_config(config_dict.get("session", {})),
        generation=_parse_generation_config(config_dict.get("generation", {})),
        log=_parse_log_config(config_dict.get("log", {})),
    )


def _parse_agents_config(agents_dict: Dict[str, Any]) -> AgentsConfig:
    """解析 agents 配置"""
    agent_entries = []
    for agent_data in agents_dict.get("list", []):
        if not isinstance(agent_data, dict):
            continue
        if not agent_data.get("id"):
            continue
        agent_entries.append(_parse_agent_entry(agent_data))
    
    # 如果没有配置任何 agent，创建默认的
    if not agent_entries:
        agent_entries = [_create_default_detector(), _create_default_transformer()]
    
    return AgentsConfig(
        default_agent_id=agents_dict.get("default_agent_id", "main"),
        list=agent_entries,
    )


def _parse_agent_entry(agent_data: Dict[str, Any]) -> AgentEntry:
    """解析单个 agent 配置"""
    skills_dirs = agent_data.get("skills_dirs", ["./skills"])
    if isinstance(skills_dirs, str):
        skills_dirs = [skills_dirs]
    
    # 解析工具配置
    tools_data = agent_data.get("tools", {})
    tools = ToolConfig(
        allow=tools_data.get("allow", []),
        deny=tools_data.get("deny", []),
    )
    
    # 解析输出格式
    output_schema_data = agent_data.get("output_schema", {})
    output_schema = OutputSchema(
        type=output_schema_data.get("type", "text"),
        required=output_schema_data.get("required", []),
    )
    
    # 解析检测规则
    detection_rules = []
    for rule_data in agent_data.get("detection_rules", []):
        detection_rules.append(DetectionRule(
            type=rule_data.get("type", ""),
            pattern=rule_data.get("pattern", ""),
            model=rule_data.get("model", ""),
            confidence_threshold=rule_data.get("confidence_threshold", 0.8),
            description=rule_data.get("description", ""),
            context_window=rule_data.get("context_window", 0),
        ))
    
    # 解析脱敏策略
    masking_policies = []
    for policy_data in agent_data.get("masking_policies", []):
        masking_policies.append(MaskingPolicy(
            entity_type=policy_data.get("entity_type", ""),
            default_strategy=policy_data.get("default_strategy", "replacement"),
            config=policy_data.get("config", {}),
            alternatives=policy_data.get("alternatives", []),
            template=policy_data.get("template", ""),
        ))
    
    return AgentEntry(
        id=agent_data["id"],
        name=agent_data.get("name", ""),
        description=agent_data.get("description", ""),
        identity=agent_data.get("identity", ""),
        role=agent_data.get("role", "general"),
        default=agent_data.get("default", False),
        capabilities=agent_data.get("capabilities", []),
        enable_tools=agent_data.get("enable_tools", True),
        enable_memory=agent_data.get("enable_memory", True),
        enable_skills=agent_data.get("enable_skills", True),
        workspace=agent_data.get("workspace", ""),
        agent_dir=agent_data.get("agent_dir", ""),
        skills_dirs=skills_dirs,
        skills_allow=agent_data.get("skills_allow", []),
        model=agent_data.get("model", "Qwen3.5-0.8B"),
        temperature=agent_data.get("temperature", 0.7),
        max_tokens=agent_data.get("max_tokens", 512),
        tools=tools,
        input_requires=agent_data.get("input_requires", []),
        output_schema=output_schema,
        detection_rules=detection_rules,
        masking_policies=masking_policies,
        sandbox=agent_data.get("sandbox"),
    )


def _create_default_detector() -> AgentEntry:
    """创建默认检测 Agent"""
    return AgentEntry(
        id="detector",
        name="敏感信息检测器",
        description="识别敏感信息，只检测不修改",
        identity="你是敏感信息检测专家。只输出识别结果，严禁修改数据。",
        role="detection",
        default=True,
        capabilities=["pii_detection"],
        detection_rules=[
            DetectionRule(type="phone", pattern=r"1[3-9]\d{9}", confidence_threshold=0.9),
            DetectionRule(type="id_card", pattern=r"\d{17}[\dXx]", confidence_threshold=0.95),
        ],
    )


def _create_default_transformer() -> AgentEntry:
    """创建默认转换 Agent"""
    return AgentEntry(
        id="transformer",
        name="数据脱敏处理器",
        description="对识别的敏感信息进行脱敏",
        identity="你是数据脱敏专家。严格按照给定实体列表脱敏，不检测新信息。",
        role="transformation",
        capabilities=["pii_masking"],
        input_requires=["entity_list"],
        masking_policies=[
            MaskingPolicy(entity_type="phone", default_strategy="partial_mask", config={"keep_first": 3, "keep_last": 4, "mask_char": "*"}),
            MaskingPolicy(entity_type="name", default_strategy="partial_mask", config={"keep_first": 1, "mask_char": "*"}),
        ],
    )


def _parse_models_config(models_dict: Dict[str, Any]) -> ModelsConfig:
    """解析模型配置"""
    model_entries = []
    for model_data in models_dict.get("list", []):
        model_entries.append(ModelEntry(
            name=model_data.get("name", ""),
            provider=model_data.get("provider", "local"),
            path=model_data.get("path", ""),
            device=model_data.get("device", "cpu"),
            api_base_url=model_data.get("api_base_url", ""),
            api_key=model_data.get("api_key", ""),
            api_model_id=model_data.get("api_model_id", ""),
            max_length=model_data.get("max_length", 2048),
            description=model_data.get("description", ""),
        ))

    return ModelsConfig(
        list=model_entries,
        preload=models_dict.get("preload", {}),
        default=models_dict.get("default", ""),
    )


def _parse_workflow_config(workflow_dict: Dict[str, Any]) -> WorkflowConfig:
    """解析工作流配置"""
    nodes = []
    for node_data in workflow_dict.get("default_flow", []):
        nodes.append(WorkflowNode(
            node=node_data.get("node", ""),
            agent=node_data.get("agent", ""),
            condition=node_data.get("condition", ""),
        ))
    
    return WorkflowConfig(default_flow=nodes)


def _parse_checkpoint_config(checkpoint_dict: Dict[str, Any]) -> CheckpointConfig:
    """解析持久化配置"""
    json_config = checkpoint_dict.get("json", {})
    sqlite_config = checkpoint_dict.get("sqlite", {})
    perf_config = checkpoint_dict.get("performance", {})
    
    return CheckpointConfig(
        enabled=checkpoint_dict.get("enabled", True),
        storage_type=checkpoint_dict.get("storage_type", "json"),
        json=CheckpointJsonConfig(
            base_dir=json_config.get("base_dir", "./checkpoints"),
            max_history_per_session=json_config.get("max_history_per_session", 10),
            auto_cleanup=json_config.get("auto_cleanup", True),
            cleanup_after_days=json_config.get("cleanup_after_days", 7),
        ),
        sqlite=CheckpointSqliteConfig(
            db_path=sqlite_config.get("db_path", "./checkpoints.db"),
        ),
        performance=CheckpointPerformanceConfig(
            async_write=perf_config.get("async_write", True),
            write_interval=perf_config.get("write_interval", 5),
        ),
    )


def _parse_server_config(server_dict: Dict[str, Any]) -> ServerConfig:
    """解析服务器配置"""
    return ServerConfig(
        host=server_dict.get("host", "0.0.0.0"),
        port=server_dict.get("port", 8003),
        workers=server_dict.get("workers", 1),
    )


def _parse_session_config(session_dict: Dict[str, Any]) -> SessionConfig:
    """解析会话配置"""
    return SessionConfig(
        max_sessions=session_dict.get("max_sessions", 100),
        timeout=session_dict.get("timeout", 3600),
        context_window=session_dict.get("context_window", 10),
    )


def _parse_generation_config(gen_dict: Dict[str, Any]) -> GenerationConfig:
    """解析生成配置"""
    return GenerationConfig(
        max_new_tokens=gen_dict.get("max_new_tokens", 512),
        temperature=gen_dict.get("temperature", 0.7),
        top_p=gen_dict.get("top_p", 0.9),
        do_sample=gen_dict.get("do_sample", True),
    )


def _parse_log_config(log_dict: Dict[str, Any]) -> LogConfig:
    """解析日志配置"""
    return LogConfig(level=log_dict.get("level", "INFO"))
