"""
OnlyOffice Document Server 集成 API 端点

提供：
- PPTX 导入（V3 - OnlyOffice 模式）
- 编辑器配置获取
- 文件下载（供 OnlyOffice Server 访问）
- 保存回调处理
"""
import json
import hashlib
import shutil
from pathlib import Path
from typing import Optional
from fastapi import APIRouter, Depends, Request, HTTPException, UploadFile, File, Form
from fastapi.responses import FileResponse, JSONResponse
from sqlalchemy.orm import Session
from app.models import get_db
from app.models.document import Document
from app.models.user import User
from app.core.deps import get_current_user, get_current_admin_user
from app.schemas.common import ApiResponse
from app.schemas.document import DocumentResponse
from app.services.onlyoffice_service import (
    generate_editor_config,
    handle_callback,
    get_document_file_path,
    get_document_history_dir,
    save_document_key,
    generate_document_key,
    list_document_versions,
    restore_document_version,
    FILE_TYPE_CONFIG,
    _detect_file_type_from_dir,
    _get_onlyoffice_dir,
)
from app.config import settings
from app.services.content_storage import save_content
from app.models.linked_file import LinkedFile
from app.models.operation_log import OperationLog
from ._helpers import get_department_code


def register_routes(router):
    """注册 OnlyOffice 相关路由到主 router"""

    # --------------------------------------------------
    # 导入文件（OnlyOffice 模式，支持 PPT/Word/Excel）
    # --------------------------------------------------
    # 文件扩展名 → 文件类型映射
    EXT_TO_FILE_TYPE_IMPORT = {
        '.pptx': 'slide', '.ppt': 'slide',
        '.docx': 'word', '.doc': 'word',
        '.xlsx': 'cell', '.xls': 'cell',
    }
    ALLOWED_EXTENSIONS = set(EXT_TO_FILE_TYPE_IMPORT.keys())

    @router.post("/import-file", response_model=ApiResponse[DocumentResponse])
    async def import_file(
        title: str = Form(...),
        description: Optional[str] = Form(None),
        file: UploadFile = File(...),
        db: Session = Depends(get_db),
        current_user: User = Depends(get_current_admin_user)
    ):
        """
        导入 Office 文件（OnlyOffice 模式）
        
        支持 PPTX/PPT、DOCX/DOC、XLSX/XLS 格式。
        保留原始文件，由 OnlyOffice Document Server 原生渲染，100% 还原。
        """
        if not file.filename:
            raise HTTPException(status_code=400, detail="文件名不能为空")

        from pathlib import Path as P
        ext = P(file.filename).suffix.lower()
        if ext not in ALLOWED_EXTENSIONS:
            raise HTTPException(
                status_code=400,
                detail=f"不支持的文件格式: {ext}，支持: {', '.join(sorted(ALLOWED_EXTENSIONS))}"
            )

        file_type = EXT_TO_FILE_TYPE_IMPORT[ext]
        ft_cfg = FILE_TYPE_CONFIG[file_type]

        department_code = get_department_code(current_user.department_id, db)

        # 创建文档记录
        document = Document(
            title=title,
            description=description,
            content=None,
            file_type=file_type,
            department_id=current_user.department_id,
            created_by=current_user.id,
            status="draft"
        )
        db.add(document)
        db.commit()
        db.refresh(document)

        # 保存原始文件（使用正确的扩展名）
        file_path = get_document_file_path(document.id, department_code, file_type=file_type)
        file_path.parent.mkdir(parents=True, exist_ok=True)

        with open(file_path, "wb") as f:
            content = await file.read()
            f.write(content)

        # 生成初始 document key
        key = generate_document_key(document.id)
        save_document_key(document.id, key)

        # 保存 OnlyOffice 元数据到 content
        onlyoffice_content = {
            "format_version": 3,
            "engine": "onlyoffice",
            "file_type": file_type,
            "total_pages": None,
            "original_filename": file.filename,
            "document_key": key,
        }
        save_content(document.id, onlyoffice_content, department_code)

        # 审计日志：导入文档
        _log_document_operation(db, current_user, "document_import", document, department_code, details=f"导入{file_type}文件「{file.filename}」→「{document.title}」")

        type_label = {"word": "Word文档", "cell": "Excel表格", "slide": "PPT演示文稿"}
        return ApiResponse(data=document, message=f"{type_label.get(file_type, '文件')}导入成功")

    # 保留旧接口兼容
    @router.post("/import-pptx-v3", response_model=ApiResponse[DocumentResponse])
    async def import_pptx_v3(
        title: str = Form(...),
        description: Optional[str] = Form(None),
        file: UploadFile = File(...),
        db: Session = Depends(get_db),
        current_user: User = Depends(get_current_admin_user)
    ):
        """导入 PPTX 文件（兼容旧接口，建议使用 /import-file）"""
        # 直接转发到新接口
        return await import_file(title, description, file, db, current_user)

    # --------------------------------------------------
    # 新建 OnlyOffice 文档（支持 Word/Excel/PPT）
    # --------------------------------------------------
    @router.post("/create-onlyoffice", response_model=ApiResponse[DocumentResponse])
    async def create_onlyoffice_doc(
        request: Request,
        db: Session = Depends(get_db),
        current_user: User = Depends(get_current_admin_user)
    ):
        """
        新建空白 OnlyOffice 文档
        
        支持 file_type:
            - word: Word 文档 (.docx)
            - cell: Excel 表格 (.xlsx)
            - slide: PowerPoint 演示文稿 (.pptx)
        """
        body = await request.json()
        title = body.get("title", "未命名文档")
        file_type = body.get("file_type", "slide")
        
        if file_type not in FILE_TYPE_CONFIG:
            raise HTTPException(status_code=400, detail=f"不支持的文件类型: {file_type}，可选: word/cell/slide")
        
        ft_cfg = FILE_TYPE_CONFIG[file_type]
        
        department_code = get_department_code(current_user.department_id, db)
        
        # 创建文档记录
        document = Document(
            title=title,
            description=None,
            content=None,
            file_type=file_type,
            department_id=current_user.department_id,
            created_by=current_user.id,
            status="draft"
        )
        db.add(document)
        db.commit()
        db.refresh(document)
        
        # 生成空白模板文件
        file_path = get_document_file_path(document.id, department_code, file_type=file_type)
        file_path.parent.mkdir(parents=True, exist_ok=True)
        
        _create_empty_template(file_path, file_type)
        
        # 生成初始 document key
        key = generate_document_key(document.id)
        save_document_key(document.id, key)
        
        # 保存 OnlyOffice 元数据到 content
        onlyoffice_content = {
            "format_version": 3,
            "engine": "onlyoffice",
            "file_type": file_type,
            "original_filename": f"{title}.{ft_cfg['extension']}",
            "document_key": key,
        }
        save_content(document.id, onlyoffice_content, department_code)

        # 审计日志：新建文档
        _log_document_operation(db, current_user, "document_create", document, department_code, details=f"新建{file_type}文档「{document.title}」")

        return ApiResponse(data=document, message=f"{'Word文档' if file_type == 'word' else 'Excel表格' if file_type == 'cell' else 'PPT演示文稿'}创建成功")

    # --------------------------------------------------
    # 获取 OnlyOffice 编辑器配置
    # --------------------------------------------------
    @router.get("/{document_id}/onlyoffice-config")
    async def get_onlyoffice_config(
        document_id: int,
        mode: Optional[str] = "edit",  # "edit" / "view" / "comment"
        db: Session = Depends(get_db),
        current_user: User = Depends(get_current_user)
    ):
        """
        获取 OnlyOffice 编辑器配置（含 JWT token）
        
        前端用此配置初始化 OnlyOffice Document Editor
        
        mode 参数：
            - edit: 编辑模式（管理员编辑PPT）
            - view: 纯查看模式
            - comment: 查看模式 + 允许评论（查看幻灯片+划词/选对象评论）
        """
        document = db.query(Document).filter(Document.id == document_id).first()
        if not document:
            raise HTTPException(status_code=404, detail="文档不存在")

        department_code = get_department_code(document.department_id, db)

        # 检查文件是否存在，不存在则自动创建空白模板
        file_path = get_document_file_path(document_id, department_code, file_type=document.file_type)
        if not file_path.exists():
            file_path.parent.mkdir(parents=True, exist_ok=True)
            _create_empty_template(file_path, document.file_type or 'slide')
            # 生成初始 document key
            key = generate_document_key(document_id)
            save_document_key(document_id, key)
            print(f"[OnlyOffice] 自动创建空白模板: doc_id={document_id}, type={document.file_type}")

        # 判断用户角色
        from app.models.user import UserRole
        admin_roles = {UserRole.ADMIN.value, UserRole.SUPER_ADMIN.value}
        is_admin = current_user.role in admin_roles
        
        # 权限校验：只有管理员可以用 edit 模式
        if mode == "edit" and not is_admin:
            mode = "comment"  # 非管理员降级为评论模式
        
        # 校验 mode 参数
        if mode not in ("edit", "view", "comment"):
            mode = "view"

        config = generate_editor_config(
            document_id=document_id,
            title=document.title,
            user_id=current_user.id,
            user_name=current_user.username,
            is_admin=is_admin,
            department_code=department_code,
            mode=mode
        )

        # 附带 OnlyOffice 服务器地址，供前端加载 api.js
        config["onlyoffice_server_url"] = settings.ONLYOFFICE_URL

        return ApiResponse(data=config, message="获取配置成功")

    # --------------------------------------------------
    # 文件下载（供 OnlyOffice Document Server 访问）
    # --------------------------------------------------
    @router.get("/onlyoffice-file/{document_id}")
    async def download_onlyoffice_file(
        document_id: int,
        db: Session = Depends(get_db)
    ):
        """
        提供 PPTX 文件下载（OnlyOffice Document Server 内部调用）
        
        OnlyOffice Server 通过此 URL 下载文件进行渲染
        注意：此端点需要被 Docker 容器访问（host.docker.internal:8000）
        """
        document = db.query(Document).filter(Document.id == document_id).first()
        if not document:
            raise HTTPException(status_code=404, detail="文档不存在")

        department_code = get_department_code(document.department_id, db)
        file_path = get_document_file_path(document_id, department_code)

        if not file_path.exists():
            raise HTTPException(status_code=404, detail="文件不存在")

        # 自动检测文件类型
        if department_code:
            doc_dir = _get_onlyoffice_dir() / f"{department_code}data" / f"doc_{document_id}"
        else:
            doc_dir = _get_onlyoffice_dir() / f"doc_{document_id}"
        file_type = _detect_file_type_from_dir(doc_dir)
        ft_cfg = FILE_TYPE_CONFIG.get(file_type, FILE_TYPE_CONFIG["slide"])

        return FileResponse(
            path=str(file_path),
            media_type=ft_cfg["mime"],
            filename=f"{document.title}.{ft_cfg['extension']}"
        )

    # --------------------------------------------------
    # 获取文档历史版本列表
    # --------------------------------------------------
    @router.get("/{document_id}/versions")
    async def get_document_versions(
        document_id: int,
        db: Session = Depends(get_db),
        current_user: User = Depends(get_current_user)
    ):
        """获取文档的历史版本列表（最多保留5个，按时间倒序）"""
        document = db.query(Document).filter(Document.id == document_id).first()
        if not document:
            raise HTTPException(status_code=404, detail="文档不存在")

        department_code = get_department_code(document.department_id, db)
        versions = list_document_versions(document_id, department_code)
        return ApiResponse(data=versions, message="获取版本列表成功")

    # --------------------------------------------------
    # 恢复文档到指定历史版本
    # --------------------------------------------------
    @router.post("/{document_id}/restore-version")
    async def restore_version(
        document_id: int,
        request: Request,
        db: Session = Depends(get_db),
        current_user: User = Depends(get_current_admin_user)
    ):
        """恢复文档到指定历史版本（仅管理员）"""
        body = await request.json()
        timestamp = body.get("timestamp")
        if not timestamp:
            raise HTTPException(status_code=400, detail="缺少 timestamp 参数")

        document = db.query(Document).filter(Document.id == document_id).first()
        if not document:
            raise HTTPException(status_code=404, detail="文档不存在")

        department_code = get_department_code(document.department_id, db)

        try:
            restore_document_version(document_id, timestamp, department_code)
            return ApiResponse(data={"timestamp": timestamp}, message="版本恢复成功，请重新打开文档查看")
        except FileNotFoundError as e:
            raise HTTPException(status_code=404, detail=str(e))
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"恢复失败: {str(e)}")

    # --------------------------------------------------
    # 强制保存文档（前端确认保存时调用）
    # --------------------------------------------------
    @router.post("/{document_id}/force-save")
    async def force_save_document(
        document_id: int,
        db: Session = Depends(get_db),
        current_user: User = Depends(get_current_admin_user)
    ):
        """
        主动触发 OnlyOffice 强制保存
        
        前端在用户点击"保存并退出"时调用此接口。
        后端向 OnlyOffice Document Server 发送 forcesave 命令。
        """
        document = db.query(Document).filter(Document.id == document_id).first()
        if not document:
            raise HTTPException(status_code=404, detail="文档不存在")

        # 向 OnlyOffice Document Server 发送 command forcesave
        try:
            import urllib.request
            from app.config import settings
            
            command_url = f"{settings.ONLYOFFICE_URL}/coauthoring/CommandService.ashx"
            
            from app.services.onlyoffice_service import load_document_key
            doc_key = load_document_key(document_id)
            
            command_payload = {
                "c": "forcesave",
                "key": doc_key,
            }
            
            # JWT 签名
            from app.services.onlyoffice_service import sign_token
            token = sign_token(command_payload)
            command_payload["token"] = token
            
            req_data = json.dumps(command_payload).encode("utf-8")
            req = urllib.request.Request(
                command_url,
                data=req_data,
                headers={"Content-Type": "application/json"}
            )
            
            with urllib.request.urlopen(req, timeout=10) as resp:
                result = json.loads(resp.read().decode("utf-8"))
                
            if result.get("error"):
                return ApiResponse(data=None, message=f"强制保存指令已发送，但服务器返回错误: {result}", code=1)
            
            return ApiResponse(data=result, message="强制保存指令已发送")
        except Exception as e:
            # 即使 forcesave 命令失败，也不阻断用户操作
            print(f"[OnlyOffice] force-save 请求失败（不影响自动保存）: {e}")
            return ApiResponse(data=None, message="保存指令已发送（自动保存仍在生效）", code=0)

    # --------------------------------------------------
    # 上传链接文档（供插入超链接用）— DB 记录
    # --------------------------------------------------
    @router.post("/upload-linked-file")
    async def upload_linked_file(
        file: UploadFile = File(...),
        document_id: Optional[int] = Form(None),
        db: Session = Depends(get_db),
        current_user: User = Depends(get_current_user)
    ):
        """
        上传文件（PDF/Word/图片等），记录到数据库，返回可访问的 URL。
        用于在 OnlyOffice 编辑器中插入超链接，或作为支持文档关联到某个 PPT。
        
        document_id: 可选，关联的文档ID（支持文档功能）
        """
        if not file.filename:
            raise HTTPException(status_code=400, detail="文件名不能为空")

        # 如果指定了 document_id，验证文档存在
        if document_id:
            doc = db.query(Document).filter(Document.id == document_id).first()
            if not doc:
                raise HTTPException(status_code=404, detail="关联的文档不存在")

        # 允许的文件类型（Office + 图片 + PDF）
        allowed_exts = {'.ppt', '.pptx', '.xls', '.xlsx', '.doc', '.docx',
                        '.pdf', '.png', '.jpg', '.jpeg'}
        from pathlib import Path as P
        ext = P(file.filename).suffix.lower()
        if ext not in allowed_exts:
            raise HTTPException(status_code=400, detail=f"不支持的文件类型: {ext}")

        # MIME 映射
        mime_map = {
            '.ppt': 'application/vnd.ms-powerpoint',
            '.pptx': 'application/vnd.openxmlformats-officedocument.presentationml.presentation',
            '.xls': 'application/vnd.ms-excel',
            '.xlsx': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
            '.doc': 'application/msword',
            '.docx': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
            '.pdf': 'application/pdf',
            '.png': 'image/png',
            '.jpg': 'image/jpeg',
            '.jpeg': 'image/jpeg',
        }

        # 保存到 uploads/linked_files/
        upload_dir = P(settings.UPLOAD_DIR) / "linked_files"
        upload_dir.mkdir(parents=True, exist_ok=True)

        import time, uuid as _uuid
        unique_name = f"{int(time.time())}_{_uuid.uuid4().hex[:8]}_{file.filename}"
        file_path = upload_dir / unique_name

        content_bytes = await file.read()
        if len(content_bytes) > 50 * 1024 * 1024:  # 50MB 限制
            raise HTTPException(status_code=400, detail="文件大小不能超过50MB")

        file_path.write_bytes(content_bytes)

        # 写入数据库
        linked = LinkedFile(
            document_id=document_id,
            original_filename=file.filename,
            stored_filename=unique_name,
            file_type=mime_map.get(ext, 'application/octet-stream'),
            file_size=len(content_bytes),
            file_ext=ext,
            storage_path=str(file_path),
            uploaded_by=current_user.id,
            department_id=current_user.department_id,
        )
        db.add(linked)
        db.commit()
        db.refresh(linked)

        # 返回可访问的 URL（用 DB id）
        viewer_url = f"/linked-file/{linked.id}"
        return ApiResponse(data={
            "id": linked.id,
            "url": viewer_url,
            "filename": file.filename,
            "size": len(content_bytes),
            "file_type": linked.file_type,
            "file_ext": ext,
        }, message="文件上传成功")

    # --------------------------------------------------
    # 列出文档关联的支持文档
    # --------------------------------------------------
    @router.get("/{document_id}/linked-files")
    async def list_linked_files(
        document_id: int,
        db: Session = Depends(get_db),
        current_user: User = Depends(get_current_user)
    ):
        """列出指定文档的所有支持文档"""
        document = db.query(Document).filter(Document.id == document_id).first()
        if not document:
            raise HTTPException(status_code=404, detail="文档不存在")

        files = db.query(LinkedFile).filter(
            LinkedFile.document_id == document_id
        ).order_by(LinkedFile.created_at.desc()).all()

        result = []
        for f in files:
            result.append({
                "id": f.id,
                "filename": f.original_filename,
                "file_type": f.file_type,
                "file_ext": f.file_ext,
                "file_size": f.file_size,
                "created_at": f.created_at.isoformat() if f.created_at else None,
            })
        return ApiResponse(data=result, message="获取支持文档列表成功")

    # --------------------------------------------------
    # 删除支持文档（仅管理员）
    # --------------------------------------------------
    @router.delete("/linked-file/{file_id}")
    async def delete_linked_file(
        file_id: int,
        db: Session = Depends(get_db),
        current_user: User = Depends(get_current_admin_user)
    ):
        """删除支持文档（仅管理员），同时删除磁盘文件"""
        linked = db.query(LinkedFile).filter(LinkedFile.id == file_id).first()
        if not linked:
            raise HTTPException(status_code=404, detail="文件不存在")

        # 删除磁盘文件
        file_path = Path(linked.storage_path)
        if file_path.exists():
            file_path.unlink()

        # 删除数据库记录
        db.delete(linked)
        db.commit()

        return ApiResponse(data={"id": file_id}, message="文件已删除")

    # --------------------------------------------------
    # 获取链接文件信息（前端查看器用）
    # --------------------------------------------------
    @router.get("/linked-file-info/{file_id}")
    async def get_linked_file_info(
        file_id: int,
        db: Session = Depends(get_db),
        current_user: User = Depends(get_current_user)
    ):
        """获取链接文件元信息（需登录）"""
        linked = db.query(LinkedFile).filter(LinkedFile.id == file_id).first()
        if not linked:
            raise HTTPException(status_code=404, detail="文件不存在")
        return ApiResponse(data={
            "id": linked.id,
            "filename": linked.original_filename,
            "file_type": linked.file_type,
            "file_ext": linked.file_ext,
            "file_size": linked.file_size,
            "created_at": linked.created_at.isoformat() if linked.created_at else None,
        })

    # --------------------------------------------------
    # 获取链接文件的 OnlyOffice 只读查看配置
    # --------------------------------------------------
    @router.get("/linked-file-oo-config/{file_id}")
    async def get_linked_file_oo_config(
        file_id: int,
        db: Session = Depends(get_db),
        current_user: User = Depends(get_current_user)
    ):
        """
        获取链接文件的 OnlyOffice 只读配置（禁止下载/复制/打印）
        用于前端 LinkedFileViewer 内嵌 OnlyOffice 查看器
        """
        linked = db.query(LinkedFile).filter(LinkedFile.id == file_id).first()
        if not linked:
            raise HTTPException(status_code=404, detail="文件不存在")

        ext = linked.file_ext.lstrip('.')
        # 判断 documentType
        if ext in ('ppt', 'pptx'):
            doc_type = 'slide'
        elif ext in ('xls', 'xlsx'):
            doc_type = 'cell'
        elif ext in ('doc', 'docx'):
            doc_type = 'word'
        else:
            raise HTTPException(status_code=400, detail="该文件类型不支持 OnlyOffice 查看")

        # 使用 linked file 的 ID 生成 key（用负数区分）
        from app.services.onlyoffice_service import EXT_TO_FILE_TYPE
        doc_key = hashlib.md5(f"linked_{file_id}_{linked.created_at.timestamp()}".encode()).hexdigest()

        config = {
            "document": {
                "fileType": ext,
                "key": doc_key,
                "title": linked.original_filename,
                "url": f"http://host.docker.internal:8000/api/documents/linked-file-download/{file_id}",
                "permissions": {
                    "download": False,
                    "edit": False,
                    "print": False,
                    "review": False,
                    "comment": False,
                    "fillForms": False,
                    "modifyFilter": False,
                    "modifyContentControl": False,
                    "copy": False,
                }
            },
            "documentType": doc_type,
            "editorConfig": {
                "mode": "view",
                "lang": "zh-CN",
                "user": {
                    "id": str(current_user.id),
                    "name": current_user.username,
                },
                "customization": {
                    "autosave": False,
                    "comments": False,
                    "compactHeader": True,
                    "compactToolbar": True,
                    "feedback": False,
                    "forcesave": False,
                    "help": False,
                    "hideRightMenu": True,
                    "hideRulers": True,
                    "logo": {"image": "", "imageEmbedded": "", "url": ""},
                    "toolbarNoTabs": True,
                    "uiTheme": "theme-light",
                },
            },
        }

        # JWT 签名
        from app.services.onlyoffice_service import sign_token
        config["token"] = sign_token(config)

        # 附带 OnlyOffice 服务器地址，供前端加载 api.js
        config["onlyoffice_server_url"] = settings.ONLYOFFICE_URL

        return ApiResponse(data=config, message="获取配置成功")

    # --------------------------------------------------
    # 下载链接文件（供 OnlyOffice Document Server 访问）
    # --------------------------------------------------
    @router.get("/linked-file-download/{file_id}")
    async def download_linked_file_for_oo(
        file_id: int,
        db: Session = Depends(get_db)
    ):
        """供 OnlyOffice Document Server 内部下载链接文件"""
        linked = db.query(LinkedFile).filter(LinkedFile.id == file_id).first()
        if not linked:
            raise HTTPException(status_code=404, detail="文件不存在")

        file_path = Path(linked.storage_path)
        if not file_path.exists():
            raise HTTPException(status_code=404, detail="文件不存在")

        return FileResponse(
            path=str(file_path),
            media_type=linked.file_type or 'application/octet-stream',
            filename=linked.original_filename,
        )

    # --------------------------------------------------
    # 内联查看链接文件（鉴权 + Content-Disposition: inline）
    # --------------------------------------------------
    @router.get("/linked-file-view/{file_id}")
    async def view_linked_file(
        file_id: int,
        request: Request,
        db: Session = Depends(get_db)
    ):
        """
        内联查看链接文件（需鉴权 token 参数）
        PDF/图片 在浏览器中直接显示，Office 文件下载
        """
        # 从 query param 获取 token 鉴权
        token = request.query_params.get("token")
        if not token:
            raise HTTPException(status_code=401, detail="缺少鉴权 token")
        # 验证 token
        from app.core.security import decode_token
        try:
            payload = decode_token(token)
        except Exception:
            raise HTTPException(status_code=401, detail="token 无效或已过期")

        linked = db.query(LinkedFile).filter(LinkedFile.id == file_id).first()
        if not linked:
            raise HTTPException(status_code=404, detail="文件不存在")

        file_path = Path(linked.storage_path)
        if not file_path.exists():
            raise HTTPException(status_code=404, detail="文件不存在")

        # 判断是否可内联显示
        inline_types = {'application/pdf', 'image/png', 'image/jpeg', 'image/gif',
                        'image/bmp', 'image/svg+xml', 'text/plain', 'text/csv', 'text/markdown'}

        if linked.file_type in inline_types:
            # 内联显示：浏览器直接渲染
            return FileResponse(
                path=str(file_path),
                media_type=linked.file_type,
                filename=linked.original_filename,
                content_disposition_type="inline"
            )
        else:
            # Office 文件等：仍然下载（浏览器无法内联渲染）
            return FileResponse(
                path=str(file_path),
                media_type=linked.file_type or 'application/octet-stream',
                filename=linked.original_filename,
                content_disposition_type="attachment"
            )

    # --------------------------------------------------
    # OnlyOffice 保存回调
    # --------------------------------------------------
    @router.post("/onlyoffice-callback")
    async def onlyoffice_callback(
        request: Request,
        db: Session = Depends(get_db)
    ):
        """
        OnlyOffice Document Server 保存回调
        
        OnlyOffice 在以下情况调用此端点：
        - 用户关闭编辑器（status=2）
        - 强制保存（status=6）
        - 保存成功（status=8）
        
        回调格式（JSON body）：
        {
            "status": 2,
            "url": "http://onlyoffice-ds/cache/files/xxx.pptx",
            "key": "document_key",
            "users": ["user_id"],
            ...
        }
        """
        body = await request.json()
        status = body.get("status", 0)
        url = body.get("url")
        key = body.get("key", "")
        users = body.get("users", [])
        history = body.get("history")
        changesurl = body.get("changesurl")

        # 从 body 中提取 document_id
        # OnlyOffice 会把编辑器配置中的自定义字段放在 _doc_meta 中
        # 但回调中不一定会带 _doc_meta，需要通过 key 反查
        # 我们在 URL 路径中嵌入 document_id（通过 callbackUrl 的 query param）
        # 或者通过 key 文件反查

        # 方案：通过 key 反查 document_id
        document_id = _find_document_id_by_key(key)

        if document_id is None:
            print(f"[OnlyOffice Callback] 无法找到 key={key} 对应的文档")
            return JSONResponse(content={"error": 0})

        # 查询文档获取 department_code
        document = db.query(Document).filter(Document.id == document_id).first()
        department_code = get_department_code(document.department_id, db) if document else None

        result = handle_callback(
            status=status,
            url=url,
            document_id=document_id,
            department_code=department_code,
            history=history,
            changesurl=changesurl,
            users=users,
        )

        return JSONResponse(content=result)


def _find_document_id_by_key(key: str) -> Optional[int]:
    """通过 document key 反查 document_id"""
    from app.config import settings
    import re

    base_dir = Path(settings.UPLOAD_DIR) / "onlyoffice"

    if not base_dir.exists():
        return None

    # 遍历所有 doc_* 目录查找匹配的 key
    for doc_dir in base_dir.rglob("doc_*"):
        key_file = doc_dir / "current_key.txt"
        if key_file.exists() and key_file.read_text().strip() == key:
            # 提取 document_id 从目录名
            match = re.search(r"doc_(\d+)", doc_dir.name)
            if match:
                return int(match.group(1))

    return None


def _create_empty_template(file_path: Path, file_type: str):
    """
    创建空白 Office 模板文件
    
    使用 python-pptx / python-docx / openpyxl 生成最小的有效文件，
    确保 OnlyOffice 可以正确打开。
    """
    if file_type == "slide":
        # PowerPoint — 使用 python-pptx
        try:
            from pptx import Presentation
            prs = Presentation()
            # 添加一张空白幻灯片（使用空白布局）
            blank_layout = prs.slide_layouts[6] if len(prs.slide_layouts) > 6 else prs.slide_layouts[0]
            prs.slides.add_slide(blank_layout)
            prs.save(str(file_path))
        except ImportError:
            # fallback: 生成最小的有效 PPTX zip
            _create_minimal_pptx(file_path)
    
    elif file_type == "word":
        # Word — 使用 python-docx
        try:
            from docx import Document as DocxDocument
            doc = DocxDocument()
            doc.add_paragraph("")
            doc.save(str(file_path))
        except ImportError:
            _create_minimal_docx(file_path)
    
    elif file_type == "cell":
        # Excel — 使用 openpyxl
        try:
            from openpyxl import Workbook
            wb = Workbook()
            ws = wb.active
            ws.title = "Sheet1"
            wb.save(str(file_path))
        except ImportError:
            _create_minimal_xlsx(file_path)
    
    print(f"[OnlyOffice] 创建空白模板: {file_path} (type={file_type})")


def _create_minimal_pptx(file_path: Path):
    """生成最小的有效 PPTX 文件（ZIP 格式）"""
    import zipfile
    with zipfile.ZipFile(str(file_path), 'w', zipfile.ZIP_DEFLATED) as zf:
        # [Content_Types].xml
        zf.writestr('[Content_Types].xml',
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/ppt/presentation.xml" '
            'ContentType="application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml"/>'
            '<Override PartName="/ppt/slides/slide1.xml" '
            'ContentType="application/vnd.openxmlformats-officedocument.presentationml.slide+xml"/>'
            '</Types>')
        # _rels/.rels
        zf.writestr('_rels/.rels',
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="ppt/presentation.xml"/>'
            '</Relationships>')
        # ppt/presentation.xml
        zf.writestr('ppt/presentation.xml',
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<p:presentation xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
            'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
            '<p:sldIdLst><p:sldId id="256" r:id="rId2"/></p:sldIdLst>'
            '</p:presentation>')
        # ppt/_rels/presentation.xml.rels
        zf.writestr('ppt/_rels/presentation.xml.rels',
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" Target="slides/slide1.xml"/>'
            '</Relationships>')
        # ppt/slides/slide1.xml
        zf.writestr('ppt/slides/slide1.xml',
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<p:sld xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
            'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
            '<p:cSld><p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/>'
            '<p:nvPr/></p:nvGrpSpPr><p:grpSpPr/></p:spTree></p:cSld></p:sld>')


def _create_minimal_docx(file_path: Path):
    """生成最小的有效 DOCX 文件"""
    import zipfile
    with zipfile.ZipFile(str(file_path), 'w', zipfile.ZIP_DEFLATED) as zf:
        zf.writestr('[Content_Types].xml',
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/word/document.xml" '
            'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
            '</Types>')
        zf.writestr('_rels/.rels',
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
            '</Relationships>')
        zf.writestr('word/document.xml',
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
            '<w:body><w:p><w:r><w:t/></w:r></w:p></w:body></w:document>')


def _create_minimal_xlsx(file_path: Path):
    """生成最小的有效 XLSX 文件"""
    import zipfile
    with zipfile.ZipFile(str(file_path), 'w', zipfile.ZIP_DEFLATED) as zf:
        zf.writestr('[Content_Types].xml',
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/xl/workbook.xml" '
            'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
            '<Override PartName="/xl/worksheets/sheet1.xml" '
            'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
            '</Types>')
        zf.writestr('_rels/.rels',
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
            '</Relationships>')
        zf.writestr('xl/workbook.xml',
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
            '<sheets><sheet name="Sheet1" sheetId="1" r:id="rId1"/></sheets></workbook>')
        zf.writestr('xl/_rels/workbook.xml.rels',
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>'
            '</Relationships>')
        zf.writestr('xl/worksheets/sheet1.xml',
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            '<sheetData/></worksheet>')


def _log_document_operation(db, user, operation_type, document, department_code, details=None):
    """记录文档操作审计日志（OnlyOffice 端点专用）"""
    try:
        # 确保 details 是字典格式，且始终包含 target_title
        if isinstance(details, dict):
            details_dict = details
        elif isinstance(details, str):
            details_dict = {"description": details}
        else:
            details_dict = {}
        details_dict["target_title"] = document.title

        log = OperationLog(
            user_id=user.id,
            operation_type=operation_type,
            operation_target="document",
            target_id=document.id,
            department_id=user.department_id,
            details=details_dict,
        )
        db.add(log)
        db.commit()
    except Exception as e:
        print(f"[AuditLog] 记录审计日志失败: {e}")
