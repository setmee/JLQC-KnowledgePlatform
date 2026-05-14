from fastapi import APIRouter, Depends, status, HTTPException
from sqlalchemy.orm import Session
from typing import Optional
from sqlalchemy.orm import joinedload
from app.models import get_db
from app.models.user import User, UserRole
from app.core.deps import get_current_admin_user, get_pagination_params, PaginationParams
from app.schemas.user import UserCreate, UserUpdate, UserResponse, PasswordResetRequest
from app.schemas.common import ApiResponse, PaginatedResponse
from app.services.auth_service import AuthService
from app.core.security import get_password_hash

router = APIRouter(prefix="/api/users", tags=["用户管理"])


@router.get("", response_model=PaginatedResponse[UserResponse])
async def get_users(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_admin_user),
    pagination: PaginationParams = Depends(get_pagination_params),
    username: Optional[str] = None,
    role: Optional[str] = None,
    is_active: Optional[bool] = None
):
    """获取用户列表（仅管理员）"""
    query = db.query(User).options(joinedload(User.department))
    
    if current_user.role == UserRole.SUPER_ADMIN:
        # 超级管理员可以查看所有用户
        pass
    else:
        # 部门管理员只能查看本部门用户（排除超级管理员）
        query = query.filter(
            User.department_id == current_user.department_id,
            User.role != UserRole.SUPER_ADMIN
        )
    
    if username:
        query = query.filter(User.username.contains(username))
    if role:
        query = query.filter(User.role == role)
    if is_active is not None:
        query = query.filter(User.is_active == is_active)
    
    # 获取总数
    total = query.count()
    
    # 分页查询
    users = query.order_by(User.created_at.desc()).offset(
        pagination.offset
    ).limit(pagination.page_size).all()
    
    total_pages = (total + pagination.page_size - 1) // pagination.page_size
    
    return PaginatedResponse(
        data=users,
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
        total_pages=total_pages
    )


@router.get("/{user_id}", response_model=ApiResponse[UserResponse])
async def get_user(
    user_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_admin_user)
):
    """获取用户详情（仅管理员）"""
    query = db.query(User).filter(User.id == user_id)
    if current_user.role != UserRole.SUPER_ADMIN:
        query = query.filter(User.department_id == current_user.department_id)
    user = query.first()
    
    if not user:
        raise HTTPException(status_code=404, detail="用户不存在")
    
    return ApiResponse(data=user)


@router.post("", response_model=ApiResponse[UserResponse])
async def create_user(
    user_create: UserCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_admin_user)
):
    """创建用户（仅管理员）"""
    if current_user.role == UserRole.SUPER_ADMIN:
        # 超级管理员可以创建任意部门的用户
        department_id = user_create.department_id or current_user.department_id
    else:
        # 部门管理员只能创建本部门的用户
        department_id = current_user.department_id
    
    user = await AuthService.create_user(
        db=db,
        username=user_create.username,
        password=user_create.password,
        real_name=user_create.real_name,
        email=user_create.email,
        department_id=department_id,
        role=user_create.role,
        created_by=current_user.id
    )
    
    return ApiResponse(data=user, message="用户创建成功")


@router.put("/{user_id}", response_model=ApiResponse[UserResponse])
async def update_user(
    user_id: int,
    user_update: UserUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_admin_user)
):
    """更新用户信息（仅管理员）"""
    query = db.query(User).filter(User.id == user_id)
    if current_user.role != UserRole.SUPER_ADMIN:
        query = query.filter(User.department_id == current_user.department_id)
    user = query.first()
    
    if not user:
        raise HTTPException(status_code=404, detail="用户不存在")
    
    # 超级管理员保护：禁止修改超级管理员账号信息
    if user.role == UserRole.SUPER_ADMIN:
        raise HTTPException(status_code=403, detail="⛔ 不能修改超级管理员账号信息")
    
    # 不允许修改自己的禁用状态
    if user.id == current_user.id and user_update.is_active is False:
        raise HTTPException(status_code=400, detail="不能禁用自己的账号")
    
    # 更新用户信息
    update_data = user_update.dict(exclude_unset=True)
    # 部门管理员不能修改用户所属部门
    if current_user.role != UserRole.SUPER_ADMIN and 'department_id' in update_data:
        if update_data['department_id'] != current_user.department_id:
            raise HTTPException(status_code=403, detail="⛔ 部门管理员只能管理本部门用户")
        del update_data['department_id']  # 无需更新，本身就是本部门
    for field, value in update_data.items():
        setattr(user, field, value)
    
    db.commit()
    db.refresh(user)
    
    return ApiResponse(data=user, message="用户信息更新成功")


@router.delete("/{user_id}", response_model=ApiResponse[None])
async def delete_user(
    user_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_admin_user)
):
    """删除用户（仅管理员）"""
    query = db.query(User).filter(User.id == user_id)
    if current_user.role != UserRole.SUPER_ADMIN:
        query = query.filter(User.department_id == current_user.department_id)
    user = query.first()
    
    if not user:
        raise HTTPException(status_code=404, detail="用户不存在")
    
    # 超级管理员保护：禁止删除超级管理员账号
    if user.role == UserRole.SUPER_ADMIN:
        raise HTTPException(status_code=403, detail="⛔ 不能删除超级管理员账号")
    
    # 不允许删除自己
    if user.id == current_user.id:
        raise HTTPException(status_code=400, detail="不能删除自己的账号")
    
    # 删除该用户的评论
    from app.models.comment import Comment
    db.query(Comment).filter(Comment.user_id == user.id).delete()
    
    # 将该用户的文档所有权转移给当前管理员
    from app.models.document import Document
    db.query(Document).filter(Document.created_by == user.id).update({"created_by": current_user.id})
    db.query(Document).filter(Document.updated_by == user.id).update({"updated_by": None})
    
    # 硬删除用户
    db.delete(user)
    db.commit()
    
    return ApiResponse(message="用户删除成功")


@router.put("/{user_id}/mute", response_model=ApiResponse[UserResponse])
async def toggle_mute_user(
    user_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_admin_user)
):
    """禁言/解禁用户（仅管理员）"""
    query = db.query(User).filter(User.id == user_id)
    if current_user.role != UserRole.SUPER_ADMIN:
        query = query.filter(User.department_id == current_user.department_id)
    user = query.first()
    
    if not user:
        raise HTTPException(status_code=404, detail="用户不存在")
    
    # 不允许禁言管理员
    from app.models.user import UserRole
    admin_roles = {UserRole.ADMIN.value, UserRole.SUPER_ADMIN.value}
    if user.role in admin_roles:
        raise HTTPException(status_code=400, detail="不能禁言管理员")
    
    # 切换禁言状态
    user.is_muted = not user.is_muted
    db.commit()
    db.refresh(user)
    
    action = "禁言" if user.is_muted else "解禁"
    return ApiResponse(data=user, message=f"用户{action}成功")


@router.put("/{user_id}/password", response_model=ApiResponse[None])
async def reset_password(
    user_id: int,
    password_data: PasswordResetRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_admin_user)
):
    """重置用户密码（仅管理员）"""
    query = db.query(User).filter(User.id == user_id)
    if current_user.role != UserRole.SUPER_ADMIN:
        query = query.filter(User.department_id == current_user.department_id)
    user = query.first()
    
    if not user:
        raise HTTPException(status_code=404, detail="用户不存在")
    
    # 超级管理员保护：禁止重置超级管理员密码
    if user.role == UserRole.SUPER_ADMIN:
        raise HTTPException(status_code=403, detail="⛔ 不能重置超级管理员密码")
    
    # 更新密码
    user.password_hash = get_password_hash(password_data.new_password)
    db.commit()
    
    return ApiResponse(message="密码重置成功")


@router.get("/department/list", response_model=ApiResponse[list])
async def get_department_users(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_admin_user)
):
    """获取本部门所有用户（仅管理员）"""
    query = db.query(User).filter(User.is_active == True)
    if current_user.role != UserRole.SUPER_ADMIN:
        query = query.filter(User.department_id == current_user.department_id)
    users = query.order_by(User.role, User.real_name).all()
    
    return ApiResponse(data=users)