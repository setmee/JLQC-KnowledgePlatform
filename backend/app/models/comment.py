from sqlalchemy import Column, Integer, Text, Boolean, DateTime, ForeignKey, String, text, JSON
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from app.models import Base


class Comment(Base):
    """评论模型"""
    __tablename__ = "comments"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    document_id = Column(Integer, ForeignKey('documents.id', ondelete='CASCADE'), nullable=False, comment='文档ID')
    user_id = Column(Integer, ForeignKey('users.id'), nullable=False, comment='评论者ID')
    parent_id = Column(Integer, ForeignKey('comments.id'), nullable=True, comment='父评论ID（回复）')
    content = Column(Text, nullable=False, comment='评论内容')
    reply_to_name = Column(String(100), nullable=True, comment='回复目标用户名')
    is_deleted = Column(Boolean, default=False, server_default=text('0'), nullable=False, comment='是否删除')
    is_pinned = Column(Boolean, default=False, server_default=text('0'), nullable=False, comment='是否置顶')
    created_at = Column(DateTime(timezone=True), server_default=func.now(), comment='创建时间')
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), comment='更新时间')
    
    # V2: 页面级/划词/对象评论支持
    page_index = Column(Integer, nullable=True, comment='页码索引（从0开始，null表示文档级评论）')
    comment_type = Column(String(20), default='document', server_default='document', nullable=False, 
                          comment='评论类型: document(文档级)/page(页面级)/selection(划词)/object(对象)')
    selection_data = Column(JSON, nullable=True, comment='划词数据: {selected_text, rect:{x,y,w,h}, text_indices:[...]}')
    highlights = Column(JSON, nullable=True, comment='高亮区域数据: [{x,y,w,h,color}]')
    
    # 对象评论支持（V1 fabric.js 模式）
    object_index = Column(Integer, nullable=True, comment='被评论对象在页面中的索引')
    object_snapshot = Column(JSON, nullable=True, comment='对象快照: {type, text/src, width, height}')

    # 关系
    document = relationship("Document", back_populates="comments")
    author = relationship("User", back_populates="comments")

    def __repr__(self):
        return f"<Comment(id={self.id}, document_id={self.document_id}, user_id={self.user_id}, page_index={self.page_index})>"
