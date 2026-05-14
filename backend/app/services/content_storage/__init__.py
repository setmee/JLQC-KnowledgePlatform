"""
文档内容存储服务包 - JSON读写 + 图片/PDF资源清理

子模块:
- manager: JSON文件读写 + 孤立文件清理
- cleanup: 文档删除时清理关联的图片/PDF文件
"""

# 从 manager 导入核心读写函数
from .manager import (
    get_department_dir,
    get_docs_dir,
    get_content_path,
    save_content,
    load_content,
    delete_content,
    content_exists,
    cleanup_orphaned_files,
)

# 从 cleanup 导入清理函数
from .cleanup import (
    cleanup_document_images,
    cleanup_document_pdfs,
)

__all__ = [
    'get_department_dir', 'get_docs_dir', 'get_content_path',
    'save_content', 'load_content', 'delete_content', 'content_exists',
    'cleanup_orphaned_files',
    'cleanup_document_images', 'cleanup_document_pdfs',
]