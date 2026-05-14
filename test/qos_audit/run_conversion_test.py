"""
阶段2: 对QOS1.0-定稿PPTX运行V2转换管线 (PPTX→PDF→图片+文本坐标)
输出: conversion_result.json - 包含每页图片路径和文本块坐标
"""
import sys
import io
import json
import os

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
sys.path.insert(0, r'd:\DevelopmentRequirements\demo4\demo4\backend')

from app.services.slide_converter.pptx_to_pdf import pptx_to_pdf
from app.services.slide_converter.pdf_to_slides import pdf_to_slides

PPTX_PATH = r'd:\DevelopmentRequirements\demo4\QOS1.0-定稿-1(1).pptx'
OUTPUT_DIR = r'd:\DevelopmentRequirements\demo4\demo4\test\qos_audit\slides_output_v2'
RESULT_PATH = r'd:\DevelopmentRequirements\demo4\demo4\test\qos_audit\conversion_result_v2.json'


def find_libreoffice():
    """查找 LibreOffice"""
    common_paths = [
        r"C:\Program Files\LibreOffice\program\soffice.exe",
        r"C:\Program Files (x86)\LibreOffice\program\soffice.exe",
    ]
    for p in common_paths:
        if os.path.isfile(p):
            return p
    import shutil
    soffice = shutil.which("soffice")
    if soffice:
        return soffice
    return None


def pptx_to_pdf(pptx_path, output_dir):
    """PPTX → PDF"""
    import subprocess
    soffice_path = find_libreoffice()
    if not soffice_path:
        raise FileNotFoundError("LibreOffice 未安装")
    
    cmd = [
        soffice_path,
        '--headless',
        '--convert-to', 'pdf',
        '--outdir', output_dir,
        pptx_path
    ]
    
    print(f"[PPTX→PDF] 执行转换...")
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=300, cwd=output_dir)
    
    if result.returncode != 0:
        raise RuntimeError(f"LibreOffice 转换失败: {result.stderr or result.stdout}")
    
    pptx_name = os.path.splitext(os.path.basename(pptx_path))[0]
    pdf_path = os.path.join(output_dir, f"{pptx_name}.pdf")
    
    if not os.path.isfile(pdf_path):
        pdf_files = [f for f in os.listdir(output_dir) if f.endswith('.pdf')]
        if pdf_files:
            pdf_path = os.path.join(output_dir, pdf_files[0])
        else:
            raise RuntimeError("PDF 文件未生成")
    
    print(f"[PPTX→PDF] 成功: {pdf_path}")
    return pdf_path


def pdf_to_slides(pdf_path, output_dir, dpi=200):
    """PDF → 图片 + 文本坐标"""
    import fitz  # PyMuPDF
    
    os.makedirs(output_dir, exist_ok=True)
    doc = fitz.open(pdf_path)
    pages = []
    
    zoom = dpi / 72.0
    mat = fitz.Matrix(zoom, zoom)
    
    print(f"[PDF→Slides] 处理 {len(doc)} 页, DPI={dpi}...")
    
    for page_idx in range(len(doc)):
        page = doc[page_idx]
        
        # 渲染图片
        pix = page.get_pixmap(matrix=mat, alpha=False)
        img_filename = f"page_{page_idx}.png"
        img_path = os.path.join(output_dir, img_filename)
        pix.save(img_path)
        
        img_width = pix.width
        img_height = pix.height
        
        # 提取文本块
        text_blocks = []
        blocks = page.get_text("dict", flags=fitz.TEXT_PRESERVE_WHITESPACE)["blocks"]
        
        for block in blocks:
            if block["type"] != 0:
                continue
            
            for line in block.get("lines", []):
                line_text = ""
                line_spans = []
                
                for span in line.get("spans", []):
                    text = span.get("text", "").strip()
                    if text:
                        line_text += text + " "
                        line_spans.append({
                            "text": span["text"],
                            "size": round(span.get("size", 12), 1),
                            "font": span.get("font", ""),
                            "color": span.get("color", 0),
                            "origin": list(span.get("origin", [0, 0])),
                            "bbox": list(span.get("bbox", [0, 0, 0, 0]))
                        })
                
                line_text = line_text.strip()
                if not line_text:
                    continue
                
                bbox = line.get("bbox", [0, 0, 0, 0])
                x = round(bbox[0] * zoom)
                y = round(bbox[1] * zoom)
                w = round((bbox[2] - bbox[0]) * zoom)
                h = round((bbox[3] - bbox[1]) * zoom)
                
                if w < 5 or h < 3:
                    continue
                
                text_blocks.append({
                    "text": line_text,
                    "x": x,
                    "y": y,
                    "w": w,
                    "h": h,
                    "spans": line_spans if line_spans else None
                })
        
        pages.append({
            "page_index": page_idx,
            "image": img_filename,
            "width": img_width,
            "height": img_height,
            "texts": text_blocks
        })
        
        if page_idx % 20 == 0:
            print(f"  处理第 {page_idx+1}/{len(doc)} 页, 文本块数: {len(text_blocks)}")
    
    doc.close()
    
    result = {
        "format_version": 2,
        "total_pages": len(pages),
        "dpi": dpi,
        "pages": pages
    }
    
    return result


def main():
    print(f"=== QOS1.0 V2转换管线测试 ===\n")
    
    # 创建输出目录
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    
    # Step 1: PPTX → PDF
    print(f"[Step 1] PPTX → PDF")
    pdf_path = pptx_to_pdf(PPTX_PATH, OUTPUT_DIR)
    
    # Step 2: PDF → Slides
    print(f"\n[Step 2] PDF → Slides")
    slides_result = pdf_to_slides(pdf_path, OUTPUT_DIR, dpi=200)
    
    # 保存结果
    print(f"\n[Step 3] 保存转换结果到: {RESULT_PATH}")
    with open(RESULT_PATH, 'w', encoding='utf-8') as f:
        json.dump(slides_result, f, ensure_ascii=False, indent=1)
    
    # 统计
    total_text_blocks = sum(len(p["texts"]) for p in slides_result["pages"])
    pages_with_texts = sum(1 for p in slides_result["pages"] if len(p["texts"]) > 0)
    pages_without_texts = sum(1 for p in slides_result["pages"] if len(p["texts"]) == 0)
    
    print(f"\n=== 转换完成 ===")
    print(f"  总页数: {slides_result['total_pages']}")
    print(f"  总文本块: {total_text_blocks}")
    print(f"  有文本的页: {pages_with_texts}")
    print(f"  无文本的页: {pages_without_texts}")
    print(f"  图片尺寸: {slides_result['pages'][0]['width']}x{slides_result['pages'][0]['height']}")
    
    file_size = os.path.getsize(RESULT_PATH)
    print(f"  结果文件大小: {file_size/1024:.1f} KB")
    
    # 页面文本块分布
    text_counts = [len(p["texts"]) for p in slides_result["pages"]]
    print(f"\n  文本块分布:")
    print(f"    最少: {min(text_counts)} 块/页")
    print(f"    最多: {max(text_counts)} 块/页")
    print(f"    平均: {sum(text_counts)/len(text_counts):.1f} 块/页")


if __name__ == '__main__':
    main()