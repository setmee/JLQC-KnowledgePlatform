"""
PPT导入工具模块 - 坐标转换、颜色解析、字体处理等通用工具
"""
import re
import math
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pathlib import Path

# fabric.js画布尺寸
CANVAS_W = 1280
CANVAS_H = 720

# PPT默认幻灯片尺寸（英寸）
SLIDE_W = 13.333  # 宽屏16:9
SLIDE_H = 7.5

# XML命名空间
NS = {
    'a': 'http://schemas.openxmlformats.org/drawingml/2006/main',
    'r': 'http://schemas.openxmlformats.org/officeDocument/2006/relationships',
    'p': 'http://schemas.openxmlformats.org/presentationml/2006/main',
    'rel': 'http://schemas.openxmlformats.org/package/2006/relationships',
}

try:
    import olefile as _olefile
except ImportError:
    _olefile = None


def _ppt_to_fabric_coords(left: float, top: float, width: float, height: float,
                          slide_w: float = SLIDE_W, slide_h: float = SLIDE_H):
    """将PPT坐标转换为fabric.js坐标
    
    Args:
        left, top, width, height: PPT中的位置和尺寸（英寸）
        slide_w, slide_h: 实际幻灯片尺寸（英寸），默认13.333×7.5
    """
    x = left / slide_w * CANVAS_W
    y = top / slide_h * CANVAS_H
    w = width / slide_w * CANVAS_W
    h = height / slide_h * CANVAS_H
    return x, y, w, h


def _parse_color(color_obj):
    """解析PPT颜色对象为hex字符串，支持RGB、Theme颜色、亮度调整等"""
    if color_obj is None:
        return None
    
    try:
        # 尝试直接获取RGB
        if color_obj.rgb is not None:
            rgb = color_obj.rgb
            if isinstance(rgb, RGBColor):
                return f'#{rgb}'
            elif isinstance(rgb, (tuple, bytes)):
                if len(rgb) >= 3:
                    return f'#{rgb[0]:02x}{rgb[1]:02x}{rgb[2]:02x}'
    except Exception:
        pass
    
    try:
        # 尝试Theme颜色
        if color_obj.theme_color is not None:
            theme_colors = {
                0: '#000000',  # dk1
                1: '#FFFFFF',  # lt1
                2: '#44546A',  # dk2
                3: '#E7E6E6',  # lt2
                4: '#5B9BD5',  # accent1
                5: '#ED7D31',  # accent2
                6: '#A5A5A5',  # accent3
                7: '#FFC000',  # accent4
                8: '#4472C4',  # accent5
                9: '#70AD47',  # accent6
            }
            base_color = theme_colors.get(color_obj.theme_color, '#333333')
            
            # 处理亮度调整（tint/shade）
            brightness = color_obj.brightness
            if brightness is not None and brightness != 0:
                base_color = _adjust_brightness(base_color, brightness)
            
            return base_color
    except Exception:
        pass
    
    return None


def _adjust_brightness(hex_color: str, brightness: float) -> str:
    """调整颜色亮度，brightness范围 -1.0(暗) 到 1.0(亮)"""
    try:
        r = int(hex_color[1:3], 16)
        g = int(hex_color[3:5], 16)
        b = int(hex_color[5:7], 16)
        
        if brightness > 0:
            r = int(r + (255 - r) * brightness)
            g = int(g + (255 - g) * brightness)
            b = int(b + (255 - b) * brightness)
        elif brightness < 0:
            factor = 1.0 + brightness
            r = int(r * factor)
            g = int(g * factor)
            b = int(b * factor)
        
        r = max(0, min(255, r))
        g = max(0, min(255, g))
        b = max(0, min(255, b))
        
        return f'#{r:02x}{g:02x}{b:02x}'
    except Exception:
        return hex_color


def _parse_font_size(font_size_pt):
    """解析字体大小（磅 -> 像素），1磅 ≈ 1.333像素"""
    if font_size_pt is None:
        return None
    try:
        return font_size_pt * 1.333
    except Exception:
        return None


def _get_run_style(run) -> dict:
    """提取单个run的样式信息"""
    style = {}
    
    try:
        if run.font.size:
            style['fontSize'] = _parse_font_size(run.font.size.pt)
    except Exception:
        pass
    
    try:
        color = _parse_color(run.font.color)
        if color:
            style['fill'] = color
    except Exception:
        pass
    
    try:
        if run.font.bold:
            style['fontWeight'] = 'bold'
    except Exception:
        pass
    
    try:
        if run.font.italic:
            style['fontStyle'] = 'italic'
    except Exception:
        pass
    
    try:
        if run.font.underline:
            style['underline'] = True
    except Exception:
        pass
    
    try:
        if run.font.strikethrough:
            style['linethrough'] = True
    except Exception:
        pass
    
    try:
        if run.font.name:
            style['fontFamily'] = f'{run.font.name}, sans-serif'
    except Exception:
        pass
    
    return style


def _resolve_hyperlink(run, slide_hlinks: dict, embedded_files: dict) -> str:
    """解析run的超链接地址，支持多种来源
    
    Args:
        run: python-pptx的run对象
        slide_hlinks: 当前幻灯片的超链接映射 {rId: target}
        embedded_files: 嵌入文件映射 {path: {url, ...}}
        
    Returns:
        str: 超链接URL，无链接返回None
    """
    # 方式1：通过 python-pptx API 获取
    try:
        if run.hyperlink is not None:
            address = run.hyperlink.address
            if address:
                return address
    except Exception:
        pass
    
    # 方式2：直接解析XML获取 rId
    try:
        rPr = run._r.find(f'{{{NS["a"]}}}rPr')
        if rPr is not None:
            hlink_click = rPr.find(f'{{{NS["a"]}}}hlinkClick')
            if hlink_click is not None:
                r_id = hlink_click.get(f'{{{NS["r"]}}}id', '')
                if r_id and r_id in slide_hlinks:
                    target = slide_hlinks[r_id]
                    
                    # 检查是否指向嵌入文件
                    if target.startswith('../embeddings/') or target.startswith('ppt/embeddings/'):
                        # 标准化路径
                        embed_path = target.replace('../', 'ppt/')
                        if embed_path in embedded_files:
                            return embedded_files[embed_path]['url']
                        # 也尝试 ppt/embeddings/ 格式
                        for ef_path, ef_info in embedded_files.items():
                            if target.endswith(ef_path.split('/')[-1]):
                                return ef_info['url']
                    
                    return target
    except Exception:
        pass
    
    return None


def _create_file_link_object(x, y, link_url, display_text, original_filename=None):
    """创建一个文件超链接的fabric.js Group对象（与Editor.vue中confirmInsertPdf格式一致）
    
    Args:
        x, y: 画布坐标
        link_url: 文件URL（如 /uploads/SCdata/files/xxx.pdf）
        display_text: 显示文本
        original_filename: 原始文件名
        
    Returns:
        dict: fabric.js Group对象
    """
    icon_width = 140
    icon_height = 50
    
    # 截断文件名显示
    if not display_text:
        display_text = link_url.split('/')[-1]
    if len(display_text) > 16:
        display_text = display_text[:14] + '...'
    
    # 判断文件类型
    is_pdf = link_url.lower().endswith('.pdf')
    
    # 背景矩形（子对象坐标相对于Group中心）
    bg_rect = {
        'type': 'rect',
        'version': '5.3.0',
        'left': -icon_width / 2,
        'top': -icon_height / 2,
        'width': icon_width,
        'height': icon_height,
        'rx': 8,
        'ry': 8,
        'fill': '#EBF5FF',
        'stroke': '#409EFF',
        'strokeWidth': 1.5,
        'originX': 'left',
        'originY': 'top'
    }
    
    # 文件名文本（使用textbox以确保fabric.js兼容性）
    file_label = {
        'type': 'textbox',
        'version': '5.3.0',
        'left': 0,
        'top': 0,
        'width': icon_width - 10,
        'fontSize': 13,
        'fill': '#333',
        'fontFamily': 'Microsoft YaHei, sans-serif',
        'text': display_text,
        'originX': 'center',
        'originY': 'center',
        'textAlign': 'center',
        'splitByGrapheme': True
    }
    
    group = {
        'type': 'group',
        'version': '5.3.0',
        'left': x,
        'top': y,
        'width': icon_width,
        'height': icon_height,
        'scaleX': 1,
        'scaleY': 1,
        'objects': [bg_rect, file_label],
        'isPdfLink': True,
        'pdfUrl': link_url,
        'pdfFilename': original_filename or display_text,
        'selectable': True,
        'evented': True,
        'borderColor': '#409EFF',
        'cornerColor': '#409EFF',
        'cornerSize': 6,
        'transparentCorners': False
    }
    
    return group
