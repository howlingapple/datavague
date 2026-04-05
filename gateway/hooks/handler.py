#!/usr/bin/env python3
"""
Hooks 请求处理器 (Hooks Handler)

实现类似 OpenClaw 的 createHooksRequestHandler，处理：
- POST /hooks/wake - 唤醒 Agent
- POST /hooks/agent - 调用 Agent
- 支持幂等性去重
- 支持自定义映射
"""

import hashlib
import json
import time
from typing import Optional, Callable, Dict, Any, Tuple
from dataclasses import dataclass
from enum import Enum

from fastapi import Request, HTTPException
from fastapi.responses import JSONResponse

from .dedupe import DedupeCache


class HookErrorCode(str, Enum):
    """Hook 错误码"""
    INVALID_REQUEST = "invalid_request"
    UNAUTHORIZED = "unauthorized"
    NOT_FOUND = "not_found"
    RATE_LIMITED = "rate_limited"
    PAYLOAD_TOO_LARGE = "payload_too_large"
    TIMEOUT = "timeout"


@dataclass
class AgentPayload:
    """Agent 请求参数"""
    message: str
    agent_id: Optional[str] = None
    session_key: Optional[str] = None
    wake_mode: Optional[str] = None
    deliver: bool = False
    channel: Optional[str] = None
    to: Optional[str] = None
    model: Optional[str] = None
    thinking: Optional[str] = None
    timeout_seconds: Optional[int] = None
    name: Optional[str] = None
    allow_unsafe_external_content: bool = False


@dataclass
class WakePayload:
    """Wake 请求参数"""
    text: str
    mode: str = "now"  # "now" or "next-heartbeat"


class HooksHandler:
    """
    Hooks 请求处理器
    
    处理 Webhook 请求，支持：
    1. Token 认证
    2. 请求去重（幂等性）
    3. Agent 调用调度
    4. Wake 唤醒调度
    """
    
    def __init__(
        self,
        base_path: str = "/hooks",
        token: Optional[str] = None,
        max_body_bytes: int = 10 * 1024 * 1024,
        dedupe_ttl_ms: int = 300_000,  # 5分钟
        dedupe_max: int = 1000
    ):
        self.base_path = base_path.rstrip("/")
        self.token = token
        self.max_body_bytes = max_body_bytes
        self.dedupe_cache = DedupeCache(ttl_ms=dedupe_ttl_ms, max_size=dedupe_max)
        
        # 调度回调（由外部设置）
        self.dispatch_agent_hook: Optional[Callable[[Dict[str, Any]], str]] = None
        self.dispatch_wake_hook: Optional[Callable[[Dict[str, Any]], None]] = None
    
    def set_dispatchers(
        self,
        dispatch_agent_hook: Callable[[Dict[str, Any]], str],
        dispatch_wake_hook: Optional[Callable[[Dict[str, Any]], None]] = None
    ):
        """设置调度器回调"""
        self.dispatch_agent_hook = dispatch_agent_hook
        self.dispatch_wake_hook = dispatch_wake_hook
    
    async def handle_request(self, path: str, request: Request) -> JSONResponse:
        """
        处理 Hooks 请求
        
        流程：
        1. 验证 Token
        2. 解析路径
        3. 读取请求体
        4. 去重检查
        5. 调度执行
        """
        # 1. 验证 Token
        await self._verify_token(request)
        
        # 2. 解析路径
        sub_path = path.strip("/")
        if not sub_path:
            raise HTTPException(status_code=404, detail="Not Found")
        
        # 3. 读取请求体
        body = await self._read_json_body(request)
        
        # 4. 处理不同路径
        if sub_path == "wake":
            return await self._handle_wake(body)
        elif sub_path == "agent":
            return await self._handle_agent(request, body)
        else:
            raise HTTPException(status_code=404, detail="Not Found")
    
    async def _verify_token(self, request: Request):
        """验证请求 Token"""
        if self.token is None:
            return  # 未配置 token，跳过验证
        
        # 从 Header 获取 token
        auth_header = request.headers.get("Authorization", "")
        token = None
        
        if auth_header.startswith("Bearer "):
            token = auth_header[7:]
        else:
            # 尝试从 X-OpenClaw-Token 获取
            token = request.headers.get("X-OpenClaw-Token")
        
        if not token:
            raise HTTPException(status_code=401, detail="Unauthorized")
        
        # 使用恒定时间比较防止时序攻击
        if not self._safe_compare(token, self.token):
            raise HTTPException(status_code=401, detail="Unauthorized")
    
    def _safe_compare(self, a: str, b: str) -> bool:
        """恒定时间字符串比较"""
        if len(a) != len(b):
            return False
        result = 0
        for x, y in zip(a, b):
            result |= ord(x) ^ ord(y)
        return result == 0
    
    async def _read_json_body(self, request: Request) -> Dict[str, Any]:
        """读取 JSON 请求体"""
        content_length = request.headers.get("Content-Length")
        if content_length:
            length = int(content_length)
            if length > self.max_body_bytes:
                raise HTTPException(status_code=413, detail="Payload Too Large")
        
        try:
            body = await request.body()
            if len(body) > self.max_body_bytes:
                raise HTTPException(status_code=413, detail="Payload Too Large")
            
            if not body:
                return {}
            
            return json.loads(body.decode("utf-8"))
        except json.JSONDecodeError:
            raise HTTPException(status_code=400, detail="Invalid JSON")
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"Failed to read body: {str(e)}")
    
    async def _handle_wake(self, payload: Dict[str, Any]) -> JSONResponse:
        """处理 wake 请求"""
        # 规范化参数
        normalized = self._normalize_wake_payload(payload)
        if not normalized["ok"]:
            return JSONResponse(
                status_code=400,
                content={"ok": False, "error": normalized["error"]}
            )
        
        # 调度 wake
        if self.dispatch_wake_hook:
            self.dispatch_wake_hook(normalized["value"])
        
        return JSONResponse(
            content={"ok": True, "mode": normalized["value"]["mode"]}
        )
    
    async def _handle_agent(
        self,
        request: Request,
        payload: Dict[str, Any]
    ) -> JSONResponse:
        """处理 agent 请求"""
        # 规范化参数
        normalized = self._normalize_agent_payload(payload)
        if not normalized["ok"]:
            return JSONResponse(
                status_code=400,
                content={"ok": False, "error": normalized["error"]}
            )
        
        data = normalized["value"]
        
        # 获取幂等性 key
        idempotency_key = self._resolve_idempotency_key(payload, request)
        
        # 构建去重 key
        replay_key = self._build_replay_cache_key(
            path="agent",
            token=self.token or "",
            idempotency_key=idempotency_key,
            dispatch_scope={
                "agentId": data.get("agent_id"),
                "sessionKey": data.get("session_key"),
                "message": data.get("message"),
            }
        )
        
        # 去重检查
        now = int(time.time() * 1000)
        cached_run_id = self.dedupe_cache.get(replay_key, now)
        if cached_run_id:
            return JSONResponse(
                content={"ok": True, "runId": cached_run_id}
            )
        
        # 调度 Agent
        if self.dispatch_agent_hook is None:
            return JSONResponse(
                status_code=503,
                content={"ok": False, "error": "Agent dispatcher not available"}
            )
        
        run_id = self.dispatch_agent_hook(data)
        
        # 缓存 runId
        self.dedupe_cache.set(replay_key, run_id, now)
        
        return JSONResponse(
            content={"ok": True, "runId": run_id}
        )
    
    def _normalize_wake_payload(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """规范化 wake 参数"""
        text = payload.get("text", "").strip()
        if not text:
            return {"ok": False, "error": "text is required"}
        
        mode = payload.get("mode", "now")
        if mode not in ["now", "next-heartbeat"]:
            return {"ok": False, "error": f"invalid mode: {mode}"}
        
        return {
            "ok": True,
            "value": {"text": text, "mode": mode}
        }
    
    def _normalize_agent_payload(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """规范化 agent 参数"""
        message = payload.get("message", "").strip()
        if not message:
            return {"ok": False, "error": "message is required"}
        
        return {
            "ok": True,
            "value": {
                "message": message,
                "agent_id": payload.get("agentId") or payload.get("agent_id"),
                "session_key": payload.get("sessionKey") or payload.get("session_key"),
                "wake_mode": payload.get("wakeMode") or payload.get("wake_mode"),
                "deliver": payload.get("deliver", False),
                "channel": payload.get("channel"),
                "to": payload.get("to"),
                "model": payload.get("model"),
                "thinking": payload.get("thinking"),
                "timeout_seconds": payload.get("timeoutSeconds") or payload.get("timeout_seconds"),
                "name": payload.get("name", "Hook"),
                "allow_unsafe_external_content": payload.get("allowUnsafeExternalContent", False),
            }
        }
    
    def _resolve_idempotency_key(
        self,
        payload: Dict[str, Any],
        request: Request
    ) -> str:
        """解析幂等性 key"""
        # 优先从 payload 获取
        key = payload.get("idempotencyKey") or payload.get("idempotency_key")
        if key:
            return str(key)
        
        # 从 Header 获取
        key = request.headers.get("Idempotency-Key")
        if key:
            return key
        
        # 生成默认 key（基于消息内容）
        message = payload.get("message", "")
        return hashlib.sha256(message.encode()).hexdigest()[:16]
    
    def _build_replay_cache_key(
        self,
        path: str,
        token: str,
        idempotency_key: str,
        dispatch_scope: Dict[str, Any]
    ) -> str:
        """构建去重缓存 key"""
        token_fp = hashlib.sha256(token.encode()).hexdigest()[:16]
        idem_fp = hashlib.sha256(idempotency_key.encode()).hexdigest()[:16]
        scope_fp = hashlib.sha256(
            json.dumps({"path": path, "scope": dispatch_scope}, sort_keys=True).encode()
        ).hexdigest()[:16]
        
        return f"{token_fp}:{scope_fp}:{idem_fp}"
