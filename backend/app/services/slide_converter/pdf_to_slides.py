"""
PDF → 幻灯片数据模块
使用 PyMuPDF 提取每页的高清图片和文本坐标信息
支持文本块智能合并，减少碎片化
"""
import os
import json
import fitz  # PyMuPDF
from pathlib import Path
from typing import List, Dict, Any, Optional


def merge_text_blocks(text_blocks: List[Dict], line_gap_ratio: float = 1.8) -> List[Dict]:
    """
    智能合并相邻的文本行块，减少碎片化。
    
    合并规则：
    1. 垂直距离 < 行高 × line_gap_ratio（同一列中的相邻行）
    2. 水平位置有重叠或左对齐
    3. 字号相同或相近（差异 < 2pt）
    
    Args:
        text_blocks: 原始文本块列表（每行一个）
        line_gap_ratio: 行间距阈值倍数（默认1.8倍行高）
    
    Returns:
        合并后的文本块列表
    """
    if len(text_blocks) <= 1:
        return text_blocks
    
    # 按 y 坐标排序，y 相同则按 x 排序（从上到下，从左到右）
    blocks = sorted(text_blocks, key=lambda b: (b["y"], b["x"]))
    
    # 提取每个块的主字号
    def get_fontsize(block):
        if block.get("spans"):
            return block["spans"][0].get("size", 12)
        return 12
    
    # 贪心合并：从每个块开始，向下查找可合并的邻居
    used = [False] * len(blocks)
    result = []
    
    for i in range(len(blocks)):
        if used[i]:
            continue
        
        # 初始化合并组
        group_indices = [i]
        used[i] = True
        
        g_y_top = blocks[i]["y"]
        g_y_bottom = blocks[i]["y"] + blocks[i]["h"]
        g_x_left = blocks[i]["x"]
        g_x_right = blocks[i]["x"] + blocks[i]["w"]
        g_fontsize = get_fontsize(blocks[i])
        g_h = blocks[i]["h"]
        
        # 向后搜索可合并的块
        for j in range(i + 1, len(blocks)):
            if used[j]:
                continue
            
            bj = blocks[j]
            j_fontsize = get_fontsize(bj)
            j_y = bj["y"]
            j_h = bj["h"]
            j_left = bj["x"]
            j_right = bj["x"] + bj["w"]
            
            # 条件1: 字号相近
            if abs(j_fontsize - g_fontsize) > 2:
                continue
            
            # 条件2: 垂直距离检查
            avg_h = (g_h + j_h) / 2
            gap = j_y - g_y_bottom
            
            # 如果垂直距离太大，后面更远，直接break
            if gap > avg_h * line_gap_ratio:
                break
            
            # 如果有垂直重叠（同一行不同列），跳过
            if gap < -avg_h * 0.3:
                continue
            
            # 条件3: 水平位置有重叠或左对齐
            h_overlap = min(g_x_right, j_right) - max(g_x_left, j_left)
            if h_overlap > 0 or abs(j_left - g_x_left) < avg_h * 2:
                group_indices.append(j)
                used[j] = True
                # 更新组边界
                g_y_bottom = max(g_y_bottom, j_y + j_h)
                g_x_left = min(g_x_left, j_left)
                g_x_right = max(g_x_right, j_right)
                g_h = j_h  # 追踪最后一行的高度用于间距计算
        
        # 构建合并后的块
        if len(group_indices) == 1:
            result.append(blocks[group_indices[0]])
        else:
            texts = []
            min_x, min_y = float('inf'), float('inf')
            max_x, max_y = float('-inf'), float('-inf')
            all_spans = []
            
            for idx in group_indices:
                b = blocks[idx]
                texts.append(b["text"])
                min_x = min(min_x, b["x"])
                min_y = min(min_y, b["y"])
                max_x = max(max_x, b["x"] + b["w"])
                max_y = max(max_y, b["y"] + b["h"])
                if b.get("spans"):
                    all_spans.extend(b["spans"])
            
            result.append({
                "text": " ".join(texts),
                "x": round(min_x),
                "y": round(min_y),
                "w": round(max_x - min_x),
                "h": round(max_y - min_y),
                "spans": all_spans if all_spans else None
            })
    
    return result


def pdf_to_slides(
    pdf_path: str,
    output_dir: str,
    department_code: str = None,
    dpi: int = 300,
    image_format: str = "png",
    merge_blocks: bool = True
) -> Dict[str, Any]:
    """
    将 PDF 转换为幻灯片数据（图片 + 文本坐标）
    
    Args:
        pdf_path: PDF 文件路径
        output_dir: 输出目录（用于保存图片）
        department_code: 部门代码（用于 URL 路径前缀）
        dpi: 图片分辨率 DPI（默认200，平衡清晰度和文件大小）
        image_format: 图片格式 png/jpeg
        merge_blocks: 是否启用智能文本块合并（默认True）
    
    Returns:
        dict: {
            "format_version": 2,
            "pages": [
                {
                    "page_index": 0,
                    "image": "/uploads/SCdata/slides/doc_1/page_0.png",
                    "width": 1920,
                    "height": 1080,
                    "texts": [{"text": "...", "x": 100, "y": 50, "w": 500, "h": 40}]
                }
            ]
        }
    """
    pdf_path = str(Path(pdf_path).resolve())
    if not os.path.isfile(pdf_path):
        raise FileNotFoundError(f"PDF 文件不存在: {pdf_path}")
    
    os.makedirs(output_dir, exist_ok=True)
    
    doc = fitz.open(pdf_path)
    pages = []
    
    # URL 路径前缀
    if department_code:
        url_prefix = f"/uploads/{department_code}data/slides"
    else:
        url_prefix = "/uploads/slides"
    
    # 缩放因子：DPI / 72 (PDF默认72DPI)
    zoom = dpi / 72.0
    mat = fitz.Matrix(zoom, zoom)
    
    for page_idx in range(len(doc)):
        page = doc[page_idx]
        
        # 渲染页面为图片
        pix = page.get_pixmap(matrix=mat, alpha=False)
        img_filename = f"page_{page_idx}.{image_format}"
        img_path = os.path.join(output_dir, img_filename)
        
        if image_format == "jpeg":
            pix.save(img_path, jpg_quality=95)
        else:
            pix.save(img_path)
        
        img_width = pix.width
        img_height = pix.height
        
        # 提取文本块及坐标（行级别）
        raw_text_blocks = []
        blocks = page.get_text("dict", flags=fitz.TEXT_PRESERVE_WHITESPACE)["blocks"]
        
        for block in blocks:
            if block["type"] != 0:  # 仅文本块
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
                
                # 将 PDF 坐标转换为图片像素坐标
                bbox = line.get("bbox", [0, 0, 0, 0])
                x = round(bbox[0] * zoom)
                y = round(bbox[1] * zoom)
                w = round((bbox[2] - bbox[0]) * zoom)
                h = round((bbox[3] - bbox[1]) * zoom)
                
                # 过滤太小的文本块
                if w < 5 or h < 3:
                    continue
                
                raw_text_blocks.append({
                    "text": line_text,
                    "x": x,
                    "y": y,
                    "w": w,
                    "h": h,
                    "spans": line_spans if line_spans else None
                })
        
        # 智能合并文本块
        if merge_blocks and raw_text_blocks:
            text_blocks = merge_text_blocks(raw_text_blocks)
        else:
            text_blocks = raw_text_blocks
        
        page_data = {
            "page_index": page_idx,
            "image": f"{url_prefix}/{img_filename}",
            "width": img_width,
            "height": img_height,
            "texts": text_blocks
        }
        pages.append(page_data)
    
    doc.close()
    
    result = {
        "format_version": 2,
        "total_pages": len(pages),
        "pages": pages
    }
    
    total_raw = sum(len(p.get("texts", [])) for p in pages)
    print(f"[PDF→Slides] 转换完成: {len(pages)} 页, DPI={dpi}, "
          f"图片尺寸约 {pages[0]['width']}x{pages[0]['height'] if pages else 'N/A'}, "
          f"总文本块: {total_raw}")
    
    return result


def extract_page_image(
    pdf_path: str,
    page_index: int,
    output_path: str,
    dpi: int = 200
) -> Dict[str, Any]:
    """
    提取单页图片（按需提取，用于懒加载）
    
    Returns:
        dict: {"width": ..., "height": ..., "image": "..."}
    """
    doc = fitz.open(pdf_path)
    
    if page_index < 0 or page_index >= len(doc):
        doc.close()
        raise ValueError(f"页码超出范围: {page_index}, 总页数: {len(doc)}")
    
    page = doc[page_index]
    zoom = dpi / 72.0
    mat = fitz.Matrix(zoom, zoom)
    pix = page.get_pixmap(matrix=mat, alpha=False)
    pix.save(output_path)
    
    result = {
        "width": pix.width,
        "height": pix.height
    }
    
    doc.close()
    return result