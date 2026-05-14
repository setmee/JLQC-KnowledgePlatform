"""
PPTX → PDF 转换模块
使用 LibreOffice headless 模式将 PPTX 转换为 PDF
"""
import subprocess
import os
import shutil
from pathlib import Path
from typing import Optional


def find_libreoffice() -> Optional[str]:
    """查找 LibreOffice 可执行文件路径"""
    # 常见安装路径
    common_paths = [
        r"C:\Program Files\LibreOffice\program\soffice.exe",
        r"C:\Program Files (x86)\LibreOffice\program\soffice.exe",
    ]
    for p in common_paths:
        if os.path.isfile(p):
            return p
    
    # 尝试从 PATH 查找
    soffice = shutil.which("soffice")
    if soffice:
        return soffice
    
    return None


def pptx_to_pdf(pptx_path: str, output_dir: str = None) -> str:
    """
    将 PPTX 文件转换为 PDF
    
    Args:
        pptx_path: PPTX 文件路径
        output_dir: 输出目录（默认与 PPTX 同目录）
    
    Returns:
        str: 生成的 PDF 文件路径
    
    Raises:
        FileNotFoundError: LibreOffice 未安装
        RuntimeError: 转换失败
    """
    soffice_path = find_libreoffice()
    if not soffice_path:
        raise FileNotFoundError(
            "LibreOffice 未安装。请安装 LibreOffice: https://www.libreoffice.org/download/"
        )
    
    pptx_path = str(Path(pptx_path).resolve())
    if not os.path.isfile(pptx_path):
        raise FileNotFoundError(f"PPTX 文件不存在: {pptx_path}")
    
    # 输出目录
    if output_dir is None:
        output_dir = str(Path(pptx_path).parent)
    output_dir = str(Path(output_dir).resolve())
    os.makedirs(output_dir, exist_ok=True)
    
    # LibreOffice headless 转换命令
    # 使用Impress PDF导出（impress_pdf_Export）而非Writer的（writer_pdf_Export）
    # 因为PPTX是演示文稿格式，必须使用Impress的导出过滤器才能正确渲染：
    #   - 幻灯片背景、母版版式
    #   - 演示文稿动画效果（作为静态渲染）
    #   - 形状、渐变、阴影等特效
    #   - 文本框定位和排版
    #
    # 导出参数说明：
    #   Quality: 100（最高JPEG质量）
    #   MaxImageResolution: 300（保持图片清晰度）
    #   EmbedFonts: 嵌入字体避免替换导致的排版变化
    #   EmbedStandardFonts: 嵌入标准字体
    pdf_export_filter = (
        'pdf:impress_pdf_Export:'
        '{"Quality":{"type":"long","value":"100"},'
        '"MaxImageResolution":{"type":"long","value":"300"},'
        '"EmbedFonts":{"type":"boolean","value":"true"},'
        '"EmbedStandardFonts":{"type":"boolean","value":"true"}}'
    )
    
    cmd = [
        soffice_path,
        '--headless',
        '--norestore',
        '--nologo',
        '--convert-to', pdf_export_filter,
        '--outdir', output_dir,
        pptx_path
    ]
    
    print(f"[PPTX→PDF] 执行命令: soffice --headless --convert-to pdf:impress_pdf_Export (含字体嵌入+质量优化)")
    
    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=120,  # 2分钟超时
            cwd=output_dir
        )
        
        if result.returncode != 0:
            error_msg = result.stderr or result.stdout or "未知错误"
            raise RuntimeError(f"LibreOffice 转换失败 (code={result.returncode}): {error_msg}")
        
        # 检查生成的 PDF 文件
        pptx_name = Path(pptx_path).stem
        pdf_path = os.path.join(output_dir, f"{pptx_name}.pdf")
        
        if not os.path.isfile(pdf_path):
            # 尝试查找可能的输出文件
            pdf_files = list(Path(output_dir).glob("*.pdf"))
            if pdf_files:
                pdf_path = str(pdf_files[0])
            else:
                raise RuntimeError(f"PDF 文件未生成，预期路径: {pdf_path}")
        
        print(f"[PPTX→PDF] 转换成功: {pdf_path}")
        return pdf_path
        
    except subprocess.TimeoutExpired:
        raise RuntimeError("LibreOffice 转换超时（120秒）")
    except Exception as e:
        if isinstance(e, RuntimeError):
            raise
        raise RuntimeError(f"LibreOffice 转换异常: {str(e)}")