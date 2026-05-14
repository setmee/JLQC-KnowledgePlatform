"""
PPT导出工具模块 - 坐标转换、颜色解析、样式设置等通用函数

常量：
- CANVAS_W/CANVAS_H: fabric.js画布尺寸（像素）
- SLIDE_W/SLIDE_H: PPT幻灯片尺寸（英寸）
"""
import re
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor

CANVAS_W = 1280
CANVAS_H = 720
SLIDE_W = 13.333
SLIDE_H = 7.5

def fabric_to_ppt_coords(left, top, width, height):
    """将fabric.js像素坐标转换为PPT坐标(Inches)"""
    x = left / CANVAS_W * SLIDE_W
    y = top / CANVAS_H * SLIDE_H
    w = width / CANVAS_W * SLIDE_W
    h = height / CANVAS_H * SLIDE_H
    return Inches(x), Inches(y), Inches(w), Inches(h)

def parse_color(color_str):
    """解析颜色字符串(#RRGGBB / #RGB / rgb(r,g,b))为RGBColor"""
    if not color_str or color_str == 'transparent':
        return RGBColor(0, 0, 0)
    color_str = str(color_str).strip()
    if color_str.startswith('#'):
        hx = color_str.lstrip('#')
        if len(hx) == 3: hx = ''.join(c*2 for c in hx)
        if len(hx) == 6: return RGBColor(int(hx[0:2],16), int(hx[2:4],16), int(hx[4:6],16))
    if color_str.startswith('rgb'):
        m = re.search(r'(\d+)\s*,\s*(\d+)\s*,\s*(\d+)', color_str)
        if m: return RGBColor(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    return RGBColor(0, 0, 0)

def apply_run_style(run, font_size, fill_color, font_family, font_weight='normal',
                    font_style='normal', underline=False, linethrough=False):
    """统一设置PPT文本run的样式"""
    if not isinstance(font_size, (int, float)): font_size = 20
    if not isinstance(fill_color, str): fill_color = '#333333'
    if not isinstance(font_family, str): font_family = 'Arial'
    run.font.size = Pt(font_size * 0.75)
    run.font.color.rgb = parse_color(fill_color)
    run.font.name = font_family.split(',')[0].strip().replace("'", "")
    if font_weight == 'bold': run.font.bold = True
    if font_style == 'italic': run.font.italic = True
    if underline: run.font.underline = True
    if linethrough: run.font.strike = True
