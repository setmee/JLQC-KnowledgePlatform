from sqlalchemy import Column, Integer, String, Boolean, DateTime, ForeignKey, Enum
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
import enum
from app.models import Base


class UserRole(str, enum.Enum):
    """用户角色枚举"""
    SUPER_ADMIN = "super_admin"
    ADMIN = "admin"
    USER = "user"


class User(Base):
    """用户模型"""
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    username = Column(String(50), unique=True, nullable=False, index=True, comment='用户名')
    password_hash = Column(String(255), nullable=False, comment='密码哈希')
    real_name = Column(String(50), nullable=False, comment='真实姓名')
    email = Column(String(100), nullable=False, default='', comment='邮箱')
    role = Column(Enum(UserRole, values_callable=lambda e: [x.value for x in e]), nullable=False, default=UserRole.USER, comment='角色')
    department_id = Column(Integer, ForeignKey('departments.id'), nullable=False, comment='所属部门ID')
    is_muted = Column(Boolean, default=False, comment='是否禁言')
    created_by = Column(Integer, ForeignKey('users.id'), nullable=True, comment='创建人ID')
    created_at = Column(DateTime(timezone=True), server_default=func.now(), comment='创建时间')
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), comment='更新时间')
    is_active = Column(Boolean, default=True, comment='账号是否激活')

    # 关系
    department = relationship("Department", backref="users")
    creator = relationship("User", remote_side=[id], backref="created_users")
    documents = relationship("Document", back_populates="creator", foreign_keys="Document.created_by")
    updated_documents = relationship("Document", back_populates="updater", foreign_keys="Document.updated_by")
    comments = relationship("Comment", back_populates="author")
    operation_logs = relationship("OperationLog", back_populates="user")

    @property
    def department_name(self):
        """获取部门名称"""
        return self.department.name if self.department else "未知"

    def __repr__(self):
        return f"<User(id={self.id}, username={self.username}, role={self.role})>"
