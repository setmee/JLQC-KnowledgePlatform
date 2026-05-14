"""
文档API共享工具函数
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

router = None  # placeholder, sub-modules import from their own scope

def get_department_code(department_id: int, db: Session) -> str:
    """获取部门代码
    
    Args:
        department_id: 部门ID
        db: 数据库会话
        
    Returns:
        str: 部门代码 (如: SC, GY, ZL, GC, WL)
    """
    department = db.query(Department).filter(Department.id == department_id).first()
    return department.code if department else "SC"

def get_image_upload_dir(department_code: str) -> Path:
    """获取图片上传目录
    
    Args:
        department_code: 部门代码
        
    Returns:
        Path: 部门的图片存储目录
    """
    dept_dir = get_department_dir(department_code)
    img_dir = dept_dir / "img"
    img_dir.mkdir(parents=True, exist_ok=True)
    return img_dir

def get_documents_upload_dir(department_code: str) -> Path:
    """获取文档上传目录
    
    Args:
        department_code: 部门代码
        
    Returns:
        Path: 部门的文档存储目录
    """
    dept_dir = get_department_dir(department_code)
    docs_dir = dept_dir / "files"
    docs_dir.mkdir(parents=True, exist_ok=True)
    return docs_dir
