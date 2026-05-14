from sqlalchemy import Column, Integer, String, Text, JSON, Boolean, DateTime, ForeignKey, Enum
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
import enum
from app.models import Base


class DocumentStatus(str, enum.Enum):
    """文档状态枚举"""
    DRAFT = "draft"
    PUBLISHED = "published"


class Document(Base):
    """文档模型"""
    __tablename__ = "documents"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    title = Column(String(200), nullable=False, comment='文档标题')
    description = Column(Text, nullable=True, comment='文档描述')
    file_type = Column(String(20), default='slide', comment='文件类型: word/cell/slide')
    content = Column(JSON, nullable=True, comment='文档内容（已迁移到文件系统，此字段保留兼容）')
    file_path = Column(String(500), nullable=True, comment='文件存储路径')
    thumbnail = Column(String(500), nullable=True, comment='缩略图路径')
    department_id = Column(Integer, ForeignKey('departments.id'), nullable=False, comment='所属部门ID')
    version = Column(Integer, default=1, comment='当前版本号')
    version_history = Column(JSON, nullable=True, comment='历史版本（最多10个）')
    created_by = Column(Integer, ForeignKey('users.id'), nullable=False, comment='创建者ID')
    updated_by = Column(Integer, ForeignKey('users.id'), nullable=True, comment='最后更新者ID')
    view_count = Column(Integer, default=0, comment='查看次数')
    comment_count = Column(Integer, default=0, comment='评论数')
    view_password = Column(String(200), nullable=True, comment='查看密码(sha256 hash)')
    edit_password = Column(String(200), nullable=True, comment='编辑密码(sha256 hash)')
    password_set_by = Column(Integer, ForeignKey('users.id'), nullable=True, comment='密码设置者ID')
    password_set_at = Column(DateTime(timezone=True), nullable=True, comment='密码设置时间')
    locked_by = Column(Integer, ForeignKey('users.id'), nullable=True, comment='编辑锁持有者ID')
    locked_session = Column(String(64), nullable=True, comment='编辑锁会话ID（区分同一用户不同标签页）')
    locked_at = Column(DateTime(timezone=True), nullable=True, comment='编辑锁获取时间')
    status = Column(Enum(DocumentStatus, values_callable=lambda e: [x.value for x in e]), default=DocumentStatus.DRAFT, comment='状态')
    created_at = Column(DateTime(timezone=True), server_default=func.now(), comment='创建时间')
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), comment='更新时间')

    # 关系
    department = relationship("Department", backref="documents")
    creator = relationship("User", foreign_keys=[created_by], back_populates="documents")
    updater = relationship("User", foreign_keys=[updated_by], back_populates="updated_documents")
    password_setter = relationship("User", foreign_keys=[password_set_by])
    lock_holder = relationship("User", foreign_keys=[locked_by])
    comments = relationship("Comment", back_populates="document", cascade="all, delete-orphan")

    # Pydantic from_attributes 可读取的计算属性
    @property
    def creator_name(self):
        return self.creator.username if self.creator else None

    @property
    def has_view_password(self):
        return bool(self.view_password)

    @property
    def has_edit_password(self):
        return bool(self.edit_password)

    def __repr__(self):
        return f"<Document(id={self.id}, title={self.title}, version={self.version})>"
