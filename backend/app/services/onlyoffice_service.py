"""
OnlyOffice Document Server 集成服务

功能：
- 生成编辑器配置（含 JWT 签名）
- 处理 OnlyOffice 保存回调
- 文档版本管理（document key）
"""
import hashlib
import json
import os
import shutil
import uuid
import time
from pathlib import Path
from typing import Dict, Any, Optional
from urllib.parse import urljoin

import jwt
from app.config import settings


# ─────────────────────────────────────────────
# 文件存储路径
# ─────────────────────────────────────────────
def _get_onlyoffice_dir() -> Path:
    """获取 OnlyOffice 文件存储根目录"""
    base = Path(settings.UPLOAD_DIR) / "onlyoffice"
    base.mkdir(parents=True, exist_ok=True)
    return base


# 文件类型配置映射
FILE_TYPE_CONFIG = {
    "word": {"extension": "docx", "documentType": "word",
             "mime": "application/vnd.openxmlformats-officedocument.wordprocessingml.document"},
    "cell":  {"extension": "xlsx", "documentType": "cell",
              "mime": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"},
    "slide": {"extension": "pptx", "documentType": "slide",
              "mime": "application/vnd.openxmlformats-officedocument.presentationml.presentation"},
}

# 扩展名 → 文件类型 反查
EXT_TO_FILE_TYPE = {v["extension"]: v["documentType"] for v in FILE_TYPE_CONFIG.values()}


def _detect_file_type_from_dir(doc_dir: Path) -> str:
    """从文档目录中检测实际文件类型"""
    for ft, cfg in FILE_TYPE_CONFIG.items():
        if (doc_dir / f"original.{cfg['extension']}").exists():
            return ft
    return "slide"  # 默认


def get_document_file_path(document_id: int, department_code: str = None, file_type: str = None) -> Path:
    """
    获取文档的实际文件路径
    
    Args:
        document_id: 文档 ID
        department_code: 部门代码
        file_type: 文件类型 "word"/"cell"/"slide"，为 None 时自动检测
    """
    if department_code:
        doc_dir = _get_onlyoffice_dir() / f"{department_code}data" / f"doc_{document_id}"
    else:
        doc_dir = _get_onlyoffice_dir() / f"doc_{document_id}"
    doc_dir.mkdir(parents=True, exist_ok=True)
    
    if file_type is None:
        file_type = _detect_file_type_from_dir(doc_dir)
    
    cfg = FILE_TYPE_CONFIG.get(file_type, FILE_TYPE_CONFIG["slide"])
    return doc_dir / f"original.{cfg['extension']}"


def get_document_history_dir(document_id: int, department_code: str = None) -> Path:
    """获取文档历史版本目录"""
    if department_code:
        hist_dir = _get_onlyoffice_dir() / f"{department_code}data" / f"doc_{document_id}" / "history"
    else:
        hist_dir = _get_onlyoffice_dir() / f"doc_{document_id}" / "history"
    hist_dir.mkdir(parents=True, exist_ok=True)
    return hist_dir


# ─────────────────────────────────────────────
# Document Key 管理（版本控制）
# ─────────────────────────────────────────────
def generate_document_key(document_id: int) -> str:
    """
    生成文档唯一 key（每次编辑保存后需要新 key）
    OnlyOffice 用 key 来判断文档是否需要重新加载
    """
    # 使用 document_id + 时间戳 生成唯一 key
    raw = f"doc_{document_id}_{int(time.time())}_{uuid.uuid4().hex[:8]}"
    return hashlib.md5(raw.encode()).hexdigest()


def save_document_key(document_id: int, key: str):
    """保存文档当前 key 到文件"""
    doc_dir = _get_onlyoffice_dir() / f"doc_{document_id}"
    doc_dir.mkdir(parents=True, exist_ok=True)
    key_file = doc_dir / "current_key.txt"
    key_file.write_text(key)


def load_document_key(document_id: int) -> str:
    """加载文档当前 key，不存在则生成新的"""
    key_file = _get_onlyoffice_dir() / f"doc_{document_id}" / "current_key.txt"
    if key_file.exists():
        return key_file.read_text().strip()
    # 首次访问，生成新 key
    key = generate_document_key(document_id)
    save_document_key(document_id, key)
    return key


# ─────────────────────────────────────────────
# 文件 URL 生成
# ─────────────────────────────────────────────
def get_document_download_url(document_id: int, department_code: str = None) -> str:
    """
    生成文档下载 URL（供 OnlyOffice Server 访问）
    
    这个 URL 必须是 OnlyOffice Document Server 能访问到的地址
    """
    # 使用 host.docker.internal 让 Docker 容器访问宿主机
    base_url = f"http://host.docker.internal:8000"
    return f"{base_url}/api/documents/onlyoffice-file/{document_id}"


# ─────────────────────────────────────────────
# JWT 签名
# ─────────────────────────────────────────────
def sign_token(payload: Dict[str, Any]) -> str:
    """使用 JWT 密钥签名配置"""
    return jwt.encode(payload, settings.ONLYOFFICE_JWT_SECRET, algorithm="HS256")


def verify_token(token: str) -> Dict[str, Any]:
    """验证 JWT token"""
    return jwt.decode(token, settings.ONLYOFFICE_JWT_SECRET, algorithms=["HS256"])


# ─────────────────────────────────────────────
# 编辑器配置生成
# ─────────────────────────────────────────────
def generate_editor_config(
    document_id: int,
    title: str,
    user_id: int,
    user_name: str,
    is_admin: bool = False,
    department_code: str = None,
    mode: str = "edit",  # "edit" / "view" / "comment"
    file_type: str = None,  # "word" / "cell" / "slide"，None 时自动检测
) -> Dict[str, Any]:
    """
    生成 OnlyOffice 编辑器配置
    
    Args:
        document_id: 文档 ID
        title: 文档标题
        user_id: 用户 ID
        user_name: 用户名称
        is_admin: 是否管理员
        department_code: 部门代码
        mode: 编辑模式 "edit" / "view" / "comment"
        file_type: 文件类型 "word"/"cell"/"slide"，None 时自动检测
    
    Returns:
        完整的编辑器配置 dict（前端直接传给 DocsAPI）
    """
    # 自动检测文件类型
    if file_type is None:
        if department_code:
            doc_dir = _get_onlyoffice_dir() / f"{department_code}data" / f"doc_{document_id}"
        else:
            doc_dir = _get_onlyoffice_dir() / f"doc_{document_id}"
        file_type = _detect_file_type_from_dir(doc_dir)
    
    ft_cfg = FILE_TYPE_CONFIG.get(file_type, FILE_TYPE_CONFIG["slide"])
    extension = ft_cfg["extension"]
    doc_type = ft_cfg["documentType"]
    
    doc_key = load_document_key(document_id)
    file_url = get_document_download_url(document_id, department_code)
    callback_url = settings.ONLYOFFICE_CALLBACK_URL
    
    # 根据模式决定编辑权限
    can_edit = mode == "edit" and is_admin
    can_comment = mode in ("edit", "comment")
    # comment 模式需要显示编辑器界面（工具栏、评论面板），但内容只读
    can_interact = can_edit or can_comment
    
    config = {
        "document": {
            "fileType": extension,
            "key": doc_key,
            "title": f"{title}.{extension}",
            "url": file_url,
            "permissions": {
                "download": can_edit,
                "edit": can_edit,
                "print": can_edit,
                "review": can_edit or can_comment,  # Word 批注需要 review 权限
                "comment": can_comment,
                "fillForms": can_comment,
                "modifyFilter": can_edit,
                "modifyContentControl": can_edit,
                "copy": can_edit,
            }
        },
        "documentType": doc_type,
        "editorConfig": {
            "callbackUrl": callback_url if can_interact else "",
            # comment 模式用 "edit" 打开（显示工具栏和评论面板），但 permissions.edit=False 保证只读
            "mode": "edit" if can_interact else "view",
            "lang": "zh-CN",
            "user": {
                "id": str(user_id),
                "name": user_name,
            },
            "customization": {
                "autosave": can_edit or can_comment,
                "comments": can_comment,
                # comment 模式显示完整界面（工具栏、评论面板）
                "compactHeader": not can_interact,
                "compactToolbar": not can_interact,
                "feedback": False,
                "forcesave": can_edit,
                "help": False,
                "hideRightMenu": not can_interact,
                "hideRulers": not can_interact,
                "logo": {
                    "image": "",
                    "imageEmbedded": "",
                    "url": "",
                },
                "toolbarNoTabs": not can_interact,
                "uiTheme": "theme-light",
                # 查看模式下显示幻灯片缩略图导航
                "slideShow": True,
            },
        },
        # 嵌入文档信息用于回调
        "_doc_meta": {
            "document_id": document_id,
            "department_code": department_code,
        }
    }
    
    # JWT 签名
    token = sign_token(config)
    config["token"] = token
    
    return config


# ─────────────────────────────────────────────
# 保存回调处理
# ─────────────────────────────────────────────
def handle_callback(
    status: int,
    url: Optional[str],
    document_id: int,
    department_code: str = None,
    history: Optional[Dict] = None,
    changesurl: Optional[str] = None,
    users: Optional[list] = None,
) -> Dict[str, Any]:
    """
    处理 OnlyOffice Document Server 的回调
    
    OnlyOffice 回调状态码：
    - 0: 无错误
    - 1: 文档密钥错误（需要重新构建）
    - 2: 文档已准备好保存（关闭编辑器时）
    - 3: 文档保存出错
    - 4: 文档关闭，无修改
    - 6: 文档正在编辑中（强制保存）
    - 7: 强制保存出错
    - 8: 强制保存成功
    
    当 status == 2 或 6 或 8 时，url 字段包含修改后的文档下载地址
    """
    print(f"[OnlyOffice Callback] status={status}, doc_id={document_id}, url={url}")
    
    result = {"error": 0}  # 默认成功响应
    
    if status in (2, 6, 8):
        # 文档需要保存
        if url:
            try:
                _download_and_save(url, document_id, department_code)
                # 更新文档 key（仅 status=2 时，因为文档已关闭）
                if status == 2:
                    new_key = generate_document_key(document_id)
                    save_document_key(document_id, new_key)
                    print(f"[OnlyOffice Callback] 文档 {document_id} 已保存，新 key: {new_key}")
            except Exception as e:
                print(f"[OnlyOffice Callback] 保存失败: {e}")
                result["error"] = -1
        else:
            print(f"[OnlyOffice Callback] status={status} 但无下载 URL")
            result["error"] = -1
    
    elif status == 4:
        # 文档关闭无修改
        print(f"[OnlyOffice Callback] 文档 {document_id} 关闭，无修改")
    
    elif status == 3 or status == 7:
        # 保存出错
        print(f"[OnlyOffice Callback] 文档 {document_id} 保存出错 (status={status})")
        result["error"] = -1
    
    return result


def _download_and_save(url: str, document_id: int, department_code: str = None):
    """从 OnlyOffice 下载修改后的文档并保存"""
    import urllib.request
    
    file_path = get_document_file_path(document_id, department_code)
    
    # 备份当前版本到历史
    if file_path.exists():
        history_dir = get_document_history_dir(document_id, department_code)
        timestamp = int(time.time())
        ext = file_path.suffix  # 使用实际扩展名（.pptx/.docx/.xlsx）
        backup_path = history_dir / f"v_{timestamp}{ext}"
        shutil.copy2(file_path, backup_path)
        # 只保留最近 MAX_DOCUMENT_VERSIONS 个版本
        _cleanup_old_versions(history_dir)
    
    # 下载新版本
    temp_path = file_path.with_suffix(".tmp")
    try:
        urllib.request.urlretrieve(url, str(temp_path))
        # 验证下载成功
        if temp_path.exists() and temp_path.stat().st_size > 0:
            if file_path.exists():
                file_path.unlink()
            temp_path.rename(file_path)
            print(f"[OnlyOffice Callback] 文档已保存: {file_path}")
        else:
            raise RuntimeError("下载的文件为空")
    except Exception:
        if temp_path.exists():
            temp_path.unlink()
        raise


def list_document_versions(document_id: int, department_code: str = None) -> list:
    """列出文档的所有历史版本（按时间倒序）"""
    history_dir = get_document_history_dir(document_id, department_code)
    versions = []
    # 匹配所有 Office 文件类型：v_{timestamp}.pptx / .docx / .xlsx
    for f in sorted(history_dir.glob("v_*.*"), key=lambda p: p.stat().st_mtime, reverse=True):
        if f.suffix not in ('.pptx', '.docx', '.xlsx'):
            continue
        name = f.stem  # v_1234567890
        ts_str = name[2:]  # 去掉 "v_" 前缀
        try:
            ts = int(ts_str)
            from datetime import datetime
            dt = datetime.fromtimestamp(ts)
            versions.append({
                "timestamp": ts,
                "filename": f.name,
                "size": f.stat().st_size,
                "created_at": dt.strftime("%Y-%m-%d %H:%M:%S"),
            })
        except (ValueError, OSError):
            continue
    return versions


def restore_document_version(document_id: int, timestamp: int, department_code: str = None) -> bool:
    """恢复文档到指定历史版本"""
    history_dir = get_document_history_dir(document_id, department_code)
    current_file = get_document_file_path(document_id, department_code)
    
    # 查找匹配 timestamp 的版本文件（自动检测扩展名）
    version_file = None
    for ext in ('.pptx', '.docx', '.xlsx'):
        candidate = history_dir / f"v_{timestamp}{ext}"
        if candidate.exists():
            version_file = candidate
            break
    
    if not version_file:
        raise FileNotFoundError(f"版本文件不存在: v_{timestamp}.*")
    
    # 备份当前版本到历史（如果当前文件存在）
    if current_file.exists():
        now_ts = int(time.time())
        backup_path = history_dir / f"v_{now_ts}{current_file.suffix}"
        shutil.copy2(current_file, backup_path)
        print(f"[OnlyOffice] 恢复前备份当前版本: v_{now_ts}{current_file.suffix}")
    
    # 复制历史版本覆盖当前文件
    shutil.copy2(version_file, current_file)
    
    # 生成新的 document key（让 OnlyOffice 重新加载）
    new_key = generate_document_key(document_id)
    save_document_key(document_id, new_key)
    
    # 清理多余版本
    _cleanup_old_versions(history_dir)
    
    print(f"[OnlyOffice] 文档 {document_id} 已恢复到版本 v_{timestamp}, 新 key: {new_key}")
    return True


def _cleanup_old_versions(history_dir: Path):
    """清理旧版本，只保留最近 N 个"""
    versions = sorted(
        [f for f in history_dir.glob("v_*.*") if f.suffix in ('.pptx', '.docx', '.xlsx')],
        key=lambda p: p.stat().st_mtime, reverse=True
    )
    max_versions = settings.MAX_DOCUMENT_VERSIONS
    for old_file in versions[max_versions:]:
        old_file.unlink()
        print(f"[OnlyOffice] 清理旧版本: {old_file.name}")
