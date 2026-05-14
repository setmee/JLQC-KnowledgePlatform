from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime


class CommentCreate(BaseModel):
    """创建评论请求"""
    content: str = Field(..., min_length=1, max_length=1000)
    parent_id: Optional[int] = None
    reply_to_name: Optional[str] = None


class SelectionCommentCreate(BaseModel):
    """创建划词评论请求"""
    content: str = Field(..., min_length=1, max_length=1000)
    page_index: int = Field(..., ge=0, description="页码索引（从0开始）")
    comment_type: str = Field(default="selection", pattern="^(page|selection)$", description="评论类型")
    selection_data: Optional[Dict[str, Any]] = Field(None, description="划词数据: {selected_text, rect:{x,y,w,h}}")
    highlights: Optional[List[Dict[str, Any]]] = Field(None, description="高亮区域: [{x,y,w,h,color}]")


class PageCommentCreate(BaseModel):
    """创建页面评论请求"""
    content: str = Field(..., min_length=1, max_length=1000)
    page_index: int = Field(..., ge=0, description="页码索引（从0开始）")


class ObjectCommentCreate(BaseModel):
    """创建对象评论请求（V1 fabric.js 对象选中）"""
    content: str = Field(..., min_length=1, max_length=1000)
    page_index: int = Field(..., ge=0, description="页码索引（从0开始）")
    object_index: int = Field(..., ge=0, description="对象在页面中的索引")
    object_snapshot: Optional[Dict[str, Any]] = Field(None, description="对象快照: {type, text/src, width, height}")


class CommentResponse(BaseModel):
    """评论响应"""
    id: int
    document_id: int
    user_id: int
    user_name: Optional[str] = None
    parent_id: Optional[int] = None
    reply_to_name: Optional[str] = None
    content: str
    is_pinned: bool = False
    is_deleted: bool = False
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    replies: List["CommentResponse"] = []
    # V2 字段
    page_index: Optional[int] = None
    comment_type: str = "document"
    selection_data: Optional[Dict[str, Any]] = None
    highlights: Optional[List[Dict[str, Any]]] = None
    # 对象评论
    object_index: Optional[int] = None
    object_snapshot: Optional[Dict[str, Any]] = None

    class Config:
        from_attributes = True
