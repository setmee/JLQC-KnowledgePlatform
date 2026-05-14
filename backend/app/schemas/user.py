from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime


class UserBase(BaseModel):
    """用户基础信息"""
    username: str = Field(..., min_length=3, max_length=50)
    real_name: str = Field(..., min_length=1, max_length=50)
    email: Optional[str] = None


class UserCreate(UserBase):
    """创建用户请求"""
    password: str = Field(..., min_length=6, max_length=100)
    department_id: Optional[int] = None
    role: Optional[str] = "user"


class UserUpdate(BaseModel):
    """更新用户请求"""
    real_name: Optional[str] = Field(None, min_length=1, max_length=50)
    email: Optional[str] = None
    is_muted: Optional[bool] = None
    is_active: Optional[bool] = None


class UserResponse(UserBase):
    """用户响应"""
    id: int
    role: str
    department_id: int
    department_name: str = "未知"
    is_muted: bool
    is_active: bool
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class UserLogin(BaseModel):
    """登录请求"""
    username: str
    password: str


class TokenResponse(BaseModel):
    """令牌响应"""
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int


class PasswordResetRequest(BaseModel):
    """密码重置请求"""
    new_password: str = Field(..., min_length=6, max_length=100)


class RefreshTokenRequest(BaseModel):
    """刷新令牌请求"""
    refresh_token: str
