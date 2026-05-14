"""
链接文件模型 - 记录上传的链接文件元数据
"""
from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Text
from sqlalchemy.sql import func
from app.models import Base


class LinkedFile(Base):
    __tablename__ = "linked_files"

    id = Column(Integer, primary_key=True, autoincrement=True)
    document_id = Column(Integer, ForeignKey("documents.id"), nullable=True, comment="关联的PPT文档ID")
    original_filename = Column(String(255), nullable=False, comment="原始文件名")
    stored_filename = Column(String(255), nullable=False, comment="存储文件名（唯一）")
    file_type = Column(String(100), nullable=True, comment="MIME类型")
    file_size = Column(Integer, default=0, comment="文件大小(字节)")
    file_ext = Column(String(20), nullable=True, comment="文件扩展名")
    storage_path = Column(String(500), nullable=False, comment="文件存储路径")
    uploaded_by = Column(Integer, ForeignKey("users.id"), nullable=True, comment="上传者")
    department_id = Column(Integer, ForeignKey("departments.id"), nullable=True, comment="所属部门")
    created_at = Column(DateTime, server_default=func.now(), comment="创建时间")