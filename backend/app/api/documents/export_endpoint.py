"""
文档导出接口
"""
import io
from fastapi import APIRouter, Depends, status, UploadFile, File, Form, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session, defer
from typing import Optional
from pathlib import Path
import uuid
from datetime import datetime
from urllib.parse import quote
from app.models import get_db
from app.models.document import Document
from app.models.user import User
from app.models.department import Department
from app.core.deps import get_current_user, get_current_admin_user, get_pagination_params, PaginationParams
from app.schemas.document import DocumentCreate, DocumentUpdate, DocumentResponse, DocumentUpload, DocumentContent, DocumentListItem
from app.schemas.common import ApiResponse, PaginatedResponse
from app.services.file_validator import SecureFileValidator
from app.services.content_storage import save_content, load_content, delete_content, cleanup_document_images, cleanup_document_pdfs, cleanup_orphaned_files, get_department_dir
from app.core.redis import redis_manager
from app.config import settings, REDO_KEY_SCHEMA, REDIS_TTL
from ._helpers import get_department_code, get_image_upload_dir, get_documents_upload_dir




def register_routes(router):
    """注册路由到主router"""
    @router.get("/{doc_id}/export")
    async def export_document_pptx(
        doc_id: int,
        token: Optional[str] = None,
        db: Session = Depends(get_db)
    ):
        """导出文档为PPTX文件"""
        from app.services.ppt_exporter import fabric_to_pptx
        from app.core.security import decode_token
        
        # 支持query参数token（用于浏览器直接下载）
        if token:
            payload = decode_token(token)
            if not payload:
                raise HTTPException(status_code=401, detail="无效的token")
            user_id = payload.get("sub")
            current_user = db.query(User).filter(User.id == int(user_id)).first()
        else:
            # 通过依赖注入获取（需要从request state获取）
            raise HTTPException(status_code=401, detail="缺少认证信息")
        
        if not current_user:
            raise HTTPException(status_code=401, detail="用户不存在")
        
        document = db.query(Document).filter(
            Document.id == doc_id,
            Document.department_id == current_user.department_id
        ).first()
        
        if not document:
            raise HTTPException(status_code=404, detail="文档不存在")
        
        # 获取部门代码
        department_code = get_department_code(document.department_id, db)
        
        # 从文件系统读取内容
        content = load_content(doc_id, department_code)
        if not content:
            raise HTTPException(status_code=400, detail="文档内容为空")
        
        try:
            pptx_data = fabric_to_pptx(
                content_data=content,
                title=document.title,
                upload_dir=settings.UPLOAD_DIR,
                department_code=department_code
            )
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"导出失败: {str(e)}")
        
        # 生成安全的文件名
        safe_title = document.title or "未命名文档"
        filename = quote(f"{safe_title}.pptx")
        
        return StreamingResponse(
            io.BytesIO(pptx_data),
            media_type="application/vnd.openxmlformats-officedocument.presentationml.presentation",
            headers={
                "Content-Disposition": f"attachment; filename*=UTF-8''{filename}"
            }
        )
    
    
