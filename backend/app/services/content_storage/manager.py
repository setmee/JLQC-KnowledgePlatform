"""
文档内容管理 - JSON文件读写 + 孤立文件清理
"""
import json
import os
from pathlib import Path
from typing import Any, Optional
from app.config import settings

def get_department_dir(department_code: str) -> Path:
    """获取部门存储目录
    
    Args:
        department_code: 部门代码 (如: SC, GY, ZL, GC, WL)
        
    Returns:
        Path: 部门存储目录路径 (如: uploads/SCdata)
    """
    dept_dir = Path(settings.UPLOAD_DIR) / f"{department_code}data"
    dept_dir.mkdir(parents=True, exist_ok=True)
    return dept_dir

def get_docs_dir(department_code: str) -> Path:
    """获取文档内容存储目录
    
    Args:
        department_code: 部门代码
        
    Returns:
        Path: 部门的文档存储目录 (如: uploads/SCdata/docs)
    """
    dept_dir = get_department_dir(department_code)
    docs_dir = dept_dir / "docs"
    docs_dir.mkdir(parents=True, exist_ok=True)
    return docs_dir

def get_content_path(doc_id: int, department_code: str) -> Path:
    """获取文档内容文件路径
    
    Args:
        doc_id: 文档ID
        department_code: 部门代码
        
    Returns:
        Path: 文档内容文件路径
    """
    return get_docs_dir(department_code) / f"{doc_id}.json"

def save_content(doc_id: int, content: Any, department_code: str) -> None:
    """将文档内容写入文件
    
    Args:
        doc_id: 文档ID
        content: 文档内容（dict/list/str）
        department_code: 部门代码
    """
    file_path = get_content_path(doc_id, department_code)
    if content is None:
        content = {"version": "1.0", "pages": [{"objects": []}]}
    
    # 如果是字符串，尝试解析为JSON
    if isinstance(content, str):
        try:
            content = json.loads(content)
        except json.JSONDecodeError:
            content = {"raw": content}
    
    with open(file_path, 'w', encoding='utf-8') as f:
        json.dump(content, f, ensure_ascii=False)

def load_content(doc_id: int, department_code: str) -> Optional[dict]:
    """从文件读取文档内容
    
    Args:
        doc_id: 文档ID
        department_code: 部门代码
        
    Returns:
        dict: 文档内容，文件不存在返回None
    """
    file_path = get_content_path(doc_id, department_code)
    if not file_path.exists():
        return None
    
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            return json.load(f)
    except (json.JSONDecodeError, IOError):
        return None

def delete_content(doc_id: int, department_code: str) -> None:
    """删除文档内容文件
    
    Args:
        doc_id: 文档ID
        department_code: 部门代码
    """
    file_path = get_content_path(doc_id, department_code)
    if file_path.exists():
        file_path.unlink()

def _extract_file_urls(content: dict) -> set:
    """从文档内容中提取所有文件URL（图片src和PDF的pdfUrl）
    
    Args:
        content: 文档内容JSON
        
    Returns:
        set: 文件URL集合（如 /uploads/SCdata/img/xxx.jpg）
    """
    urls = set()
    if not content:
        return urls
    
    # 提取所有页面
    pages = []
    if 'pages' in content:
        pages = content['pages']
    elif 'objects' in content:
        pages = [content]
    
    for page in pages:
        objects = page.get('objects', [])
        for obj in objects:
            # 提取图片src
            if obj.get('type') == 'image' and obj.get('src'):
                src = obj.get('src', '')
                normalized = _normalize_file_url(src)
                if normalized:
                    urls.add(normalized)
            
            # 提取PDF的pdfUrl
            if obj.get('isPdfLink') and obj.get('pdfUrl'):
                pdf_url = obj.get('pdfUrl', '')
                normalized = _normalize_file_url(pdf_url)
                if normalized:
                    urls.add(normalized)
            
            # 处理group内的子对象
            if obj.get('type') == 'group':
                for child in obj.get('objects', []):
                    if child.get('type') == 'image' and child.get('src'):
                        src = child.get('src', '')
                        normalized = _normalize_file_url(src)
                        if normalized:
                            urls.add(normalized)
                    if child.get('isPdfLink') and child.get('pdfUrl'):
                        pdf_url = child.get('pdfUrl', '')
                        normalized = _normalize_file_url(pdf_url)
                        if normalized:
                            urls.add(normalized)
    
    return urls

def _normalize_file_url(url: str) -> str:
    """将文件URL规范化为 /uploads/... 格式
    
    Args:
        url: 原始URL
        
    Returns:
        str: 规范化后的路径，无法识别的返回空字符串
    """
    if not url:
        return ''
    
    # 跳过base64图片
    if url.startswith('data:'):
        return ''
    
    # 处理 http/https URL
    if url.startswith('http://') or url.startswith('https://'):
        from urllib.parse import urlparse
        parsed = urlparse(url)
        url = parsed.path
    
    # 返回 /uploads/... 格式的路径
    if url.startswith('/uploads/'):
        return url
    
    return ''

def cleanup_orphaned_files(doc_id: int, new_content: Any, department_code: str) -> None:
    """保存文档时清理孤立文件（在新内容中不再引用的图片/PDF文件）
    
    对比旧内容和新内容中的文件引用，删除在旧内容中存在但在新内容中不存在的文件。
    
    Args:
        doc_id: 文档ID
        new_content: 即将保存的新内容
        department_code: 部门代码
    """
    # 加载旧内容
    old_content = load_content(doc_id, department_code)
    if not old_content:
        return  # 没有旧内容，无需对比
    
    # 如果新内容是字符串，解析为dict
    if isinstance(new_content, str):
        try:
            import json
            new_content = json.loads(new_content)
        except (json.JSONDecodeError, TypeError):
            return
    
    # 提取新旧内容中的文件引用
    old_urls = _extract_file_urls(old_content)
    new_urls = _extract_file_urls(new_content)
    
    # 计算被删除的文件（在旧内容中存在但在新内容中不存在）
    orphaned_urls = old_urls - new_urls
    
    if not orphaned_urls:
        return
    
    # 删除孤立文件
    upload_dir = Path(settings.UPLOAD_DIR)
    deleted_count = 0
    for url in orphaned_urls:
        if url.startswith('/uploads/'):
            relative_path = url.lstrip('/uploads/')
            file_path = upload_dir / relative_path
            if file_path.exists() and file_path.is_file():
                file_path.unlink()
                deleted_count += 1
                print(f"[保存清理] ✅ 删除孤立文件: {file_path}")
    
    if deleted_count > 0:
        print(f"[保存清理] 文档#{doc_id} 清理了 {deleted_count} 个孤立文件")

def content_exists(doc_id: int, department_code: str) -> bool:
    """检查文档内容文件是否存在
    
    Args:
        doc_id: 文档ID
        department_code: 部门代码
        
    Returns:
        bool: 文件是否存在
    """
    return get_content_path(doc_id, department_code).exists()

