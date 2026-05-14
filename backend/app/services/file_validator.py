import os
import io
import uuid
from fastapi import UploadFile, HTTPException
from werkzeug.utils import secure_filename
from PIL import Image
from app.config import settings


def _safe_filename_with_chinese(filename):
    """安全文件名处理，兼容中文文件名
    
    secure_filename 会剥离非ASCII字符（如中文），导致纯中文文件名变为空。
    此函数在 secure_filename 结果无效时，使用 UUID 生成安全文件名 + 保留原始扩展名。
    
    Args:
        filename: 原始文件名
        
    Returns:
        str: 安全的文件名
    """
    # 从原始文件名提取扩展名（保留原始大小写，后续统一处理）
    original_ext = os.path.splitext(filename)[1] if filename else ''
    
    safe = secure_filename(filename)
    
    # 情况1: secure_filename 返回空字符串（纯中文/纯非ASCII文件名）
    # 情况2: secure_filename 返回 ".png"（中文部分被剥除，只剩扩展名前缀）
    if not safe or safe.startswith('.'):
        base = uuid.uuid4().hex[:12]
        return f"{base}{original_ext}"
    
    # 正常情况：secure_filename 返回了有效文件名，确保扩展名保留
    safe_ext = os.path.splitext(safe)[1]
    if not safe_ext and original_ext:
        safe = f"{safe}{original_ext}"
    
    return safe


# 文件 Magic Bytes 签名表（用于验证文件真实类型）
MAGIC_SIGNATURES = {
    b'%PDF': 'application/pdf',                    # PDF
    b'PK\x03\x04': 'application/zip',              # ZIP (PPTX/DOCX/XLSX 都是 ZIP 包)
    b'\xd0\xcf\x11\xe0': 'application/msword',     # OLE2 (DOC/XLS/PPT 旧格式)
    b'\x89PNG': 'image/png',                        # PNG
    b'\xff\xd8\xff': 'image/jpeg',                  # JPEG
    b'GIF8': 'image/gif',                           # GIF
    b'RIFF': None,                                   # RIFF (WebP 等)
}

# 扩展名与 MIME 类型的对应关系
EXT_TO_MIME = {
    '.pdf': 'application/pdf',
    '.pptx': 'application/zip',       # PPTX 本质是 ZIP
    '.ppt': 'application/msword',     # OLE2 格式
    '.docx': 'application/zip',
    '.doc': 'application/msword',
    '.xlsx': 'application/zip',
    '.xls': 'application/msword',
    '.jpg': 'image/jpeg',
    '.jpeg': 'image/jpeg',
    '.png': 'image/png',
    '.gif': 'image/gif',
    '.webp': 'image/webp',
}


def _detect_file_type(content: bytes) -> str | None:
    """通过 Magic Bytes 检测文件真实类型"""
    for magic, mime in MAGIC_SIGNATURES.items():
        if content[:len(magic)] == magic:
            return mime
    return None


class SecureFileValidator:
    """增强的文件验证器"""
    
    @classmethod
    async def validate_image(cls, file: UploadFile) -> dict:
        """
        验证图片文件
        
        Args:
            file: 上传的文件对象
        
        Returns:
            dict: 包含文件信息的字典
        """
        # 1. 文件名安全清理（兼容中文）
        safe_filename = _safe_filename_with_chinese(file.filename)
        
        # 2. 检查扩展名
        ext = os.path.splitext(safe_filename)[1].lower()
        if ext not in settings.ALLOWED_IMAGE_EXTENSIONS:
            raise HTTPException(
                400,
                f"不支持的图片格式，允许的类型：{settings.ALLOWED_IMAGE_EXTENSIONS}"
            )
        
        # 3. 读取全部内容用于验证
        content = await file.read()
        
        # 4. 使用PIL验证图片
        try:
            img = Image.open(io.BytesIO(content))
            img.verify()
            detected_mime = Image.MIME.get(img.format, 'image/unknown')
        except Exception:
            raise HTTPException(400, "无效的图片文件")
        
        # 5. 检查文件大小
        file_size = len(content)
        if file_size > settings.MAX_IMAGE_SIZE:
            raise HTTPException(
                400,
                f"图片大小超过限制（最大{settings.MAX_IMAGE_SIZE // (1024*1024)}MB）"
            )
        
        file.file.seek(0)
        
        return {
            'safe_filename': safe_filename,
            'detected_mime': detected_mime,
            'file_size': file_size,
            'extension': ext,
            'is_safe': True
        }
    
    @classmethod
    async def validate_document(cls, file: UploadFile) -> dict:
        """
        验证文档文件（含 Magic Bytes 校验，防止文件类型伪装）
        
        Args:
            file: 上传的文件对象
        
        Returns:
            dict: 包含文件信息的字典
        """
        # 1. 文件名安全清理（兼容中文）
        safe_filename = _safe_filename_with_chinese(file.filename)
        
        # 2. 检查扩展名（白名单）
        ext = os.path.splitext(safe_filename)[1].lower()
        if ext not in settings.ALLOWED_DOC_EXTENSIONS:
            raise HTTPException(
                400,
                f"不支持的文档格式，允许的类型：{', '.join(sorted(settings.ALLOWED_DOC_EXTENSIONS))}"
            )
        
        # 3. 读取文件头进行 Magic Bytes 校验
        header = await file.read(16)
        if len(header) < 4:
            raise HTTPException(400, "文件内容为空或过小")
        
        detected_mime = _detect_file_type(header)
        expected_mime = EXT_TO_MIME.get(ext)
        
        # 验证文件真实类型是否匹配扩展名
        if detected_mime and expected_mime:
            if detected_mime != expected_mime:
                # 特殊情况：PPTX/DOCX/XLSX 都是 ZIP 格式
                zip_based = {'.pptx', '.docx', '.xlsx'}
                if not (detected_mime == 'application/zip' and ext in zip_based):
                    raise HTTPException(
                        400,
                        f"文件类型不匹配：扩展名为 {ext}，但文件内容不是该类型"
                    )
        elif not detected_mime:
            raise HTTPException(400, "无法识别的文件类型，请检查文件是否损坏")
        
        # 4. 检查文件大小
        file_size = len(header)
        chunk = await file.read(8192)
        while chunk:
            file_size += len(chunk)
            if file_size > settings.MAX_DOCUMENT_SIZE:
                raise HTTPException(
                    400,
                    f"文档大小超过限制（最大{settings.MAX_DOCUMENT_SIZE // (1024*1024)}MB）"
                )
            chunk = await file.read(8192)
        
        file.file.seek(0)
        
        return {
            'safe_filename': safe_filename,
            'detected_mime': detected_mime,
            'file_size': file_size,
            'extension': ext,
            'is_safe': True
        }
    
    @classmethod
    async def validate_pdf(cls, file: UploadFile) -> dict:
        """
        验证PDF文件（用于超链接PDF上传）
        
        Args:
            file: 上传的文件对象
        
        Returns:
            dict: 包含文件信息的字典
        """
        # 1. 文件名安全清理（兼容中文）
        safe_filename = _safe_filename_with_chinese(file.filename)
        
        # 2. 检查扩展名
        ext = os.path.splitext(safe_filename)[1].lower()
        if ext != '.pdf':
            raise HTTPException(400, "仅支持PDF格式文件")
        
        # 3. 检查文件头（PDF文件以 %PDF 开头）
        header = await file.read(5)
        if header[:4] != b'%PDF':
            raise HTTPException(400, "无效的PDF文件")
        
        # 4. 检查文件大小
        file_size = 5  # 已读取5字节
        chunk = await file.read(8192)
        while chunk:
            file_size += len(chunk)
            if file_size > settings.MAX_PDF_SIZE:
                raise HTTPException(
                    400,
                    f"PDF文件大小超过限制（最大{settings.MAX_PDF_SIZE // (1024*1024)}MB）"
                )
            chunk = await file.read(8192)
        file_size += 0  # 已计入header
        
        file.file.seek(0)
        
        return {
            'safe_filename': safe_filename,
            'original_filename': file.filename,  # 保留原始文件名用于显示
            'file_size': file_size,
            'extension': ext,
            'is_safe': True
        }
