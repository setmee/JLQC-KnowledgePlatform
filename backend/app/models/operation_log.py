from sqlalchemy import Column, Integer, String, JSON, DateTime, ForeignKey
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from app.models import Base


class OperationLog(Base):
    """操作日志模型"""
    __tablename__ = "operation_logs"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey('users.id'), nullable=False, comment='操作用户')
    department_id = Column(Integer, ForeignKey('departments.id'), nullable=False, comment='用户所在部门')
    operation_type = Column(String(50), nullable=False, comment='操作类型')
    operation_target = Column(String(50), nullable=False, comment='操作目标')
    target_id = Column(Integer, nullable=True, comment='目标ID')
    details = Column(JSON, nullable=True, comment='详细信息')
    ip_address = Column(String(45), nullable=True, comment='IP地址')
    user_agent = Column(String(500), nullable=True, comment='用户代理')
    created_at = Column(DateTime(timezone=True), server_default=func.now(), comment='创建时间')

    # 关系
    user = relationship("User", back_populates="operation_logs")
    department = relationship("Department")

    def __repr__(self):
        return f"<OperationLog(id={self.id}, user_id={self.user_id}, operation_type={self.operation_type})>"