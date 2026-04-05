#!/usr/bin/env python3
"""
健康检查 (Health Checks)

实现类似 OpenClaw 的健康检查端点：
- /health - 存活检查（服务是否运行）
- /ready - 就绪检查（服务是否可接受请求）
"""

import time
from pathlib import Path
from typing import Dict, Any, List, Optional, Callable
from dataclasses import dataclass, field
from enum import Enum


class HealthStatus(str, Enum):
    """健康状态"""
    HEALTHY = "healthy"
    UNHEALTHY = "unhealthy"
    DEGRADED = "degraded"


@dataclass
class ComponentHealth:
    """组件健康状态"""
    name: str
    status: HealthStatus
    message: str = ""
    latency_ms: float = 0.0
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "status": self.status.value,
            "message": self.message,
            "latencyMs": self.latency_ms,
            **self.metadata
        }


@dataclass
class ReadinessResult:
    """就绪检查结果"""
    ready: bool
    status: HealthStatus
    components: List[ComponentHealth] = field(default_factory=list)
    uptime_ms: float = 0.0
    timestamp: int = 0
    
    def to_dict(self, include_details: bool = True) -> Dict[str, Any]:
        result = {
            "ready": self.ready,
            "status": self.status.value,
            "uptimeMs": int(self.uptime_ms),
            "timestamp": self.timestamp
        }
        
        if include_details:
            result["components"] = [c.to_dict() for c in self.components]
        
        return result


class HealthChecker:
    """
    健康检查器
    
    管理各个组件的健康状态，提供：
    - 存活检查（服务是否运行）
    - 就绪检查（依赖是否可用）
    """
    
    def __init__(self):
        self.start_time = time.time()
        self._components: Dict[str, ComponentHealth] = {}
        self._checks: Dict[str, Callable[[], ComponentHealth]] = {}
    
    def register_component(
        self,
        name: str,
        check_fn: Callable[[], ComponentHealth]
    ):
        """
        注册健康检查组件
        
        Args:
            name: 组件名称
            check_fn: 检查函数，返回 ComponentHealth
        """
        self._checks[name] = check_fn
    
    def update_component(self, component: ComponentHealth):
        """更新组件健康状态"""
        self._components[component.name] = component
    
    def get_liveness(self) -> Dict[str, Any]:
        """
        获取存活状态
        
        简单检查服务是否还在运行。
        """
        return {
            "ok": True,
            "status": "live",
            "uptimeMs": int((time.time() - self.start_time) * 1000)
        }
    
    def get_readiness(self, include_details: bool = True) -> ReadinessResult:
        """
        获取就绪状态
        
        检查所有依赖组件是否可用。
        """
        components = []
        all_healthy = True
        any_unhealthy = False
        
        # 执行所有注册的检查
        for name, check_fn in self._checks.items():
            try:
                start = time.time()
                component = check_fn()
                component.latency_ms = (time.time() - start) * 1000
                components.append(component)
                
                if component.status == HealthStatus.UNHEALTHY:
                    all_healthy = False
                    any_unhealthy = True
                elif component.status == HealthStatus.DEGRADED:
                    all_healthy = False
            except Exception as e:
                component = ComponentHealth(
                    name=name,
                    status=HealthStatus.UNHEALTHY,
                    message=f"Check failed: {str(e)}"
                )
                components.append(component)
                all_healthy = False
                any_unhealthy = True
        
        # 确定整体状态
        if any_unhealthy:
            status = HealthStatus.UNHEALTHY
        elif not all_healthy:
            status = HealthStatus.DEGRADED
        else:
            status = HealthStatus.HEALTHY
        
        return ReadinessResult(
            ready=all_healthy,
            status=status,
            components=components,
            uptime_ms=(time.time() - self.start_time) * 1000,
            timestamp=int(time.time() * 1000)
        )
    
    def check_model_manager(self) -> ComponentHealth:
        """检查模型后端状态"""
        try:
            import sys
            sys.path.insert(0, str(Path(__file__).parent.parent))
            from model.preloader import ModelPreloader
            from config.loader import load_config

            cfg = load_config()
            default_model = cfg.get_default_model()
            model_name = default_model.name if default_model else None

            if model_name:
                backend = ModelPreloader.get_or_load_model(model_name)
            else:
                backend = ModelPreloader.get_model_manager()

            if backend and backend.is_ready:
                return ComponentHealth(
                    name="modelManager",
                    status=HealthStatus.HEALTHY,
                    message=f"Model backend ready ({backend.model_name})",
                    metadata={"modelName": backend.model_name}
                )
            else:
                return ComponentHealth(
                    name="modelManager",
                    status=HealthStatus.DEGRADED,
                    message="Model backend not ready"
                )
        except Exception as e:
            return ComponentHealth(
                name="modelManager",
                status=HealthStatus.UNHEALTHY,
                message=f"Model backend check failed: {str(e)}"
            )
    
    def check_skills_registry(self) -> ComponentHealth:
        """检查 Skills 注册中心状态"""
        try:
            import sys
            sys.path.insert(0, str(Path(__file__).parent.parent))
            from skills.registry import SkillsRegistry
            
            registry = SkillsRegistry()
            skills = registry.list_skills()
            
            return ComponentHealth(
                name="skillsRegistry",
                status=HealthStatus.HEALTHY,
                message=f"{len(skills)} skills registered",
                metadata={"skills": skills}
            )
        except Exception as e:
            return ComponentHealth(
                name="skillsRegistry",
                status=HealthStatus.UNHEALTHY,
                message=f"Skills registry check failed: {str(e)}"
            )


# 全局健康检查器
_health_checker: Optional[HealthChecker] = None


def get_health_checker() -> HealthChecker:
    """获取全局健康检查器"""
    global _health_checker
    if _health_checker is None:
        _health_checker = HealthChecker()
        # 注册默认检查
        _health_checker.register_component(
            "modelManager",
            _health_checker.check_model_manager
        )
        _health_checker.register_component(
            "skillsRegistry",
            _health_checker.check_skills_registry
        )
    return _health_checker
