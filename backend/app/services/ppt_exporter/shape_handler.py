"""
PPT导出形状处理模块 - fabric.js Rect/Ellipse → PPTX Shape

支持：
- fabric.Rect → PPTX 矩形（含圆角）
- fabric.Ellipse → PPTX 椭圆/圆形
"""
from pptx.enum.shapes import MSO_SHAPE
from pptx.util import Emu
from .utils import fabric_to_ppt_coords, parse_color


def add_rect(slide, obj):
    """将fabric.Rect导出为PPTX矩形"""
    left = obj.get('left', 0)
    top = obj.get('top', 0)
    width = obj.get('width', 0) * obj.get('scaleX', 1)
    height = obj.get('height', 0) * obj.get('scaleY', 1)

    x, y, w, h = fabric_to_ppt_coords(left, top, width, height)

    # 获取样式属性
    fill = obj.get('fill', 'transparent')
    stroke = obj.get('stroke', '#333333')
    stroke_width = obj.get('strokeWidth', 2)
    rx = obj.get('rx', 0)

    shape = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, x, y, w, h)

    # 填充色
    if fill and fill != 'transparent':
        shape.fill.solid()
        shape.fill.fore_color.rgb = parse_color(fill)
    else:
        shape.fill.background()  # 透明填充

    # 边框
    if stroke and stroke != 'transparent':
        shape.line.color.rgb = parse_color(stroke)
        shape.line.width = Emu(int(stroke_width * 12700))
    else:
        shape.line.fill.background()  # 无边框

    # 圆角（通过 XML 设置）
    if rx and rx > 0:
        # 将 fabric.js 圆角像素值近似转为 EMU
        # fabric.js rx 是像素值，pptx 使用 avLst 中的调整值
        _set_corner_radius(shape, rx, width)

    # 禁用文本框（确保形状不含默认文本）
    if shape.has_text_frame:
        shape.text_frame.text = ''


def add_ellipse(slide, obj):
    """将fabric.Ellipse导出为PPTX椭圆"""
    left = obj.get('left', 0)
    top = obj.get('top', 0)
    width = obj.get('width', 0) * obj.get('scaleX', 1)
    height = obj.get('height', 0) * obj.get('scaleY', 1)

    x, y, w, h = fabric_to_ppt_coords(left, top, width, height)

    # 获取样式属性
    fill = obj.get('fill', 'transparent')
    stroke = obj.get('stroke', '#333333')
    stroke_width = obj.get('strokeWidth', 2)

    shape = slide.shapes.add_shape(MSO_SHAPE.OVAL, x, y, w, h)

    # 填充色
    if fill and fill != 'transparent':
        shape.fill.solid()
        shape.fill.fore_color.rgb = parse_color(fill)
    else:
        shape.fill.background()

    # 边框
    if stroke and stroke != 'transparent':
        shape.line.color.rgb = parse_color(stroke)
        shape.line.width = Emu(int(stroke_width * 12700))
    else:
        shape.line.fill.background()

    # 禁用文本框
    if shape.has_text_frame:
        shape.text_frame.text = ''


def _set_corner_radius(shape, rx_pixels, width_pixels):
    """设置矩形的圆角半径（通过修改XML调整值）"""
    try:
        from lxml import etree
        # 圆角比例：rx / (width/2)，范围 0~50000（pptx单位）
        ratio = min(rx_pixels / max(width_pixels / 2, 1), 1.0)
        adj_value = int(ratio * 50000)

        sp = shape._element
        nsmap = {'a': 'http://schemas.openxmlformats.org/drawingml/2006/main'}
        prst_geom = sp.find('.//a:prstGeom', nsmap)
        if prst_geom is not None:
            av_lst = prst_geom.find('a:avLst', nsmap)
            if av_lst is None:
                av_lst = etree.SubElement(prst_geom, '{http://schemas.openxmlformats.org/drawingml/2006/main}avLst')
            # 清除已有调整值
            for gd in av_lst.findall('a:gd', nsmap):
                av_lst.remove(gd)
            # 添加圆角调整值
            gd = etree.SubElement(av_lst, '{http://schemas.openxmlformats.org/drawingml/2006/main}gd')
            gd.set('name', 'adj')
            gd.set('fmla', f'val {adj_value}')
    except Exception as e:
        print(f"[PPT导出] 设置圆角失败（不影响导出）: {e}")