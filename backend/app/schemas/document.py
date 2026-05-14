from pydantic import BaseModel, Field
from typing import Optional, Dict, List, Any
from datetime import datetime


class DocumentElement(BaseModel):
    """文档元素"""
    id: str
    type: str  # text, image, link
    content: Optional[str] = None
    x: int
    y: int
    width: int
    height: int
    src: Optional[str] = None  # 图片路径
    url: Optional[str] = None  # 链接URL
    style: Optional[Dict[str, Any]] = None


class DocumentContent(BaseModel):
    """文档内容"""
    version: str = "1.0"
    elements: List[DocumentElement] = []


class DocumentBase(BaseModel):
    """文档基础信息"""
    title: str = Field(..., min_length=1, max_length=200)
    description: Optional[str] = None


class DocumentCreate(DocumentBase):
    """创建文档请求"""
    content: Optional[Any] = None


class DocumentUpdate(BaseModel):
    """更新文档请求"""
    title: Optional[str] = Field(None, min_length=1, max_length=200)
    description: Optional[str] = None
    content: Optional[Any] = None
    status: Optional[str] = None


class DocumentResponse(DocumentBase):
    """文档响应"""
    id: int
    content: Optional[Any] = None
    file_type: Optional[str] = 'slide'
    file_path: Optional[str] = None
    thumbnail: Optional[str] = None
    department_id: int
    version: int
    created_by: int
    creator_name: Optional[str] = None
    updated_by: Optional[int] = None
    view_count: int
    comment_count: int
    has_view_password: bool = False
    has_edit_password: bool = False
    password_setter_name: Optional[str] = None
    password_set_at: Optional[str] = None
    status: str
    locked_by: Optional[int] = None
    locked_by_name: Optional[str] = None
    locked_at: Optional[str] = None
    is_onlyoffice: bool = False
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class DocumentListItem(BaseModel):
    """文档列表项（不含content，避免大数据传输）"""
    id: int
    title: str
    description: Optional[str] = None
    file_type: Optional[str] = 'slide'
    file_path: Optional[str] = None
    thumbnail: Optional[str] = None
    department_id: int
    version: int
    created_by: int
    creator_name: Optional[str] = None
    updated_by: Optional[int] = None
    view_count: int
    comment_count: int
    has_view_password: bool = False
    has_edit_password: bool = False
    status: str
    locked_by: Optional[int] = None
    locked_by_name: Optional[str] = None
    locked_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class DocumentUpload(BaseModel):
    """上传文档请求"""
    title: str = Field(..., min_length=1, max_length=200)
    description: Optional[str] = None


class DocumentVersionResponse(BaseModel):
    """文档版本响应"""
    version: int
    content: Dict[str, Any]
    user_id: int
    created_at: str