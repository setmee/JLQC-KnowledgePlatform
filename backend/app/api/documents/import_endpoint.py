"""
文档导入接口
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
    
    @router.post("/import-pptx-v2", response_model=ApiResponse[DocumentResponse])
    async def import_pptx_v2(
        title: str = Form(...),
        description: Optional[str] = Form(None),
        file: UploadFile = File(...),
        db: Session = Depends(get_db),
        current_user: User = Depends(get_current_admin_user)
    ):
        """
        导入PPTX文件（V2 - 图片+文本模式，完美还原排版）
        
        使用 LibreOffice + PyMuPDF 将 PPTX 转换为高清图片 + 文本坐标
        支持划词评论、右键插入超链接等功能
        """
        # 验证文件类型
        if not file.filename or not file.filename.lower().endswith('.pptx'):
            raise HTTPException(status_code=400, detail="仅支持PPTX格式文件")
        
        # 获取部门代码
        department_code = get_department_code(current_user.department_id, db)
        
        # 保存临时文件
        temp_file_path = Path(settings.UPLOAD_DIR) / "temp" / f"{uuid.uuid4()}.pptx"
        temp_file_path.parent.mkdir(parents=True, exist_ok=True)
        
        with open(temp_file_path, "wb") as f:
            content = await file.read()
            f.write(content)
        
        try:
            from app.services.slide_converter import convert_pptx_to_slides
            
            # 先创建文档获取 ID
            document = Document(
                title=title,
                description=description,
                content=None,
                file_type='slide',
                department_id=current_user.department_id,
                created_by=current_user.id,
                status="draft"
            )
            db.add(document)
            db.commit()
            db.refresh(document)
            
            # 使用新转换引擎：PPTX → PDF → 图片 + 文本坐标
            slides_content = convert_pptx_to_slides(
                pptx_path=str(temp_file_path),
                department_code=department_code,
                document_id=document.id,
                dpi=200
            )
            
            # 保存内容到文件系统
            save_content(document.id, slides_content, department_code)
            
            # 删除临时文件
            temp_file_path.unlink()
            
            return ApiResponse(data=document, message="PPTX导入成功（V2图片模式）")
        
        except Exception as e:
            # 清理临时文件
            if temp_file_path.exists():
                temp_file_path.unlink()
            raise HTTPException(status_code=500, detail=f"PPTX导入失败: {str(e)}")
    
    @router.post("/import-pptx", response_model=ApiResponse[DocumentResponse])
    async def import_pptx(
        title: str = Form(...),
        description: Optional[str] = Form(None),
        file: UploadFile = File(...),
        db: Session = Depends(get_db),
        current_user: User = Depends(get_current_admin_user)
    ):
        """导入PPTX文件为可编辑文档（仅管理员，旧版fabric.js模式）"""
        # 验证文件类型
        if not file.filename or not file.filename.lower().endswith('.pptx'):
            raise HTTPException(status_code=400, detail="仅支持PPTX格式文件")
        
        # 获取部门代码
        department_code = get_department_code(current_user.department_id, db)
        
        # 保存临时文件
        temp_file_path = Path(settings.UPLOAD_DIR) / "temp" / f"{uuid.uuid4()}.pptx"
        temp_file_path.parent.mkdir(parents=True, exist_ok=True)
        
        with open(temp_file_path, "wb") as f:
            content = await file.read()
            f.write(content)
        
        try:
            # 转换PPTX为fabric.js JSON
            from app.services.ppt_importer import pptx_to_fabric
            
            fabric_content = pptx_to_fabric(str(temp_file_path), department_code)
            
            # 创建文档
            document = Document(
                title=title,
                description=description,
                content=None,  # 数据库不再存储content
                file_type='slide',
                department_id=current_user.department_id,
                created_by=current_user.id,
                status="draft"
            )
            
            db.add(document)
            db.commit()
            db.refresh(document)
            
            # 保存内容到文件系统
            save_content(document.id, fabric_content, department_code)
            
            # 删除临时文件
            temp_file_path.unlink()
            
            return ApiResponse(data=document, message="PPTX导入成功")
        
        except Exception as e:
            # 清理临时文件
            if temp_file_path.exists():
                temp_file_path.unlink()
            raise HTTPException(status_code=500, detail=f"PPTX导入失败: {str(e)}")
    
    
