"""
PPT导入主模块 - 编排各子模块完成PPTX到fabric.js JSON的转换
"""
import io
import json
import uuid
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.enum.text import PP_ALIGN
from pptx.dml.color import RGBColor
from PIL import Image as PILImage

from app.config import settings
from .utils import NS, CANVAS_W, CANVAS_H, SLIDE_W, SLIDE_H
from .text_parser import _convert_textbox
from .image_parser import _convert_image
from .table_parser import _convert_table
from .ole_parser import _extract_embedded_files, _parse_slide_hyperlinks, _convert_ole_object
from .shape_parser import _convert_autoshape
from .shape_renderer import _convert_shape_as_image, _is_renderable_shape
from .line_parser import _convert_line
from .group_parser import _flatten_group
from .freeform_parser import _convert_freeform


def _extract_bg_color(slide) -> str:
    """从幻灯片XML中提取背景颜色
    
    查找 <p:bg> → <p:bgPr> → <a:solidFill> → <a:srgbClr>
    Returns hex color string or None
    """
    try:
        from lxml import etree
        ns = {
            'p': 'http://schemas.openxmlformats.org/presentationml/2006/main',
            'a': 'http://schemas.openxmlformats.org/drawingml/2006/main',
        }
        sld = slide._element
        bg = sld.find('p:cSld/p:bg', ns)
        if bg is None:
            return None
        # 查找 solidFill
        bg_pr = bg.find('p:bgPr', ns)
        if bg_pr is None:
            return None
        solid_fill = bg_pr.find('a:solidFill', ns)
        if solid_fill is None:
            return None
        srgb = solid_fill.find('a:srgbClr', ns)
        if srgb is not None:
            return f'#{srgb.get("val", "FFFFFF")}'
        # theme color
        scheme = solid_fill.find('a:schemeClr', ns)
        if scheme is not None:
            theme_colors = {
                'dk1': '#000000', 'lt1': '#FFFFFF',
                'dk2': '#44546A', 'lt2': '#E7E6E6',
                'accent1': '#5B9BD5', 'accent2': '#ED7D31',
                'accent3': '#A5A5A5', 'accent4': '#FFC000',
                'accent5': '#4472C4', 'accent6': '#70AD47',
            }
            val = scheme.get('val', '')
            return theme_colors.get(val, None)
    except Exception:
        pass
    return None


def _is_line_shape(shape) -> bool:
    """判断形状是否为LINE/连接线（通过XML标签 cxnSp 检测）"""
    try:
        tag = shape._element.tag
        return tag.endswith('}cxnSp') or 'cxnSp' in tag
    except Exception:
        return False


def pptx_to_fabric(pptx_path: str, department_code: str = None) -> dict:
    """
    将PPTX文件转换为fabric.js JSON格式
    
    Args:
        pptx_path: PPTX文件路径
        department_code: 部门代码（用于图片存储路径），如 SC, GY 等
    
    Returns:
        dict: fabric.js JSON数据，包含pages数组
    """
    prs = Presentation(pptx_path)
    
    # 获取实际幻灯片尺寸（EMU → 英寸），避免硬编码
    slide_w = prs.slide_width / 914400.0   # 1英寸 = 914400 EMU
    slide_h = prs.slide_height / 914400.0
    print(f"[PPTX导入] 幻灯片尺寸: {slide_w:.3f}\" × {slide_h:.3f}\" (默认13.333×7.5)")
    
    # 确定图片和文件保存目录
    if department_code:
        img_dir = Path(settings.UPLOAD_DIR) / f'{department_code}data' / 'img'
        files_dir = Path(settings.UPLOAD_DIR) / f'{department_code}data' / 'files'
    else:
        img_dir = Path(settings.UPLOAD_DIR) / 'img'
        files_dir = Path(settings.UPLOAD_DIR) / 'files'
    img_dir.mkdir(parents=True, exist_ok=True)
    files_dir.mkdir(parents=True, exist_ok=True)
    
    # 预解析PPTX中的嵌入文件和超链接关系
    embedded_files = _extract_embedded_files(pptx_path, files_dir, department_code)
    slide_hyperlinks = _parse_slide_hyperlinks(pptx_path)
    
    pages = []
    
    for slide_idx, slide in enumerate(prs.slides):
        page_data = {
            'version': '5.3.0',
            'objects': []
        }
        
        # 获取当前幻灯片的超链接映射 {rId: url/path}
        slide_hlinks = slide_hyperlinks.get(slide_idx, {})
        
        # 提取幻灯片背景色
        bg_color = _extract_bg_color(slide)
        if bg_color:
            page_data['background'] = bg_color
        
        # 处理形状（文本框、图片、表格等）
        for shape in slide.shapes:
            try:
                # LINE线条/连接线（通过XML标签检测）
                if _is_line_shape(shape):
                    obj = _convert_line(shape, slide_w, slide_h)
                    if obj:
                        page_data['objects'].append(obj)
                # 表格优先判断
                elif shape.has_table:
                    obj = _convert_table(shape, slide_w, slide_h)
                    if obj:
                        page_data['objects'].append(obj)
                # 组形状 - 递归展平子形状
                elif shape.shape_type == 6:  # GROUP
                    group_objects = _flatten_group(
                        shape, slide_hlinks, embedded_files, img_dir, files_dir,
                        department_code, slide_w, slide_h
                    )
                    page_data['objects'].extend(group_objects)
                # 自由曲线形状
                elif shape.shape_type == 5:  # FREEFORM
                    obj = _convert_freeform(
                        shape, slide_hlinks, embedded_files, files_dir,
                        department_code, slide_w, slide_h
                    )
                    if obj:
                        page_data['objects'].append(obj)
                # 矩形/椭圆/其他AutoShape
                elif shape.shape_type == 1:  # AUTO_SHAPE
                    obj = _convert_autoshape(shape, slide_w, slide_h)
                    if obj:
                        page_data['objects'].append(obj)
                        # BUG FIX: rect/oval也可能含文字，需要额外添加文本框
                        if hasattr(shape, 'text_frame') and shape.has_text_frame:
                            txt = shape.text.strip() if shape.text else ''
                            if txt:
                                txt_obj = _convert_textbox(shape, slide_hlinks, embedded_files, files_dir, department_code, slide_w, slide_h)
                                if txt_obj:
                                    page_data['objects'].append(txt_obj)
                    else:
                        # 不是rect/oval，尝试渲染为图片（DONUT/TRIANGLE/STAR等）
                        img_obj = _convert_shape_as_image(
                            shape, img_dir, department_code, slide_w, slide_h)
                        if img_obj:
                            page_data['objects'].append(img_obj)
                        # 如果形状含文本，额外添加文本框
                        if hasattr(shape, 'text_frame') and shape.has_text_frame:
                            txt = shape.text.strip() if shape.text else ''
                            if txt:
                                txt_obj = _convert_textbox(shape, slide_hlinks, embedded_files, files_dir, department_code, slide_w, slide_h)
                                if txt_obj:
                                    page_data['objects'].append(txt_obj)
                elif shape.has_text_frame:
                    # 文本框（可能含超链接）
                    obj = _convert_textbox(shape, slide_hlinks, embedded_files, files_dir, department_code, slide_w, slide_h)
                    if obj:
                        page_data['objects'].append(obj)
                elif shape.shape_type == 13:  # Picture
                    # 图片
                    obj = _convert_image(shape, img_dir, department_code, slide_w, slide_h)
                    if obj:
                        page_data['objects'].append(obj)
                elif shape.shape_type == 7:  # EMBEDDED_OLE_OBJECT
                    # 嵌入的OLE对象（如嵌入的文件）
                    obj = _convert_ole_object(shape, slide_hlinks, embedded_files, slide_w, slide_h)
                    if obj:
                        page_data['objects'].append(obj)
                else:
                    # 其他形状类型（自选图形等）— 尝试提取文本
                    if hasattr(shape, 'text_frame') and shape.has_text_frame:
                        obj = _convert_textbox(shape, slide_hlinks, embedded_files, files_dir, department_code, slide_w, slide_h)
                        if obj:
                            page_data['objects'].append(obj)
            except Exception as e:
                print(f"[PPTX导入] 跳过形状 shape_type={shape.shape_type}: {e}")
                import traceback
                traceback.print_exc()
                continue
        
        pages.append(page_data)
    
    return {'pages': pages}
