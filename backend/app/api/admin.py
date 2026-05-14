"""
超级管理员 API - 仪表盘、部门管理、用户管理、审计日志
"""
import csv
import io
from datetime import datetime, timedelta
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import func
from typing import Optional

from app.models import get_db
from app.models.user import User, UserRole
from app.models.department import Department
from app.models.document import Document
from app.models.operation_log import OperationLog
from app.core.deps import get_current_super_admin, PaginationParams, get_pagination_params
from app.schemas.admin import (
    DepartmentCreate, DepartmentUpdate,
    AdminUserCreate, AdminUserUpdate, RoleChangeRequest, PasswordResetByAdmin,
    DashboardResponse, DashboardStats,
)
from app.schemas.common import ApiResponse, PaginatedResponse
from app.schemas.user import UserResponse
from app.core.security import get_password_hash

router = APIRouter(prefix="/api/admin", tags=["超级管理员"])


def _log_op(db, user, op_type, target, target_id=None, title="", details=None, request=None):
    """记录操作审计日志"""
    log = OperationLog(
        user_id=user.id,
        department_id=user.department_id,
        operation_type=op_type,
        operation_target=target,
        target_id=target_id,
        details={**(details or {}), "target_title": title},
        ip_address=request.client.host if request else None,
        user_agent=request.headers.get("user-agent", "")[:500] if request else None,
    )
    db.add(log)
    db.commit()


# ====== 仪表盘 ======

@router.get("/dashboard", response_model=ApiResponse[DashboardResponse])
async def get_dashboard(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_super_admin),
):
    """获取超级管理员仪表盘数据"""
    today_start = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)

    total_users = db.query(func.count(User.id)).scalar()
    total_documents = db.query(func.count(Document.id)).scalar()
    total_departments = db.query(func.count(Department.id)).scalar()
    active_users_today = (
        db.query(func.count(func.distinct(OperationLog.user_id)))
        .filter(OperationLog.created_at >= today_start)
        .scalar()
    ) or 0
    documents_today = (
        db.query(func.count(Document.id))
        .filter(Document.created_at >= today_start)
        .scalar()
    ) or 0
    operations_today = (
        db.query(func.count(OperationLog.id))
        .filter(OperationLog.created_at >= today_start)
        .scalar()
    ) or 0

    stats = DashboardStats(
        total_users=total_users,
        total_documents=total_documents,
        total_departments=total_departments,
        active_users_today=active_users_today,
        documents_today=documents_today,
        operations_today=operations_today,
    )

    # 最近20条操作日志
    recent_logs = (
        db.query(OperationLog)
        .options(joinedload(OperationLog.user), joinedload(OperationLog.department))
        .order_by(OperationLog.created_at.desc())
        .limit(20)
        .all()
    )
    recent_operations = []
    for lg in recent_logs:
        recent_operations.append({
            "id": lg.id,
            "user_id": lg.user_id,
            "user_name": lg.user.real_name if lg.user else "未知",
            "department_name": lg.department.name if lg.department else "未知",
            "operation_type": lg.operation_type,
            "operation_target": lg.operation_target,
            "target_id": lg.target_id,
            "target_title": (lg.details if isinstance(lg.details, dict) else {}).get("target_title", ""),
            "created_at": lg.created_at.isoformat() if lg.created_at else None,
        })

    # 部门统计
    dept_stats = (
        db.query(
            Department.id, Department.name,
            func.count(func.distinct(User.id)).label("uc"),
        )
        .outerjoin(User, User.department_id == Department.id)
        .group_by(Department.id)
        .all()
    )
    dept_doc_rows = (
        db.query(Document.department_id, func.count(Document.id).label("dc"))
        .group_by(Document.department_id)
        .all()
    )
    doc_map = {r.department_id: r.dc for r in dept_doc_rows}
    department_stats = [
        {"id": did, "name": dn, "user_count": uc, "document_count": doc_map.get(did, 0)}
        for did, dn, uc in dept_stats
    ]

    return ApiResponse(data=DashboardResponse(
        stats=stats,
        recent_operations=recent_operations,
        department_stats=department_stats,
    ))


# ====== 部门管理 ======

@router.get("/departments", response_model=ApiResponse[list])
async def list_departments(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_super_admin),
):
    """获取所有部门列表"""
    departments = db.query(Department).order_by(Department.id).all()
    uc_rows = db.query(User.department_id, func.count(User.id)).group_by(User.department_id).all()
    dc_rows = db.query(Document.department_id, func.count(Document.id)).group_by(Document.department_id).all()
    uc_map = dict(uc_rows)
    dc_map = dict(dc_rows)
    result = []
    for d in departments:
        result.append({
            "id": d.id, "name": d.name, "code": d.code,
            "admin_prefix": d.admin_prefix,
            "created_at": d.created_at.isoformat() if d.created_at else None,
            "user_count": uc_map.get(d.id, 0),
            "document_count": dc_map.get(d.id, 0),
        })
    return ApiResponse(data=result)


@router.post("/departments", response_model=ApiResponse[dict])
async def create_department(
    request: Request,
    dept_data: DepartmentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_super_admin),
):
    """创建部门"""
    existing = db.query(Department).filter(
        (Department.name == dept_data.name) | (Department.code == dept_data.code)
    ).first()
    if existing:
        raise HTTPException(status_code=400, detail="部门名称或代码已存在")
    dept = Department(name=dept_data.name, code=dept_data.code, admin_prefix=dept_data.admin_prefix)
    db.add(dept)
    db.commit()
    db.refresh(dept)
    _log_op(db, current_user, "create", "department", dept.id, dept.name, request=request)
    return ApiResponse(data={"id": dept.id, "name": dept.name}, message="部门创建成功")


@router.put("/departments/{dept_id}", response_model=ApiResponse[dict])
async def update_department(
    dept_id: int,
    dept_data: DepartmentUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_super_admin),
):
    """更新部门"""
    dept = db.query(Department).filter(Department.id == dept_id).first()
    if not dept:
        raise HTTPException(status_code=404, detail="部门不存在")
    update_data = dept_data.dict(exclude_unset=True)
    if "name" in update_data or "code" in update_data:
        name = update_data.get("name", dept.name)
        code = update_data.get("code", dept.code)
        ex = db.query(Department).filter(
            Department.id != dept_id,
            (Department.name == name) | (Department.code == code)
        ).first()
        if ex:
            raise HTTPException(status_code=400, detail="部门名称或代码已存在")
    for field, value in update_data.items():
        setattr(dept, field, value)
    db.commit()
    _log_op(db, current_user, "update", "department", dept.id, dept.name, request=request)
    return ApiResponse(data={"id": dept.id}, message="部门更新成功")


@router.delete("/departments/{dept_id}", response_model=ApiResponse[None])
async def delete_department(
    dept_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_super_admin),
):
    """删除部门"""
    dept = db.query(Department).filter(Department.id == dept_id).first()
    if not dept:
        raise HTTPException(status_code=404, detail="部门不存在")
    uc = db.query(func.count(User.id)).filter(User.department_id == dept_id).scalar()
    if uc > 0:
        raise HTTPException(status_code=400, detail=f"该部门下还有 {uc} 个用户，请先迁移或删除用户")
    dc = db.query(func.count(Document.id)).filter(Document.department_id == dept_id).scalar()
    if dc > 0:
        raise HTTPException(status_code=400, detail=f"该部门下还有 {dc} 个文档，请先迁移或删除文档")
    name = dept.name
    db.delete(dept)
    db.commit()
    _log_op(db, current_user, "delete", "department", dept_id, name, request=request)
    return ApiResponse(message="部门删除成功")


# ====== 用户管理（跨部门） ======

@router.get("/users", response_model=PaginatedResponse[UserResponse])
async def admin_list_users(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_super_admin),
    pagination: PaginationParams = Depends(get_pagination_params),
    username: Optional[str] = None,
    role: Optional[str] = None,
    department_id: Optional[int] = None,
    is_active: Optional[bool] = None,
):
    """获取所有用户列表（跨部门）"""
    query = db.query(User).options(joinedload(User.department))
    if username:
        query = query.filter(User.username.contains(username))
    if role:
        query = query.filter(User.role == role)
    if department_id:
        query = query.filter(User.department_id == department_id)
    if is_active is not None:
        query = query.filter(User.is_active == is_active)
    total = query.count()
    users = query.order_by(User.created_at.desc()).offset(pagination.offset).limit(pagination.page_size).all()
    tp = (total + pagination.page_size - 1) // pagination.page_size
    return PaginatedResponse(
        data=users, total=total,
        page=pagination.page, page_size=pagination.page_size, total_pages=tp,
    )


@router.post("/users", response_model=ApiResponse[UserResponse])
async def admin_create_user(
    user_data: AdminUserCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_super_admin),
):
    """创建用户"""
    if db.query(User).filter(User.username == user_data.username).first():
        raise HTTPException(status_code=400, detail="用户名已存在")
    if not db.query(Department).filter(Department.id == user_data.department_id).first():
        raise HTTPException(status_code=400, detail="指定的部门不存在")
    user = User(
        username=user_data.username,
        password_hash=get_password_hash(user_data.password),
        real_name=user_data.real_name,
        email=user_data.email or "",
        role=user_data.role or "user",
        department_id=user_data.department_id,
        is_active=True,
        created_by=current_user.id,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    _log_op(db, current_user, "create", "user", user.id, user.real_name,
            {"username": user.username, "role": user.role}, request)
    return ApiResponse(data=user, message="用户创建成功")


@router.put("/users/{user_id}", response_model=ApiResponse[UserResponse])
async def admin_update_user(
    user_id: int,
    user_data: AdminUserUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_super_admin),
):
    """更新用户信息"""
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="用户不存在")
    # 超级管理员保护：禁止通过编辑接口修改超级管理员
    if user.role == UserRole.SUPER_ADMIN and user.id != current_user.id:
        raise HTTPException(status_code=403, detail="⛔ 不能修改超级管理员账号信息")
    if user.id == current_user.id and user_data.is_active is False:
        raise HTTPException(status_code=400, detail="不能禁用自己的账号")
    ud = user_data.dict(exclude_unset=True)
    if "department_id" in ud:
        if not db.query(Department).filter(Department.id == ud["department_id"]).first():
            raise HTTPException(status_code=400, detail="指定的部门不存在")
    for field, value in ud.items():
        setattr(user, field, value)
    db.commit()
    db.refresh(user)
    _log_op(db, current_user, "update", "user", user.id, user.real_name, request=request)
    return ApiResponse(data=user, message="用户信息更新成功")


@router.delete("/users/{user_id}", response_model=ApiResponse[None])
async def admin_delete_user(
    user_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_super_admin),
):
    """删除用户"""
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="用户不存在")
    if user.id == current_user.id:
        raise HTTPException(status_code=400, detail="不能删除自己的账号")
    # 超级管理员保护：使用多种方式判断角色，确保不会被绕过
    user_role_str = user.role.value if hasattr(user.role, 'value') else str(user.role)
    print(f"[DEBUG] 删除用户检查: user_id={user.id}, username={user.username}, role={user.role}, role_type={type(user.role)}, role_str={user_role_str}")
    if user_role_str == "super_admin" or user.role == UserRole.SUPER_ADMIN or user.role == "super_admin":
        raise HTTPException(status_code=403, detail="⛔ 不能删除超级管理员账号")
    name = user.real_name
    db.delete(user)
    db.commit()
    _log_op(db, current_user, "delete", "user", user_id, name, request=request)
    return ApiResponse(message="用户删除成功")


@router.put("/users/{user_id}/role", response_model=ApiResponse[None])
async def admin_change_role(
    user_id: int,
    role_data: RoleChangeRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_super_admin),
):
    """变更用户角色"""
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="用户不存在")
    if user.id == current_user.id:
        raise HTTPException(status_code=400, detail="不能修改自己的角色")
    if user.role == UserRole.SUPER_ADMIN and role_data.role != UserRole.SUPER_ADMIN:
        raise HTTPException(status_code=400, detail="不能降级超级管理员角色")
    old_role = user.role
    user.role = role_data.role
    db.commit()
    _log_op(db, current_user, "change_role", "user", user.id, user.real_name,
            {"old_role": old_role, "new_role": role_data.role}, request)
    return ApiResponse(message=f"角色已变更为 {role_data.role}")


@router.put("/users/{user_id}/reset-password", response_model=ApiResponse[None])
async def admin_reset_password(
    user_id: int,
    password_data: PasswordResetByAdmin,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_super_admin),
):
    """直接重置用户密码"""
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="用户不存在")
    user.password_hash = get_password_hash(password_data.new_password)
    db.commit()
    _log_op(db, current_user, "reset_password", "user", user.id, user.real_name, request=request)
    return ApiResponse(message="密码重置成功")


@router.put("/users/{user_id}/toggle-active", response_model=ApiResponse[None])
async def admin_toggle_active(
    user_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_super_admin),
):
    """启用/禁用用户账号"""
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="用户不存在")
    if user.id == current_user.id:
        raise HTTPException(status_code=400, detail="不能禁用自己的账号")
    if user.role == UserRole.SUPER_ADMIN:
        raise HTTPException(status_code=400, detail="不能禁用超级管理员账号")
    user.is_active = not user.is_active
    db.commit()
    action = "启用" if user.is_active else "禁用"
    _log_op(db, current_user, f"{action}_account", "user", user.id, user.real_name, request=request)
    return ApiResponse(message=f"账号已{action}")


# ====== 审计日志 ======

@router.get("/audit-logs", response_model=PaginatedResponse)
async def list_audit_logs(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_super_admin),
    pagination: PaginationParams = Depends(get_pagination_params),
    user_id: Optional[int] = None,
    operation_type: Optional[str] = None,
    operation_target: Optional[str] = None,
    department_id: Optional[int] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
):
    """获取审计日志列表"""
    query = db.query(OperationLog).options(
        joinedload(OperationLog.user), joinedload(OperationLog.department)
    )
    if user_id:
        query = query.filter(OperationLog.user_id == user_id)
    if operation_type:
        query = query.filter(OperationLog.operation_type == operation_type)
    if operation_target:
        query = query.filter(OperationLog.operation_target == operation_target)
    if department_id:
        query = query.filter(OperationLog.department_id == department_id)
    if start_date:
        try:
            query = query.filter(OperationLog.created_at >= datetime.fromisoformat(start_date))
        except ValueError:
            pass
    if end_date:
        try:
            query = query.filter(OperationLog.created_at <= datetime.fromisoformat(end_date))
        except ValueError:
            pass
    if not start_date:
        query = query.filter(OperationLog.created_at >= datetime.now() - timedelta(days=30))

    total = query.count()
    logs = query.order_by(OperationLog.created_at.desc()).offset(pagination.offset).limit(pagination.page_size).all()
    tp = (total + pagination.page_size - 1) // pagination.page_size

    result = []
    for lg in logs:
        result.append({
            "id": lg.id,
            "user_id": lg.user_id,
            "user_name": lg.user.real_name if lg.user else "未知",
            "department_name": lg.department.name if lg.department else "未知",
            "operation_type": lg.operation_type,
            "operation_target": lg.operation_target,
            "target_id": lg.target_id,
            "target_title": (lg.details if isinstance(lg.details, dict) else {}).get("target_title", ""),
            "details": lg.details,
            "ip_address": lg.ip_address,
            "created_at": lg.created_at.isoformat() if lg.created_at else None,
        })
    return PaginatedResponse(
        data=result, total=total,
        page=pagination.page, page_size=pagination.page_size, total_pages=tp,
    )


@router.get("/audit-logs/export")
async def export_audit_logs(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_super_admin),
    user_id: Optional[int] = None,
    operation_type: Optional[str] = None,
    operation_target: Optional[str] = None,
    department_id: Optional[int] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
):
    """导出审计日志（CSV）"""
    query = db.query(OperationLog).options(
        joinedload(OperationLog.user), joinedload(OperationLog.department)
    )
    if user_id:
        query = query.filter(OperationLog.user_id == user_id)
    if operation_type:
        query = query.filter(OperationLog.operation_type == operation_type)
    if operation_target:
        query = query.filter(OperationLog.operation_target == operation_target)
    if department_id:
        query = query.filter(OperationLog.department_id == department_id)
    if start_date:
        try:
            query = query.filter(OperationLog.created_at >= datetime.fromisoformat(start_date))
        except ValueError:
            pass
    if end_date:
        try:
            query = query.filter(OperationLog.created_at <= datetime.fromisoformat(end_date))
        except ValueError:
            pass
    if not start_date:
        query = query.filter(OperationLog.created_at >= datetime.now() - timedelta(days=30))

    logs = query.order_by(OperationLog.created_at.desc()).limit(10000).all()

    output = io.StringIO()
    output.write('\ufeff')
    writer = csv.writer(output)
    writer.writerow(["ID", "用户", "部门", "操作类型", "操作目标", "目标ID", "目标标题", "IP地址", "时间"])
    for lg in logs:
        writer.writerow([
            lg.id,
            lg.user.real_name if lg.user else "未知",
            lg.department.name if lg.department else "未知",
            lg.operation_type,
            lg.operation_target,
            lg.target_id or "",
            (lg.details if isinstance(lg.details, dict) else {}).get("target_title", ""),
            lg.ip_address or "",
            lg.created_at.strftime("%Y-%m-%d %H:%M:%S") if lg.created_at else "",
        ])
    output.seek(0)
    filename = f"audit_logs_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


@router.get("/audit-logs/operation-types", response_model=ApiResponse[list])
async def get_operation_types(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_super_admin),
):
    """获取所有操作类型"""
    types = db.query(OperationLog.operation_type).distinct().all()
    return ApiResponse(data=[t[0] for t in types])


@router.get("/all-departments", response_model=ApiResponse[list])
async def get_all_departments_simple(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_super_admin),
):
    """获取所有部门的简略列表"""
    departments = db.query(Department).order_by(Department.id).all()
    return ApiResponse(data=[{"id": d.id, "name": d.name, "code": d.code} for d in departments])