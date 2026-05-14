"""
文档CRUD接口
"""
import io
from fastapi import APIRouter, Depends, Request, status, UploadFile, File, Form, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session, defer
from typing import Optional
from pathlib import Path
import uuid
from datetime import datetime, timedelta
from urllib.parse import quote
from app.models import get_db
from app.models.document import Document
from app.models.user import User, UserRole
from app.models.department import Department
from sqlalchemy.orm import joinedload
from app.core.deps import get_current_user, get_current_admin_user, get_current_super_admin, get_pagination_params, PaginationParams
from app.schemas.document import DocumentCreate, DocumentUpdate, DocumentResponse, DocumentUpload, DocumentContent, DocumentListItem
from app.schemas.common import ApiResponse, PaginatedResponse
from app.services.file_validator import SecureFileValidator
from app.services.content_storage import save_content, load_content, delete_content, cleanup_document_images, cleanup_document_pdfs, cleanup_orphaned_files, get_department_dir
from app.core.redis import redis_manager
from app.config import settings, REDO_KEY_SCHEMA, REDIS_TTL
from ._helpers import get_department_code, get_image_upload_dir, get_documents_upload_dir
from app.services.onlyoffice_service import get_document_file_path as get_oo_file_path, _get_onlyoffice_dir
from app.models.operation_log import OperationLog


def _log_document_action(db: Session, user: User, action: str, document, detail: str = ""):
    """记录文档操作审计日志"""
    try:
        # 确保 details 始终包含 target_title（与 onlyoffice_endpoint 保持一致）
        details_dict = {"target_title": document.title}
        if detail:
            details_dict["detail"] = detail

        log = OperationLog(
            user_id=user.id,
            department_id=user.department_id or 0,
            operation_type=action,
            operation_target="document",
            target_id=document.id,
            details=details_dict
        )
        db.add(log)
        db.commit()
    except Exception as e:
        print(f"[AuditLog] 记录失败: {e}")


def _check_is_onlyoffice(document_id: int, department_code: str, content) -> bool:
    """检查文档是否为 OnlyOffice 模式文档"""
    # 方法1：检查 content 标记
    if isinstance(content, dict):
        if content.get("format_version") == 3 or content.get("engine") == "onlyoffice":
            return True
    # 方法2：检查 OnlyOffice 文件是否存在于磁盘
    try:
        oo_path = get_oo_file_path(document_id, department_code)
        if oo_path.exists():
            return True
    except Exception:
        pass
    return False


def register_routes(router):
    """注册路由到主router"""
    @router.get("", response_model=PaginatedResponse[DocumentListItem])
    async def get_documents(
        db: Session = Depends(get_db),
        current_user: User = Depends(get_current_user),
        pagination: PaginationParams = Depends(get_pagination_params),
        status_filter: Optional[str] = None,
        search: Optional[str] = None
    ):
        """获取文档列表（所有用户可见所有文档，不查询content字段避免大数据传输和sort buffer溢出）"""
        query = db.query(Document).options(
            defer(Document.content),
            defer(Document.version_history),
            joinedload(Document.creator)
        )
        
        if status_filter:
            query = query.filter(Document.status == status_filter)
        
        if search:
            query = query.filter(Document.title.contains(search))
        
        total = query.count()
        
        documents = query.order_by(Document.updated_at.desc()).offset(
            pagination.offset
        ).limit(pagination.page_size).all()

        # 为每个文档注入锁定者名称
        result = []
        for doc in documents:
            doc_dict = {
                "id": doc.id,
                "title": doc.title,
                "description": doc.description,
                "file_type": doc.file_type,
                "file_path": doc.file_path,
                "thumbnail": doc.thumbnail,
                "department_id": doc.department_id,
                "version": doc.version,
                "created_by": doc.created_by,
                "creator_name": doc.creator.username if doc.creator else None,
                "updated_by": doc.updated_by,
                "view_count": doc.view_count,
                "comment_count": doc.comment_count,
                "has_view_password": bool(doc.view_password),
                "has_edit_password": bool(doc.edit_password),
                "status": doc.status,
                "locked_by": doc.locked_by,
                "locked_by_name": doc.lock_holder.username if doc.lock_holder else None,
                "locked_at": doc.locked_at,
                "created_at": doc.created_at,
                "updated_at": doc.updated_at,
            }
            result.append(doc_dict)
        
        total_pages = (total + pagination.page_size - 1) // pagination.page_size
        
        return PaginatedResponse(
            data=result,
            total=total,
            page=pagination.page,
            page_size=pagination.page_size,
            total_pages=total_pages
        )
    
    @router.get("/{doc_id}", response_model=ApiResponse[DocumentResponse])
    async def get_document(
        doc_id: int,
        db: Session = Depends(get_db),
        current_user: User = Depends(get_current_user)
    ):
        """获取文档详情（content从文件系统读取，避免数据库解析大JSON）"""
        document = db.query(Document).filter(Document.id == doc_id).first()
        
        if not document:
            raise HTTPException(status_code=404, detail="文档不存在")
        
        # 增加查看次数
        document.view_count += 1
        db.commit()
        
        # 审计日志：查看文档
        _log_document_action(db, current_user, "document_view", document)
        
        # 获取部门代码
        department_code = get_department_code(document.department_id, db)
        
        # 从文件系统读取content
        content = load_content(doc_id, department_code)
        # 构造响应，手动注入content
        doc_dict = {
            "id": document.id,
            "title": document.title,
            "description": document.description,
            "content": content,
            "file_path": document.file_path,
            "thumbnail": document.thumbnail,
            "department_id": document.department_id,
            "version": document.version,
            "created_by": document.created_by,
            "creator_name": document.creator.username if document.creator else None,
            "updated_by": document.updated_by,
            "view_count": document.view_count,
            "comment_count": document.comment_count,
            "has_view_password": bool(document.view_password),
            "has_edit_password": bool(document.edit_password),
            "password_setter_name": document.password_setter.username if document.password_setter else None,
            "password_set_at": document.password_set_at.isoformat() if document.password_set_at else None,
            "status": document.status,
            "created_at": document.created_at,
            "updated_at": document.updated_at,
            "locked_by": document.locked_by,
            "locked_by_name": document.lock_holder.username if document.lock_holder else None,
            "locked_at": document.locked_at.isoformat() if document.locked_at else None,
            "is_onlyoffice": _check_is_onlyoffice(document.id, department_code, content),
        }
        
        return ApiResponse(data=doc_dict)
    
    @router.post("", response_model=ApiResponse[DocumentResponse])
    async def create_document(
        doc_create: DocumentCreate,
        db: Session = Depends(get_db),
        current_user: User = Depends(get_current_admin_user)
    ):
        """创建文档（仅管理员，content存储到文件系统）"""
        # content可以是dict或JSON字符串
        import json as _json
        content_data = doc_create.content or {"version": "1.0", "slides": [{"elements": []}]}
        if isinstance(content_data, str):
            try:
                content_data = _json.loads(content_data)
            except _json.JSONDecodeError:
                content_data = {"raw": content_data}
        
        # 获取部门代码
        department_code = get_department_code(current_user.department_id, db)
        
        document = Document(
            title=doc_create.title,
            description=doc_create.description,
            content=None,  # 数据库不再存储content
            department_id=current_user.department_id,
            created_by=current_user.id,
            status="draft"
        )
        
        db.add(document)
        db.commit()
        db.refresh(document)
        
        # 将content写入文件系统
        save_content(document.id, content_data, department_code)
        
        # 审计日志：创建文档
        _log_document_action(db, current_user, "document_create", document)
        
        return ApiResponse(data=document, message="文档创建成功")
    
    @router.put("/{doc_id}", response_model=ApiResponse[DocumentResponse])
    async def update_document(
        doc_id: int,
        doc_update: DocumentUpdate,
        db: Session = Depends(get_db),
        current_user: User = Depends(get_current_admin_user)
    ):
        """更新文档（仅管理员）"""
        document = db.query(Document).filter(Document.id == doc_id).first()
        
        if not document:
            raise HTTPException(status_code=404, detail="文档不存在")
        
        # 获取部门代码
        department_code = get_department_code(document.department_id, db)
        
        # 保存版本历史（仅保存元数据，不保存content避免大数据膨胀）
        version_history = document.version_history or []
        new_version = document.version + 1
        
        version_data = {
            "version": new_version,
            "user_id": current_user.id,
            "created_at": datetime.now().isoformat()
        }
        
        version_history.append(version_data)
        
        # 保留最新10个版本
        if len(version_history) > settings.MAX_DOCUMENT_VERSIONS:
            version_history = version_history[-settings.MAX_DOCUMENT_VERSIONS:]
        
        # 更新文档
        update_data = doc_update.dict(exclude_unset=True)
        
        # content单独存储到文件系统
        content_to_save = None
        if "content" in update_data:
            content_to_save = update_data.pop("content")  # 从DB更新数据中移除
            import json as _json
            if isinstance(content_to_save, str):
                try:
                    content_to_save = _json.loads(content_to_save)
                except _json.JSONDecodeError:
                    content_to_save = {"raw": content_to_save}
            elif hasattr(content_to_save, 'dict'):
                content_to_save = content_to_save.dict()
            # 先清理孤立文件（对比新旧内容，删除不再引用的图片/PDF）
            cleanup_orphaned_files(doc_id, content_to_save, department_code)
            # 写入文件系统
            save_content(doc_id, content_to_save, department_code)
        
        for field, value in update_data.items():
            setattr(document, field, value)
        
        document.version = new_version
        document.version_history = version_history
        document.updated_by = current_user.id
        
        db.commit()
        db.refresh(document)
        
        # 审计日志：编辑文档
        _log_document_action(db, current_user, "document_edit", document, f"版本v{new_version}")
        
        # 清除缓存
        cache_key = REDO_KEY_SCHEMA['document'].format(doc_id=document.id)
        await redis_manager.delete(cache_key)
        
        return ApiResponse(data=document, message="文档更新成功")
    
    @router.delete("/{doc_id}", response_model=ApiResponse[None])
    async def delete_document(
        doc_id: int,
        request: Request,
        db: Session = Depends(get_db),
        current_user: User = Depends(get_current_admin_user)
    ):
        """删除文档（仅管理员）
        
        带锁文档的删除规则：
        - 超级管理员（super_admin）：可直接删除
        - 锁已过期：任何管理员可删除
        - 其他管理员：需提供编辑密码（edit_password 参数）
        """
        document = db.query(Document).filter(Document.id == doc_id).first()
        
        if not document:
            raise HTTPException(status_code=404, detail="文档不存在")
        
        # 检查文档是否被锁定（且锁未过期）
        is_locked = document.locked_by is not None and not _is_lock_expired(document)
        
        if is_locked and current_user.role != UserRole.SUPER_ADMIN.value:
            # 非超级管理员删除带锁文档 → 需要验证编辑密码
            body = {}
            try:
                body = await request.json()
            except Exception:
                pass
            
            edit_password = body.get("edit_password", "") if isinstance(body, dict) else ""
            
            if not edit_password:
                raise HTTPException(
                    status_code=423,
                    detail=f"文档正在被 {document.lock_holder.username if document.lock_holder else '未知用户'} 编辑，删除需要输入编辑密码"
                )
            
            # 验证编辑密码
            import hashlib
            hashed = hashlib.sha256(edit_password.encode()).hexdigest()
            if not document.edit_password or hashed != document.edit_password:
                raise HTTPException(status_code=403, detail="编辑密码错误，无法删除")
        
        # 获取部门代码
        department_code = get_department_code(document.department_id, db)
        
        # 清除编辑锁（如果有的话，允许删除）
        document.locked_by = None
        document.locked_session = None
        document.locked_at = None
        
        # 先删除关联数据（避免外键约束问题）
        from sqlalchemy import text
        db.execute(text("SET FOREIGN_KEY_CHECKS=0"))
        db.execute(text("DELETE FROM comments WHERE document_id = :did"), {"did": doc_id})
        db.execute(text("DELETE FROM linked_files WHERE document_id = :did"), {"did": doc_id})
        db.execute(text("SET FOREIGN_KEY_CHECKS=1"))
        
        # 删除关联的文件
        if document.file_path:
            file_path = Path(settings.UPLOAD_DIR) / document.file_path
            if file_path.exists():
                file_path.unlink()
        
        # 先清理文档中引用的图片资源
        cleanup_document_images(doc_id, department_code)
        
        # 清理文档中引用的PDF文件资源
        cleanup_document_pdfs(doc_id, department_code)
        
        # 删除内容文件
        delete_content(doc_id, department_code)
        
        # 清理 OnlyOffice 文件目录（原始文件 + 历史版本 + key文件）
        try:
            if department_code:
                oo_doc_dir = _get_onlyoffice_dir() / f"{department_code}data" / f"doc_{doc_id}"
            else:
                oo_doc_dir = _get_onlyoffice_dir() / f"doc_{doc_id}"
            if oo_doc_dir.exists():
                import shutil
                shutil.rmtree(str(oo_doc_dir), ignore_errors=True)
                print(f"[Delete] 已清理 OnlyOffice 目录: {oo_doc_dir}")
        except Exception as e:
            print(f"[Delete] 清理 OnlyOffice 目录失败（不影响删除）: {e}")
        
        # 审计日志：删除文档（在删除前记录，因为删除后document对象失效）
        _log_document_action(db, current_user, "document_delete", document)
        
        db.delete(document)
        db.commit()
        
        # 清除缓存
        cache_key = REDO_KEY_SCHEMA['document'].format(doc_id=doc_id)
        await redis_manager.delete(cache_key)
        
        return ApiResponse(message="文档删除成功")
    
    # ─── 文档密码管理 ───
    
    @router.post("/{doc_id}/set-password", response_model=ApiResponse[None])
    async def set_document_password(
        doc_id: int,
        request: Request,
        db: Session = Depends(get_db),
        current_user: User = Depends(get_current_admin_user)
    ):
        """设置/修改/清除文档密码（仅管理员）
        
        安全规则：
        - 首次设置密码：直接设置，无需验证
        - 修改已有密码：必须验证旧密码
        - 清除密码：clear_view / clear_edit / force_clear 仅超级管理员可用
        - 空提交（无任何操作）：直接拒绝
        - 查看密码和编辑密码完全独立管理
        """
        body = await request.json()
        view_password = body.get("view_password", "") or ""
        edit_password = body.get("edit_password", "") or ""
        old_view_password = body.get("old_view_password", "") or ""
        old_edit_password = body.get("old_edit_password", "") or ""
        force_clear = body.get("force_clear", False)
        clear_view = body.get("clear_view", False)
        clear_edit = body.get("clear_edit", False)
        
        document = db.query(Document).filter(Document.id == doc_id).first()
        
        if not document:
            raise HTTPException(status_code=404, detail="文档不存在")
        
        import hashlib
        from datetime import datetime as dt
        
        # ─── 判断是否有实际操作 ───
        has_action = bool(view_password) or bool(edit_password) or force_clear or clear_view or clear_edit
        if not has_action:
            raise HTTPException(status_code=400, detail="未指定任何密码操作，请输入新密码或选择清除操作")
        
        # ─── 清除操作：仅超级管理员 ───
        if force_clear or clear_view or clear_edit:
            if current_user.role != UserRole.SUPER_ADMIN.value:
                raise HTTPException(status_code=403, detail="清除密码需要系统管理员权限")
        
        # ─── 处理查看密码（独立） ───
        if clear_view:
            document.view_password = None
        elif view_password:
            if document.view_password:
                if not old_view_password:
                    raise HTTPException(status_code=403, detail="修改查看密码需要输入原查看密码")
                old_hashed = hashlib.sha256(old_view_password.encode()).hexdigest()
                if old_hashed != document.view_password:
                    raise HTTPException(status_code=403, detail="原查看密码错误")
            document.view_password = hashlib.sha256(view_password.encode()).hexdigest()
            document.password_set_by = current_user.id
            document.password_set_at = dt.now()
        
        # ─── 处理编辑密码（独立） ───
        if clear_edit:
            document.edit_password = None
        elif edit_password:
            if document.edit_password:
                if not old_edit_password:
                    raise HTTPException(status_code=403, detail="修改编辑密码需要输入原编辑密码")
                old_hashed = hashlib.sha256(old_edit_password.encode()).hexdigest()
                if old_hashed != document.edit_password:
                    raise HTTPException(status_code=403, detail="原编辑密码错误")
            document.edit_password = hashlib.sha256(edit_password.encode()).hexdigest()
            document.password_set_by = current_user.id
            document.password_set_at = dt.now()
        
        # ─── 所有密码都清除了，清除设置者信息 ───
        if not document.view_password and not document.edit_password:
            document.password_set_by = None
            document.password_set_at = None
        
        # ─── force_clear 兼容旧逻辑：同时清除两个密码 ───
        if force_clear:
            document.view_password = None
            document.edit_password = None
            document.password_set_by = None
            document.password_set_at = None
        
        # ─── 审计日志：记录密码操作 ───
        if force_clear:
            _log_document_action(db, current_user, "document_unlock_all", document, "强制清除所有密码")
        else:
            if clear_view:
                _log_document_action(db, current_user, "document_unlock_view", document, "取消查看密码")
            elif view_password:
                _log_document_action(db, current_user, "document_lock_view", document, "设置查看密码")
            if clear_edit:
                _log_document_action(db, current_user, "document_unlock_edit", document, "取消编辑密码")
            elif edit_password:
                _log_document_action(db, current_user, "document_lock_edit", document, "设置编辑密码")
        
        db.commit()
        return ApiResponse(message="密码设置成功")
    
    @router.post("/{doc_id}/verify-password", response_model=ApiResponse[dict])
    async def verify_document_password(
        doc_id: int,
        request: Request,
        db: Session = Depends(get_db),
        current_user: User = Depends(get_current_user)
    ):
        """验证文档密码（所有用户均需验证，包括管理员）"""
        body = await request.json()
        password = body.get("password", "")
        password_type = body.get("type", "view")  # "view" or "edit"
        
        document = db.query(Document).filter(Document.id == doc_id).first()
        
        if not document:
            raise HTTPException(status_code=404, detail="文档不存在")
        
        import hashlib
        hashed = hashlib.sha256(password.encode()).hexdigest()
        
        if password_type == "edit":
            if not document.edit_password:
                return ApiResponse(data={"verified": True}, message="无编辑密码")
            verified = hashed == document.edit_password
        else:
            if not document.view_password:
                return ApiResponse(data={"verified": True}, message="无查看密码")
            verified = hashed == document.view_password
        
        if not verified:
            raise HTTPException(status_code=403, detail="密码错误")
        
        return ApiResponse(data={"verified": True}, message="密码验证通过")
    
    # ─── 编辑锁管理 ───

    # 锁超时时间：超过此时间未续锁，视为已过期（秒）
    LOCK_TIMEOUT_SECONDS = 1800  # 30分钟（续锁间隔60秒，容忍丢失多次续锁）

    def _is_lock_expired(document):
        """检查编辑锁是否已过期"""
        if document.locked_at is None:
            return True
        lock_age = (datetime.now() - document.locked_at).total_seconds()
        return lock_age > LOCK_TIMEOUT_SECONDS

    @router.post("/{doc_id}/lock", response_model=ApiResponse[dict])
    async def lock_document(
        doc_id: int,
        request: Request,
        db: Session = Depends(get_db),
        current_user: User = Depends(get_current_admin_user)
    ):
        """锁定文档（获取编辑锁）。支持 session_id 区分同一用户不同标签页。
        锁超过 3 分钟未续签自动过期，防止浏览器崩溃/关闭后锁不释放。"""
        body = await request.json() if request.headers.get("content-type", "").startswith("application/json") else {}
        session_id = body.get("session_id", "") if isinstance(body, dict) else ""
        
        document = db.query(Document).filter(Document.id == doc_id).first()
        
        if not document:
            raise HTTPException(status_code=404, detail="文档不存在")
        
        # 已被自己锁定 → 检查 session
        if document.locked_by == current_user.id:
            # 即使是自己，也检查是否过期（理论上不会，因为续锁在运行）
            if _is_lock_expired(document):
                # 过期了，重新加锁
                document.locked_by = current_user.id
                document.locked_session = session_id or None
                document.locked_at = datetime.now()
                db.commit()
                return ApiResponse(data={"locked": True, "locked_by_me": True}, message="已重新获取编辑锁")
            if document.locked_session and session_id and document.locked_session != session_id:
                # 同一用户不同标签页 → 拒绝
                raise HTTPException(
                    status_code=409,
                    detail=f"文档正在被你自己在另一个标签页编辑"
                )
            # 同一 session → 刷新锁时间
            document.locked_at = datetime.now()
            if session_id:
                document.locked_session = session_id
            db.commit()
            return ApiResponse(data={"locked": True, "locked_by_me": True}, message="编辑锁已刷新")
        
        # 被他人锁定 → 检查是否过期
        if document.locked_by is not None:
            if _is_lock_expired(document):
                # 锁已过期，自动释放后重新加锁
                document.locked_by = None
                document.locked_session = None
                document.locked_at = None
                # 继续往下加锁
            else:
                locker = db.query(User).filter(User.id == document.locked_by).first()
                raise HTTPException(
                    status_code=409,
                    detail=f"文档正在被 {locker.real_name if locker else '未知用户'} 编辑"
                )
        
        # 加锁
        document.locked_by = current_user.id
        document.locked_session = session_id or None
        document.locked_at = datetime.now()
        db.commit()
        # 审计日志：锁定文档
        _log_document_action(db, current_user, "document_lock", document)
        return ApiResponse(data={"locked": True, "locked_by_me": True}, message="已获取编辑锁")
    
    @router.delete("/{doc_id}/lock", response_model=ApiResponse[dict])
    async def unlock_document(
        doc_id: int,
        request: Request,
        db: Session = Depends(get_db),
        current_user: User = Depends(get_current_admin_user)
    ):
        """释放编辑锁。只有锁持有者本人可以释放。"""
        body = await request.json() if request.headers.get("content-type", "").startswith("application/json") else {}
        session_id = body.get("session_id", "") if isinstance(body, dict) else ""
        
        document = db.query(Document).filter(Document.id == doc_id).first()
        
        if not document:
            raise HTTPException(status_code=404, detail="文档不存在")
        
        if document.locked_by is None:
            return ApiResponse(data={"unlocked": True}, message="文档未被锁定")
        
        if document.locked_by != current_user.id:
            locker = db.query(User).filter(User.id == document.locked_by).first()
            raise HTTPException(
                status_code=403,
                detail=f"只能由锁持有者 {locker.real_name if locker else '未知用户'} 释放编辑锁"
            )
        
        document.locked_by = None
        document.locked_session = None
        document.locked_at = None
        db.commit()
        # 审计日志：解锁文档
        _log_document_action(db, current_user, "document_unlock", document)
        return ApiResponse(data={"unlocked": True}, message="编辑锁已释放")

    @router.post("/{doc_id}/release-lock", response_model=ApiResponse[dict])
    async def release_lock_beacon(
        doc_id: int,
        request: Request,
        db: Session = Depends(get_db),
        current_user: User = Depends(get_current_user)
    ):
        """释放编辑锁（兼容 sendBeacon，所有登录用户可调用）。
        用于浏览器关闭/标签页关闭时通过 navigator.sendBeacon 释放锁。
        只释放自己持有的锁，安全的。"""
        body = await request.json() if request.headers.get("content-type", "").startswith("application/json") else {}
        session_id = body.get("session_id", "") if isinstance(body, dict) else ""
        
        document = db.query(Document).filter(Document.id == doc_id).first()
        
        if not document:
            return ApiResponse(data={"unlocked": False}, message="文档不存在")
        
        if document.locked_by is None:
            return ApiResponse(data={"unlocked": True}, message="文档未被锁定")
        
        # 只释放自己持有的锁
        if document.locked_by != current_user.id:
            return ApiResponse(data={"unlocked": False}, message="非锁持有者")
        
        # 如果有 session_id，只释放匹配的 session（防止关闭一个标签页影响另一个）
        if session_id and document.locked_session and document.locked_session != session_id:
            return ApiResponse(data={"unlocked": False}, message="session不匹配")
        
        document.locked_by = None
        document.locked_session = None
        document.locked_at = None
        db.commit()
        return ApiResponse(data={"unlocked": True}, message="编辑锁已释放")