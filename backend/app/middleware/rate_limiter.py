"""
API 限流中间件 — 基于 Redis 令牌桶算法
宽松阈值，不影响正常使用体验。
"""
import time
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse
from app.core.redis import redis_manager


# 限流规则：路径前缀 -> (每分钟最大请求数, 错误提示)
RATE_LIMITS = {
    "/api/auth/login": (10, "登录请求过于频繁，请稍后再试"),
    "/api/auth/refresh": (20, "请求过于频繁，请稍后再试"),
    "/api/auth/logout": (20, "请求过于频繁，请稍后再试"),
    "/api/documents/import": (20, "上传请求过于频繁，请稍后再试"),
    "/api/documents/onlyoffice-callback": (1000, "回调请求过于频繁"),  # OnlyOffice 内部回调不限
}

# 默认限流
DEFAULT_RATE_LIMIT = (120, "请求过于频繁，请稍后再试")


class RateLimitMiddleware(BaseHTTPMiddleware):
    """API 限流中间件"""

    async def dispatch(self, request: Request, call_next):
        # 跳过非 API 路径（静态文件、WebSocket 等）
        path = request.url.path
        if not path.startswith("/api/"):
            return await call_next(request)

        # 跳过健康检查
        if path in ("/", "/api/health"):
            return await call_next(request)

        # 匹配限流规则
        limit, message = DEFAULT_RATE_LIMIT
        for prefix, (lim, msg) in RATE_LIMITS.items():
            if path.startswith(prefix):
                limit, message = lim, msg
                break

        # 获取客户端标识（IP 或 user_id）
        client_id = self._get_client_id(request)

        # 检查限流
        key = f"rate_limit:{client_id}:{path}"
        try:
            current = await redis_manager.incr(key)
            if current == 1:
                await redis_manager.expire(key, 60)  # 1 分钟窗口
            if current > limit:
                return JSONResponse(
                    status_code=429,
                    content={"detail": message}
                )
        except Exception:
            # Redis 不可用时不阻断请求
            pass

        return await call_next(request)

    def _get_client_id(self, request: Request) -> str:
        """获取客户端标识"""
        # 尝试从 Authorization header 获取用户标识
        auth = request.headers.get("authorization", "")
        if auth.startswith("Bearer "):
            # 使用 token 哈希作为标识（不需要解码）
            return f"user:{hash(auth[7:20])}"

        # 回退到 IP 地址
        forwarded = request.headers.get("x-forwarded-for", "")
        if forwarded:
            return f"ip:{forwarded.split(',')[0].strip()}"

        client_host = request.client.host if request.client else "unknown"
        return f"ip:{client_host}"