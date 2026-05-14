from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.staticfiles import StaticFiles
from pathlib import Path
from app.config import settings
from app.api import auth, documents, comments, users
from app.api.admin import router as admin_router
from app.core.ws_manager import ws_manager

# 创建FastAPI应用
app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="类PPT文档管理系统 - 后端API",
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    openapi_url="/api/openapi.json"
)

# 安全响应头中间件（最先注册 = 最先执行 = 最外层）
from app.middleware.security_headers import SecurityHeadersMiddleware
app.add_middleware(SecurityHeadersMiddleware)

# API 限流中间件
from app.middleware.rate_limiter import RateLimitMiddleware
app.add_middleware(RateLimitMiddleware)

# GZip压缩中间件（JSON文本压缩率通常70-90%，大幅减少传输体积）
app.add_middleware(GZipMiddleware, minimum_size=1000)

# CORS中间件配置
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册路由
app.include_router(auth.router)
app.include_router(documents.router)
app.include_router(comments.router)
app.include_router(users.router)
app.include_router(admin_router)

# 静态文件服务（上传的文件）
uploads_path = Path(settings.UPLOAD_DIR)
uploads_path.mkdir(parents=True, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=str(uploads_path)), name="uploads")


@app.on_event("startup")
async def startup_event():
    """应用启动事件"""
    # 自动创建缺失的数据库表（幂等操作，已存在的表不受影响）
    from app.models import Base, engine
    from app.models import department, user, document, comment, operation_log, linked_file
    Base.metadata.create_all(bind=engine)
    
    print(f"🚀 {settings.APP_NAME} v{settings.APP_VERSION} 启动中...")
    print(f"📁 上传目录: {uploads_path.absolute()}")


@app.on_event("shutdown")
async def shutdown_event():
    """应用关闭事件"""
    print(f"👋 {settings.APP_NAME} 已关闭")


@app.get("/", tags=["系统"])
async def root():
    """系统根路径"""
    return {
        "name": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "status": "running"
    }


@app.get("/api/health", tags=["系统"])
async def health_check():
    """健康检查"""
    return {"status": "healthy"}


@app.websocket("/ws/comments/{doc_id}")
async def ws_comments(websocket: WebSocket, doc_id: int, token: str = Query(default="")):
    """评论实时推送 WebSocket（需 token 鉴权）"""
    # 验证 token
    if not token:
        await websocket.close(code=4001, reason="缺少认证 token")
        return

    from app.models import get_db
    from app.core.deps import get_user_from_token
    db_gen = get_db()
    db = next(db_gen)
    try:
        user = await get_user_from_token(token, db)
        if not user:
            await websocket.close(code=4001, reason="认证失败")
            return
    except Exception:
        await websocket.close(code=4001, reason="认证失败")
        return
    finally:
        try:
            next(db_gen)
        except StopIteration:
            pass

    await websocket.accept()
    ws_manager.connect(doc_id, websocket, user.id)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        ws_manager.disconnect(doc_id, websocket)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.DEBUG
    )