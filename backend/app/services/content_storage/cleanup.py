"""
文档资源清理 - 删除文档时清理关联图片/PDF文件
"""
import json
import os
from pathlib import Path
from typing import Any, Optional
from app.config import settings

from .manager import load_content

def cleanup_document_images(doc_id: int, department_code: str) -> None:
    """清理文档中引用的图片文件
    
    在删除文档内容之前调用，扫描JSON中所有image对象的src，
    删除对应的图片文件，释放磁盘空间。
    
    Args:
        doc_id: 文档ID
        department_code: 部门代码
    """
    content = load_content(doc_id, department_code)
    if not content:
        return
    
    upload_dir = Path(settings.UPLOAD_DIR)
    deleted_count = 0
    
    # 提取所有页面
    pages = []
    if 'pages' in content:
        pages = content['pages']
    elif 'objects' in content:
        pages = [content]
    
    for page in pages:
        objects = page.get('objects', [])
        for obj in objects:
            # 处理普通image对象
            if obj.get('type') == 'image':
                src = obj.get('src', '')
                _delete_image_by_src(src, upload_dir)
                if src:
                    deleted_count += 1
            
            # 处理group内的子对象（如表格分组中也可能有图片）
            if obj.get('type') == 'group':
                for child in obj.get('objects', []):
                    if child.get('type') == 'image':
                        src = child.get('src', '')
                        _delete_image_by_src(src, upload_dir)
                        if src:
                            deleted_count += 1
    
    if deleted_count > 0:
        print(f"[文档清理] 文档#{doc_id} 清理了 {deleted_count} 个图片文件")

def _delete_image_by_src(src: str, upload_dir: Path) -> None:
    """根据src路径删除图片文件
    
    Args:
        src: 图片src路径（如 /uploads/SCdata/img/xxx.jpg 或 http://localhost:8000/uploads/...）
        upload_dir: 上传根目录
    """
    if not src:
        return
    
    # 跳过data:image base64格式的图片（不需要删除文件）
    if src.startswith('data:image'):
        print(f"[文档清理] 跳过base64图片")
        return
    
    # 处理 http/https URL：提取路径部分
    if src.startswith('http://') or src.startswith('https://'):
        from urllib.parse import urlparse
        parsed = urlparse(src)
        src = parsed.path  # 提取路径部分如 /uploads/SCdata/img/xxx.jpg
        if not src or not src.startswith('/uploads/'):
            print(f"[文档清理] 跳过外部URL: {src}")
            return
    
    # 处理 /uploads/... 格式的路径
    if src.startswith('/uploads/'):
        relative_path = src.lstrip('/uploads/')
        file_path = upload_dir / relative_path
        print(f"[文档清理] 尝试删除图片: src={src}, 解析路径={file_path.resolve()}, 存在={file_path.exists()}")
        if file_path.exists() and file_path.is_file():
            file_path.unlink()
            print(f"[文档清理] ✅ 已删除图片: {file_path}")
        else:
            print(f"[文档清理] ⚠️ 图片文件不存在: {file_path}")
    else:
        print(f"[文档清理] ⚠️ 无法识别的图片路径: {src}")

def cleanup_document_pdfs(doc_id: int, department_code: str) -> None:
    """清理文档中引用的PDF文件
    
    在删除文档内容之前调用，扫描JSON中所有isPdfLink对象的pdfUrl，
    删除对应的PDF文件，释放磁盘空间。
    
    Args:
        doc_id: 文档ID
        department_code: 部门代码
    """
    content = load_content(doc_id, department_code)
    if not content:
        return
    
    upload_dir = Path(settings.UPLOAD_DIR)
    deleted_count = 0
    
    # 提取所有页面
    pages = []
    if 'pages' in content:
        pages = content['pages']
    elif 'objects' in content:
        pages = [content]
    
    for page in pages:
        objects = page.get('objects', [])
        for obj in objects:
            # 处理PDF链接对象
            if obj.get('isPdfLink') and obj.get('pdfUrl'):
                pdf_url = obj.get('pdfUrl', '')
                _delete_file_by_url(pdf_url, upload_dir)
                deleted_count += 1
            
            # 处理group内的子对象
            if obj.get('type') == 'group':
                for child in obj.get('objects', []):
                    if child.get('isPdfLink') and child.get('pdfUrl'):
                        pdf_url = child.get('pdfUrl', '')
                        _delete_file_by_url(pdf_url, upload_dir)
                        deleted_count += 1
    
    if deleted_count > 0:
        print(f"[文档清理] 文档#{doc_id} 清理了 {deleted_count} 个PDF文件")

def _delete_file_by_url(url: str, upload_dir: Path) -> None:
    """根据URL路径删除文件（PDF等）
    
    Args:
        url: 文件URL路径（如 /uploads/SCdata/files/xxx.pdf）
        upload_dir: 上传根目录
    """
    if not url:
        return
    
    # 处理 http/https URL：提取路径部分
    if url.startswith('http://') or url.startswith('https://'):
        from urllib.parse import urlparse
        parsed = urlparse(url)
        url = parsed.path
        if not url or not url.startswith('/uploads/'):
            print(f"[文档清理] 跳过外部URL: {url}")
            return
    
    # 处理 /uploads/... 格式的路径
    if url.startswith('/uploads/'):
        relative_path = url.lstrip('/uploads/')
        file_path = upload_dir / relative_path
        if file_path.exists() and file_path.is_file():
            file_path.unlink()
            print(f"[文档清理] ✅ 已删除PDF文件: {file_path}")
        else:
            print(f"[文档清理] ⚠️ PDF文件不存在: {file_path}")
    else:
        print(f"[文档清理] ⚠️ 无法识别的文件路径: {url}")

