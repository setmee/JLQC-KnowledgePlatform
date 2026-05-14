from sqlalchemy import Column, Integer, String, DateTime
from sqlalchemy.sql import func
from app.models import Base


class Department(Base):
    """部门模型"""
    __tablename__ = "departments"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    name = Column(String(50), unique=True, nullable=False, comment='部门名称')
    code = Column(String(20), unique=True, nullable=False, comment='部门代码')
    admin_prefix = Column(String(20), nullable=False, comment='管理员前缀')
    created_at = Column(DateTime(timezone=True), server_default=func.now(), comment='创建时间')

    def __repr__(self):
        return f"<Department(id={self.id}, name={self.name})>"