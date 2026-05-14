"""
安全响应头中间件
为所有 HTTP 响应添加安全相关的 HTTP 头，保护机密文件传输安全。
"""
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """安全响应头中间件"""

    async def dispatch(self, request: Request, call_next):
        response: Response = await call_next(request)

        # 防止 MIME 类型嗅探
        response.headers["X-Content-Type-Options"] = "nosniff"

        # 防止点击劫持
        response.headers["X-Frame-Options"] = "SAMEORIGIN"

        # XSS 防护
        response.headers["X-XSS-Protection"] = "1; mode=block"

        # Referrer 策略（仅发送来源域名，不暴露完整路径）
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"

        # 内容安全策略（允许同源和 OnlyOffice）
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "script-src 'self' 'unsafe-inline' 'unsafe-eval' blob:; "
            "style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data: blob:; "
            "font-src 'self' data:; "
            "connect-src 'self' ws: wss:; "
            "frame-src 'self'; "
            "worker-src 'self' blob:;"
        )

        # 权限策略（限制浏览器功能）
        response.headers["Permissions-Policy"] = (
            "camera=(), microphone=(), geolocation=()"
        )

        # HSTS（仅在生产环境 HTTPS 下生效）
        # 生产环境 Nginx 代理会添加 Strict-Transport-Security
        # 这里作为后备
        if request.url.scheme == "https":
            response.headers["Strict-Transport-Security"] = (
                "max-age=31536000; includeSubDomains; preload"
            )

        # 缓存控制：API 响应不缓存（防止敏感数据被缓存）
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = (
                "no-store, no-cache, must-revalidate, proxy-revalidate"
            )
            response.headers["Pragma"] = "no-cache"

        return response