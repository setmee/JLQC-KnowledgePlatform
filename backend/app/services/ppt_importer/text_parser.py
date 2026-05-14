"""
PPT导入 - 文本框解析模块
将PPT文本框转换为fabric.js textbox对象，支持多段落、多run样式和超链接
"""
from pathlib import Path
from pptx.enum.text import PP_ALIGN

from .utils import (
    _ppt_to_fabric_coords, _parse_font_size, _get_run_style,
    _parse_color, _resolve_hyperlink, _create_file_link_object
)


def _convert_textbox(shape, slide_hlinks: dict = None, embedded_files: dict = None, 
                     files_dir: Path = None, department_code: str = None,
                     slide_w: float = None, slide_h: float = None):
    """转换文本框为fabric.js textbox对象，支持多段落、多run的样式和超链接
    
    Args:
        shape: python-pptx形状对象
        slide_hlinks: 当前幻灯片的超链接映射 {rId: target}
        embedded_files: 嵌入文件映射
        files_dir: 文件保存目录
        department_code: 部门代码
        slide_w: 实际幻灯片宽度（英寸）
        slide_h: 实际幻灯片高度（英寸）
    """
    if not shape.has_text_frame:
        return None
    
    left = shape.left.inches
    top = shape.top.inches
    width = shape.width.inches
    height = shape.height.inches
    
    kwargs = {}
    if slide_w is not None:
        kwargs['slide_w'] = slide_w
    if slide_h is not None:
        kwargs['slide_h'] = slide_h
    x, y, w, h = _ppt_to_fabric_coords(left, top, width, height, **kwargs)
    
    text_frame = shape.text_frame
    
    # 构建完整文本和字符级样式
    full_text = ''
    styles = {}
    char_offset = 0
    
    # 用于收集超链接信息
    first_link_url = None
    has_link = False
    has_file_link = False  # 是否有文件类型超链接
    link_text_parts = []
    
    paragraphs = text_frame.paragraphs
    
    # 确保slide_hlinks不为None
    if slide_hlinks is None:
        slide_hlinks = {}
    if embedded_files is None:
        embedded_files = {}
    
    for para_idx, para in enumerate(paragraphs):
        if para_idx > 0:
            full_text += '\n'
            char_offset += 1
        
        if para.runs:
            for run in para.runs:
                run_text = run.text
                run_style = _get_run_style(run)
                
                # 检测超链接（多种方式）
                link_url = _resolve_hyperlink(run, slide_hlinks, embedded_files)
                
                if link_url:
                    has_link = True
                    if first_link_url is None:
                        first_link_url = link_url
                    # 判断是否是文件链接（非http开头的本地路径或/uploads/路径）
                    if not link_url.startswith('http://') and not link_url.startswith('https://'):
                        has_file_link = True
                
                # 为每个字符应用样式
                if run_style:
                    for ci in range(len(run_text)):
                        styles[char_offset + ci] = run_style
                
                if link_url:
                    link_text_parts.append(run_text)
                
                full_text += run_text
                char_offset += len(run_text)
        else:
            # BUG FIX: 处理无runs但有文本的段落
            # python-pptx中有些段落的文字不在run中，而是直接在<a:p>元素中
            para_text = para.text or ''
            if para_text:
                full_text += para_text
                char_offset += len(para_text)
    
    text = full_text.strip()
    if not text:
        return None
    
    # 获取段落级默认样式
    first_para = paragraphs[0] if paragraphs else None
    first_run = first_para.runs[0] if first_para and first_para.runs else None
    
    font_size = 16
    font_family = 'Arial, sans-serif'
    fill_color = '#333333'
    font_weight = 'normal'
    font_style = 'normal'
    text_align = 'left'
    underline = False
    linethrough = False
    
    if first_run:
        try:
            if first_run.font.size:
                font_size = _parse_font_size(first_run.font.size.pt) or 16
        except Exception:
            pass
        
        color = None
        try:
            color = _parse_color(first_run.font.color)
        except Exception:
            pass
        if color:
            fill_color = color
        
        try:
            if first_run.font.bold:
                font_weight = 'bold'
        except Exception:
            pass
        
        try:
            if first_run.font.italic:
                font_style = 'italic'
        except Exception:
            pass
        
        try:
            if first_run.font.underline:
                underline = True
        except Exception:
            pass
        
        try:
            if first_run.font.strikethrough:
                linethrough = True
        except Exception:
            pass
        
        try:
            if first_run.font.name:
                font_family = f'{first_run.font.name}, sans-serif'
        except Exception:
            pass
    
    if first_para:
        try:
            if first_para.alignment == PP_ALIGN.CENTER:
                text_align = 'center'
            elif first_para.alignment == PP_ALIGN.RIGHT:
                text_align = 'right'
        except Exception:
            pass
    
    # 构建 fabric.js styles
    fabric_styles = {}
    if styles:
        fabric_styles['0'] = {}
        for char_idx, style_dict in sorted(styles.items()):
            fabric_styles['0'][str(char_idx)] = style_dict
    
    # 如果是文件类型超链接（非URL），创建文件链接对象
    if has_file_link and first_link_url:
        # 检查是否是已保存的嵌入文件
        is_embedded = first_link_url.startswith('/uploads/')
        display_text = text
        original_filename = first_link_url.split('/')[-1] if not is_embedded else None
        
        # 如果不是嵌入文件但有文件路径，创建文本超链接
        if not is_embedded:
            # 文件未嵌入，创建带linkUrl的文本
            obj = {
                'type': 'textbox',
                'version': '5.3.0',
                'left': x,
                'top': y,
                'width': max(w, 100),
                'height': h,
                'fontSize': font_size,
                'fontWeight': font_weight,
                'fontStyle': font_style,
                'fontFamily': font_family,
                'fill': '#409EFF',
                'underline': True,
                'textAlign': text_align,
                'text': text,
                'styles': fabric_styles,
                'editable': True,
                'splitByGrapheme': True,
                'linkUrl': first_link_url
            }
            return obj
        
        # 嵌入文件已提取到服务器，创建PDF图标对象
        return _create_file_link_object(x, y, first_link_url, text, original_filename)
    
    # 普通文本框（可能含URL超链接）
    obj = {
        'type': 'textbox',
        'version': '5.3.0',
        'left': x,
        'top': y,
        'width': max(w, 100),
        'height': h,
        'fontSize': font_size,
        'fontWeight': font_weight,
        'fontStyle': font_style,
        'fontFamily': font_family,
        'fill': fill_color,
        'underline': underline,
        'linethrough': linethrough,
        'textAlign': text_align,
        'text': text,
        'styles': fabric_styles,
        'editable': True,
        'splitByGrapheme': True
    }
    
    # URL超链接
    if has_link and first_link_url:
        obj['linkUrl'] = first_link_url
        obj['fill'] = '#409EFF'
        obj['underline'] = True
    
    return obj
