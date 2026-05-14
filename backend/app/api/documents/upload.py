"""
文件上传接口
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
    @router.post("/images/upload", response_model=ApiResponse[dict])
    async def upload_image_standalone(
        file: UploadFile = File(...),
        db: Session = Depends(get_db),
        current_user: User = Depends(get_current_user)
    ):
        """独立图片上传（登录用户可用，用于编辑器插入图片）"""
        # 验证图片
        file_info = await SecureFileValidator.validate_image(file)
        
        # 获取部门代码
        department_code = get_department_code(current_user.department_id, db)
        
        # 生成唯一文件名
        file_ext = file_info['extension']
        unique_filename = f"{uuid.uuid4()}{file_ext}"
        file_path = get_image_upload_dir(department_code) / unique_filename
        
        # 保存文件
        with open(file_path, "wb") as f:
            content = await file.read()
            f.write(content)
        
        # 返回图片URL
        image_url = f"/uploads/{department_code}data/img/{unique_filename}"
        
        return ApiResponse(data={"url": image_url}, message="图片上传成功")
    
    @router.post("/files/upload-pdf", response_model=ApiResponse[dict])
    async def upload_pdf_file(
        file: UploadFile = File(...),
        db: Session = Depends(get_db),
        current_user: User = Depends(get_current_user)
    ):
        """上传PDF文件（用于超链接PDF附件，登录用户可用）"""
        # 验证PDF文件
        file_info = await SecureFileValidator.validate_pdf(file)
        
        # 获取部门代码
        department_code = get_department_code(current_user.department_id, db)
        
        # 生成唯一文件名
        unique_filename = f"{uuid.uuid4()}.pdf"
        file_path = get_documents_upload_dir(department_code) / unique_filename
        
        # 保存文件
        with open(file_path, "wb") as f:
            content = await file.read()
            f.write(content)
        
        # 返回PDF URL和原始文件名
        pdf_url = f"/uploads/{department_code}data/files/{unique_filename}"
        original_filename = file_info.get('original_filename', file_info['safe_filename'])
        
        return ApiResponse(data={
            "url": pdf_url,
            "filename": original_filename
        }, message="PDF文件上传成功")
    
    @router.post("/{doc_id}/upload", response_model=ApiResponse[DocumentResponse])
    async def upload_document_file(
        doc_id: int,
        title: str = Form(...),
        description: Optional[str] = Form(None),
        file: UploadFile = File(...),
        db: Session = Depends(get_db),
        current_user: User = Depends(get_current_admin_user)
    ):
        """上传文档文件（仅管理员）"""
        # 验证文档
        file_info = await SecureFileValidator.validate_document(file)
        
        # 获取部门代码
        department_code = get_department_code(current_user.department_id, db)
        
        # 生成唯一文件名
        file_ext = file_info['extension']
        unique_filename = f"{uuid.uuid4()}{file_ext}"
        file_path = get_documents_upload_dir(department_code) / unique_filename
        
        # 保存文件
        with open(file_path, "wb") as f:
            content = await file.read()
            f.write(content)
        
        # 查找或创建文档
        document = db.query(Document).filter(
            Document.id == doc_id,
            Document.department_id == current_user.department_id
        ).first()
        
        if not document:
            # 创建新文档
            document = Document(
                title=title,
                description=description,
                content=None,  # 数据库不再存储content
                file_path=str(file_path.relative_to(settings.UPLOAD_DIR)),
                department_id=current_user.department_id,
                created_by=current_user.id,
                status="published"
            )
            db.add(document)
        else:
            # 更新现有文档
            document.title = title
            document.description = description
            document.file_path = str(file_path.relative_to(settings.UPLOAD_DIR))
            document.updated_by = current_user.id
        
        db.commit()
        db.refresh(document)
        
        return ApiResponse(data=document, message="文件上传成功")
    
    @router.post("/{doc_id}/images", response_model=ApiResponse[dict])
    async def upload_image(
        doc_id: int,
        file: UploadFile = File(...),
        db: Session = Depends(get_db),
        current_user: User = Depends(get_current_admin_user)
    ):
        """上传图片（仅管理员，绑定文档）"""
        # 验证图片
        file_info = await SecureFileValidator.validate_image(file)
        
        # 获取部门代码
        department_code = get_department_code(current_user.department_id, db)
        
        # 生成唯一文件名
        file_ext = file_info['extension']
        unique_filename = f"{uuid.uuid4()}{file_ext}"
        file_path = get_image_upload_dir(department_code) / unique_filename
        
        # 保存文件
        with open(file_path, "wb") as f:
            content = await file.read()
            f.write(content)
        
        # 返回图片URL
        image_url = f"/uploads/{department_code}data/img/{unique_filename}"
        
        return ApiResponse(data={"url": image_url}, message="图片上传成功")
    
    
