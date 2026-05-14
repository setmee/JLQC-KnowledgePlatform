"""
幻灯片转换主模块 - PPTX → PDF → 图片 + 文本坐标
"""
import os
import tempfile
import shutil
from pathlib import Path
from typing import Dict, Any, Optional

from .pptx_to_pdf import pptx_to_pdf
from .pdf_to_slides import pdf_to_slides


def _get_slides_output_dir(department_code: str, document_id: int) -> str:
    """根据部门代码和文档ID生成幻灯片图片输出目录"""
    from app.config import settings
    base_dir = Path(settings.UPLOAD_DIR)
    if department_code:
        slides_dir = base_dir / f"{department_code}data" / "slides" / f"doc_{document_id}"
    else:
        slides_dir = base_dir / "slides" / f"doc_{document_id}"
    slides_dir.mkdir(parents=True, exist_ok=True)
    return str(slides_dir)


def convert_pptx_to_slides(
    pptx_path: str,
    output_dir: str = None,
    department_code: str = None,
    document_id: int = None,
    dpi: int = 200,
    image_format: str = "png",
    keep_pdf: bool = False
) -> Dict[str, Any]:
    """
    将 PPTX 文件转换为幻灯片数据（图片 + 文本坐标）
    
    完整流程: PPTX → PDF → 高清图片 + 文本块坐标
    
    Args:
        pptx_path: PPTX 文件路径
        output_dir: 输出目录（用于保存图片），如未提供则根据 document_id 自动生成
        department_code: 部门代码（用于 URL 路径前缀）
        document_id: 文档ID（用于自动生成输出目录）
        dpi: 图片分辨率 DPI（默认200）
        image_format: 图片格式 png/jpeg
        keep_pdf: 是否保留中间 PDF 文件
    
    Returns:
        dict: {
            "format_version": 2,
            "total_pages": N,
            "pages": [
                {
                    "page_index": 0,
                    "image": "/uploads/.../page_0.png",
                    "width": 1920,
                    "height": 1080,
                    "texts": [{"text": "...", "x": ..., "y": ..., "w": ..., "h": ...}]
                }
            ]
        }
    """
    pptx_path = str(Path(pptx_path).resolve())
    if not os.path.isfile(pptx_path):
        raise FileNotFoundError(f"PPTX 文件不存在: {pptx_path}")
    
    # 自动生成输出目录
    if not output_dir:
        if not document_id:
            raise ValueError("必须提供 output_dir 或 document_id")
        output_dir = _get_slides_output_dir(department_code, document_id)
    
    # 创建输出目录
    os.makedirs(output_dir, exist_ok=True)
    
    # 创建临时目录用于中间 PDF
    temp_dir = tempfile.mkdtemp(prefix="slide_convert_")
    
    try:
        # Step 1: PPTX → PDF
        print(f"[SlideConverter] Step 1: PPTX → PDF")
        pdf_path = pptx_to_pdf(pptx_path, temp_dir)
        print(f"[SlideConverter] PDF 生成: {pdf_path}")
        
        # Step 2: PDF → 图片 + 文本坐标
        print(f"[SlideConverter] Step 2: PDF → Slides (DPI={dpi})")
        result = pdf_to_slides(
            pdf_path=pdf_path,
            output_dir=output_dir,
            department_code=department_code,
            dpi=dpi,
            image_format=image_format
        )
        
        # 可选：保留 PDF
        if keep_pdf:
            pdf_name = Path(pdf_path).name
            dest_pdf = os.path.join(output_dir, pdf_name)
            shutil.copy2(pdf_path, dest_pdf)
            result["pdf_file"] = dest_pdf
            print(f"[SlideConverter] PDF 已保留: {dest_pdf}")
        
        print(f"[SlideConverter] 转换完成: {result['total_pages']} 页")
        return result
        
    finally:
        # 清理临时目录
        try:
            shutil.rmtree(temp_dir, ignore_errors=True)
        except Exception:
            pass