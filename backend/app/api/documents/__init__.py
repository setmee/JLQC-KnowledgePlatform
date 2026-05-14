"""
文档API包 - CRUD、导入导出、图片上传

外部引用:
    from app.api.documents import router
"""
from fastapi import APIRouter

router = APIRouter(prefix="/api/documents", tags=["文档管理"])

# 各子模块注册路由到主router
from .crud import register_routes as _crud
from .export_endpoint import register_routes as _export
from .import_endpoint import register_routes as _import
from .upload import register_routes as _upload
from .onlyoffice_endpoint import register_routes as _onlyoffice

# ⚠️ onlyoffice 路由必须先于 crud 注册，避免 /{doc_id} 捕获固定路径
_onlyoffice(router)
_import(router)
_upload(router)
_export(router)
_crud(router)
