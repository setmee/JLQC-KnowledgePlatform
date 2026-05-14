import os
from pydantic_settings import BaseSettings
from functools import lru_cache

# 获取项目根目录（.env文件所在目录）
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class Settings(BaseSettings):
    # 应用配置
    APP_NAME: str = "PPT文档管理系统"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False
    
    # 数据库配置
    DATABASE_URL: str = "mysql+pymysql://root:123456@localhost:3306/ppt_editor"
    
    # Redis配置
    REDIS_URL: str = "redis://localhost:6379/0"
    
    # JWT配置
    SECRET_KEY: str = "your-secret-key-change-in-production-please"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 120  # 2小时
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    
    # 文件上传配置
    UPLOAD_DIR: str = "uploads"
    MAX_IMAGE_SIZE: int = 5 * 1024 * 1024  # 5MB
    MAX_DOCUMENT_SIZE: int = 200 * 1024 * 1024  # 200MB（用户要求）
    MAX_PDF_SIZE: int = 200 * 1024 * 1024  # 200MB
    ALLOWED_IMAGE_EXTENSIONS: set = {'.jpg', '.jpeg', '.png', '.gif', '.webp'}
    ALLOWED_DOC_EXTENSIONS: set = {'.pdf', '.ppt', '.pptx', '.doc', '.docx', '.xls', '.xlsx'}
    
    # API限流配置
    RATE_LIMIT_AUTH: int = 10  # 认证相关API每分钟10次
    RATE_LIMIT_API: int = 120  # 普通API每分钟120次（宽松）
    
    # 登录安全配置
    LOGIN_MAX_ATTEMPTS: int = 5  # 登录失败最大次数
    LOGIN_LOCKOUT_MINUTES: int = 15  # 锁定时长（分钟）
    
    # CORS配置
    CORS_ORIGINS: list = ["http://localhost:5173", "http://localhost:3000"]
    
    # 文档版本配置
    MAX_DOCUMENT_VERSIONS: int = 5
    
    # OnlyOffice Document Server 配置
    ONLYOFFICE_URL: str = "http://localhost:8080"  # Document Server 地址
    ONLYOFFICE_JWT_SECRET: str = "onlyoffice_jwt_secret_demo4_change_in_production"
    ONLYOFFICE_CALLBACK_URL: str = "http://host.docker.internal:8000/api/documents/onlyoffice-callback"
    ONLYOFFICE_EDITOR_MODE: bool = True  # True=编辑模式, False=查看模式
    
    # 分页配置
    DEFAULT_PAGE_SIZE: int = 20
    MAX_PAGE_SIZE: int = 100
    
    # 操作日志配置
    ENABLE_OPERATION_LOG: bool = True
    
    class Config:
        env_file = os.path.join(BASE_DIR, ".env")
        case_sensitive = True


@lru_cache()
def get_settings() -> Settings:
    return Settings()


settings = get_settings()


# Redis键命名规范（兼容旧引用）
REDO_KEY_SCHEMA = REDIS_KEY_SCHEMA = {
    'session': 'sess:{user_id}:{token_suffix}',
    'user_perms': 'user:{user_id}:permissions',
    'document': 'doc:{doc_id}:content',
    'comments': 'doc:{doc_id}:comments',
    'comment_count': 'doc:{doc_id}:comment_count',
    'rate_limit': 'limit:{user_id}:{endpoint}',
}

# Redis TTL策略
REDIS_TTL = {
    'session': 7 * 24 * 60 * 60,           # 7天
    'user_perms': 30 * 60,                 # 30分钟
    'document': 5 * 60,                    # 5分钟
    'comments': 10 * 60,                   # 10分钟
    'comment_count': 60 * 60,              # 1小时
    'rate_limit': 60,                      # 1分钟
}