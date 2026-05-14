"""
阶段1: 从QOS1.0-定稿PPTX中提取完整基准数据(Ground Truth)
输出: groundtruth.json - 包含所有页面的形状、文本、图片、位置等完整信息
"""
import sys
import io
import json
import os

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from collections import Counter

PPTX_PATH = r'd:\DevelopmentRequirements\demo4\QOS1.0-定稿-1(1).pptx'
OUTPUT_PATH = r'd:\DevelopmentRequirements\demo4\demo4\test\qos_audit\groundtruth.json'

EMU_TO_INCH = 914400.0
EMU_TO_PT = 12700.0


def get_shape_type_name(st):
    names = {
        1: 'AUTO_SHAPE', 6: 'GROUP', 7: 'GRAPHICAL_FRAME',
        9: 'LINE', 13: 'PICTURE', 14: 'PLACEHOLDER', 17: 'TEXT_BOX',
        19: 'LINE', 24: 'LEGACY_DIAGRAM', 31: 'TABLE',
    }
    return names.get(st, f'OTHER({st})')


def extract_text_info(shape):
    """提取形状中的文本及格式信息"""
    if not (hasattr(shape, 'has_text_frame') and shape.has_text_frame):
        return None
    
    tf = shape.text_frame
    paragraphs = []
    
    for para in tf.paragraphs:
        runs_info = []
        para_text = ""
        for run in para.runs:
            font = run.font
            run_info = {
                "text": run.text,
                "bold": font.bold,
                "italic": font.italic,
                "underline": font.underline,
            }
            if font.size:
                run_info["font_size_pt"] = round(font.size.pt, 1)
            if font.name:
                run_info["font_name"] = font.name
            try:
                if font.color and font.color.type is not None:
                    run_info["font_color"] = str(font.color.rgb)
            except:
                pass
            
            runs_info.append(run_info)
            para_text += run.text
        
        if para_text.strip() or runs_info:
            align = None
            try:
                align = para.alignment
            except:
                pass
            paragraphs.append({
                "text": para_text,
                "runs": runs_info,
                "alignment": str(align) if align else None
            })
    
    full_text = tf.text
    if not full_text.strip() and not paragraphs:
        return None
    
    return {
        "full_text": full_text,
        "paragraphs": paragraphs
    }


def extract_shape(shape, depth=0):
    """递归提取单个形状的完整信息"""
    try:
        st = shape.shape_type
    except:
        st = -1
    
    name = getattr(shape, 'name', 'unknown')
    type_name = get_shape_type_name(st)
    
    result = {
        "type": type_name,
        "type_id": st,
        "name": name,
        "depth": depth
    }
    
    # 位置和尺寸
    try:
        left = shape.left
        top = shape.top
        width = shape.width
        height = shape.height
        result["left_in"] = round(left / EMU_TO_INCH, 3)
        result["top_in"] = round(top / EMU_TO_INCH, 3)
        result["width_in"] = round(width / EMU_TO_INCH, 3)
        result["height_in"] = round(height / EMU_TO_INCH, 3)
        result["left_emu"] = left
        result["top_emu"] = top
        result["width_emu"] = width
        result["height_emu"] = height
    except:
        pass
    
    # 旋转
    try:
        rot = shape.rotation
        if rot:
            result["rotation"] = rot
    except:
        pass
    
    # AutoShape类型
    if st == 1:
        try:
            ast = shape.auto_shape_type
            result["auto_shape_type"] = str(ast)
        except:
            pass
    
    # 文本
    text_info = extract_text_info(shape)
    if text_info:
        result["text_info"] = text_info
    
    # 图片
    if st == 13:
        try:
            img = shape.image
            result["image"] = {
                "content_type": img.content_type,
                "size_bytes": len(img.blob)
            }
        except:
            pass
    
    # 表格
    if st == 31:
        try:
            tbl = shape.table
            rows = len(tbl.rows)
            cols = len(tbl.columns)
            cells = []
            for r in range(rows):
                row_cells = []
                for c in range(cols):
                    cell = tbl.cell(r, c)
                    row_cells.append(cell.text[:100])
                cells.append(row_cells)
            result["table"] = {
                "rows": rows,
                "cols": cols,
                "cells": cells
            }
        except Exception as e:
            result["table_error"] = str(e)
    
    # GROUP: 递归
    if st == 6:
        try:
            children = shape.shapes
            result["group_children_count"] = len(children)
            result["children"] = []
            for child in children:
                child_info = extract_shape(child, depth + 1)
                result["children"].append(child_info)
        except Exception as e:
            result["group_error"] = str(e)
    
    # GRAPHICAL_FRAME (SmartArt, Chart等)
    if st == 7:
        try:
            xml_str = shape._element.xml[:1000]
            if 'chart' in xml_str.lower():
                result["graphical_type"] = "Chart"
            elif 'dgm' in xml_str.lower():
                result["graphical_type"] = "SmartArt"
            else:
                result["graphical_type"] = "Unknown"
        except:
            pass
    
    # 效果检测
    try:
        xml_str = shape._element.xml
        effects = []
        if 'gradFill' in xml_str:
            effects.append("gradient_fill")
        if 'effectLst' in xml_str:
            effects.append("shadow_effect")
        if 'ln ' in xml_str or 'ln>' in xml_str:
            effects.append("has_border")
        if effects:
            result["effects"] = effects
    except:
        pass
    
    return result


def extract_slide_background(slide):
    """提取幻灯片背景信息"""
    try:
        bg_xml = slide.background._element.xml
        bg_info = {"raw": "detected"}
        if 'solidFill' in bg_xml:
            bg_info["type"] = "solid"
        elif 'gradFill' in bg_xml:
            bg_info["type"] = "gradient"
        elif 'blipFill' in bg_xml:
            bg_info["type"] = "image"
        else:
            bg_info["type"] = "inherited"
        return bg_info
    except:
        return {"type": "unknown"}


def main():
    print(f"[1/3] 加载PPTX文件: {PPTX_PATH}")
    prs = Presentation(PPTX_PATH)
    
    slide_width_in = prs.slide_width / EMU_TO_INCH
    slide_height_in = prs.slide_height / EMU_TO_INCH
    
    result = {
        "source_file": os.path.basename(PPTX_PATH),
        "slide_width_in": round(slide_width_in, 2),
        "slide_height_in": round(slide_height_in, 2),
        "total_slides": len(prs.slides),
        "pages": []
    }
    
    print(f"[2/3] 解析 {len(prs.slides)} 页幻灯片...")
    
    for si, slide in enumerate(prs.slides):
        if si % 20 == 0:
            print(f"  正在处理第 {si+1}/{len(prs.slides)} 页...")
        
        page_data = {
            "page_index": si,
            "page_number": si + 1,
            "shapes_count": len(slide.shapes),
            "background": extract_slide_background(slide),
            "shapes": []
        }
        
        for shape in slide.shapes:
            shape_info = extract_shape(shape, depth=0)
            page_data["shapes"].append(shape_info)
        
        # 统计本页摘要
        text_shapes = [s for s in page_data["shapes"] if "text_info" in s]
        image_shapes = [s for s in page_data["shapes"] if s["type"] == "PICTURE"]
        group_shapes = [s for s in page_data["shapes"] if s["type"] == "GROUP"]
        table_shapes = [s for s in page_data["shapes"] if s["type"] == "TABLE"]
        
        # 收集本页所有文本
        all_texts = []
        for s in text_shapes:
            t = s["text_info"]["full_text"].strip()
            if t:
                all_texts.append(t)
        
        page_data["summary"] = {
            "text_shapes": len(text_shapes),
            "image_shapes": len(image_shapes),
            "group_shapes": len(group_shapes),
            "table_shapes": len(table_shapes),
            "total_non_empty_text": len(all_texts),
            "all_text_joined": " ".join(all_texts)[:500] if all_texts else ""
        }
        
        result["pages"].append(page_data)
    
    # 全局统计
    total_shapes = sum(p["shapes_count"] for p in result["pages"])
    total_texts = sum(p["summary"]["total_non_empty_text"] for p in result["pages"])
    total_images = sum(p["summary"]["image_shapes"] for p in result["pages"])
    total_groups = sum(p["summary"]["group_shapes"] for p in result["pages"])
    total_tables = sum(p["summary"]["table_shapes"] for p in result["pages"])
    
    result["global_stats"] = {
        "total_shapes": total_shapes,
        "total_text_shapes": total_texts,
        "total_image_shapes": total_images,
        "total_group_shapes": total_groups,
        "total_table_shapes": total_tables
    }
    
    print(f"\n[3/3] 保存基准数据到: {OUTPUT_PATH}")
    with open(OUTPUT_PATH, 'w', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False, indent=1)
    
    file_size = os.path.getsize(OUTPUT_PATH)
    
    print(f"\n=== 提取完成 ===")
    print(f"  总页数: {result['total_slides']}")
    print(f"  总形状数: {total_shapes}")
    print(f"  含文本形状: {total_texts}")
    print(f"  图片形状: {total_images}")
    print(f"  组合形状: {total_groups}")
    print(f"  表格形状: {total_tables}")
    print(f"  输出文件大小: {file_size/1024:.1f} KB")


if __name__ == '__main__':
    main()