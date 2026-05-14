"""
超级管理员相关 Schema
"""
from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime


class DepartmentCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=50)
    code: str = Field(..., min_length=1, max_length=20)
    admin_prefix: Optional[str] = Field("", max_length=20)


class DepartmentUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=50)
    code: Optional[str] = Field(None, min_length=1, max_length=20)
    admin_prefix: Optional[str] = Field(None, max_length=20)


class DepartmentResponse(BaseModel):
    id: int
    name: str
    code: str
    admin_prefix: str
    created_at: datetime
    user_count: int = 0
    document_count: int = 0

    class Config:
        from_attributes = True


class AdminUserCreate(BaseModel):
    username: str = Field(..., min_length=3, max_length=50)
    password: str = Field(..., min_length=6, max_length=100)
    real_name: str = Field(..., min_length=1, max_length=50)
    email: Optional[str] = None
    department_id: int
    role: Optional[str] = "user"


class AdminUserUpdate(BaseModel):
    real_name: Optional[str] = Field(None, min_length=1, max_length=50)
    email: Optional[str] = None
    department_id: Optional[int] = None
    role: Optional[str] = None
    is_muted: Optional[bool] = None
    is_active: Optional[bool] = None


class RoleChangeRequest(BaseModel):
    role: str = Field(..., pattern=r"^(super_admin|admin|user)$")


class PasswordResetByAdmin(BaseModel):
    new_password: str = Field(..., min_length=4, max_length=100)


class DashboardStats(BaseModel):
    total_users: int = 0
    total_documents: int = 0
    total_departments: int = 0
    active_users_today: int = 0
    documents_today: int = 0
    operations_today: int = 0


class DashboardResponse(BaseModel):
    stats: DashboardStats
    recent_operations: list = []
    department_stats: list = []