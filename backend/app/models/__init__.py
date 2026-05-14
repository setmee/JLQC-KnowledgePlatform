from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base
from app.config import settings

# 创建数据库引擎
engine = create_engine(
    settings.DATABASE_URL,
    pool_pre_ping=True,
    pool_recycle=3600,
    echo=settings.DEBUG
)

# 创建会话工厂
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# 创建基类
Base = declarative_base()


# 依赖注入：获取数据库会话
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# 导入所有模型以确保它们被注册到Base.metadata
from app.models.department import Department  # noqa: E402, F401
from app.models.user import User  # noqa: E402, F401
from app.models.document import Document  # noqa: E402, F401
from app.models.comment import Comment  # noqa: E402, F401
from app.models.operation_log import OperationLog  # noqa: E402, F401
from app.models.linked_file import LinkedFile  # noqa: E402, F401
