"""
PPT导入形状解析模块 - PPTX AutoShape → fabric.js JSON

支持：
- MSO_SHAPE.RECTANGLE → fabric.Rect
- MSO_SHAPE.OVAL → fabric.Ellipse
"""
from pptx.enum.shapes import MSO_SHAPE
from .utils import _ppt_to_fabric_coords


# 需要识别为矩形的形状名称集合
_RECT_SHAPES = {
    MSO_SHAPE.RECTANGLE,
    MSO_SHAPE.ROUNDED_RECTANGLE,
}

# 需要识别为椭圆的形状名称集合
_OVAL_SHAPES = {
    MSO_SHAPE.OVAL,
}


def _get_fill_color(shape):
    """提取形状的填充色（渐变降级为第一个渐变色）"""
    try:
        fill = shape.fill
        if fill.type is not None:
            # 尝试获取 solid fill 颜色
            fore_color = fill.fore_color
            if fore_color and fore_color.rgb:
                return f'#{fore_color.rgb}'
    except Exception:
        pass
    
    # 渐变填充降级：从XML中提取第一个渐变色
    try:
        from lxml import etree
        sp = shape._element
        ns = {'a': 'http://schemas.openxmlformats.org/drawingml/2006/main'}
        grad_fill = sp.find('.//a:gradFill', ns)
        if grad_fill is not None:
            # 获取第一个渐变色停靠点
            gs_lst = grad_fill.find('a:gsLst', ns)
            if gs_lst is not None:
                first_gs = gs_lst.find('a:gs', ns)
                if first_gs is not None:
                    srgb = first_gs.find('a:srgbClr', ns)
                    if srgb is not None:
                        return f'#{srgb.get("val", "CCCCCC")}'
                    # theme color
                    scheme = first_gs.find('a:schemeClr', ns)
                    if scheme is not None:
                        theme_colors = {
                            'dk1': '#000000', 'lt1': '#FFFFFF',
                            'dk2': '#44546A', 'lt2': '#E7E6E6',
                            'accent1': '#5B9BD5', 'accent2': '#ED7D31',
                            'accent3': '#A5A5A5', 'accent4': '#FFC000',
                            'accent5': '#4472C4', 'accent6': '#70AD47',
                        }
                        val = scheme.get('val', '')
                        return theme_colors.get(val, '#CCCCCC')
    except Exception:
        pass
    
    return 'transparent'


def _get_stroke(shape):
    """提取形状的边框色和边框粗细"""
    stroke_color = '#333333'
    stroke_width = 2
    try:
        line = shape.line
        if line.color and line.color.rgb:
            stroke_color = f'#{line.color.rgb}'
        if line.width:
            stroke_width = line.width / 12700  # EMU → pt → 近似像素
    except Exception:
        pass
    return stroke_color, stroke_width


def _get_corner_radius(shape):
    """从形状XML中提取圆角半径（像素近似值）"""
    try:
        from lxml import etree
        sp = shape._element
        nsmap = {'a': 'http://schemas.openxmlformats.org/drawingml/2006/main'}
        prst_geom = sp.find('.//a:prstGeom', nsmap)
        if prst_geom is not None:
            av_lst = prst_geom.find('a:avLst', nsmap)
            if av_lst is not None:
                for gd in av_lst.findall('a:gd', nsmap):
                    if gd.get('name') == 'adj':
                        fmla = gd.get('fmla', '')
                        if fmla.startswith('val '):
                            adj_value = int(fmla[4:])
                            # adj 值范围 0~50000，转换为相对于宽度一半的比例
                            ratio = adj_value / 50000.0
                            # 用形状宽度估算 rx 像素值
                            w_pt = shape.width / 12700  # EMU → pt
                            rx = ratio * w_pt / 2
                            return round(rx)
    except Exception:
        pass
    return 0


def _convert_autoshape(shape, slide_w, slide_h):
    """
    将PPTX AutoShape转换为fabric.js JSON对象
    
    仅处理矩形和椭圆，其他形状返回None
    """
    # 获取形状的几何类型
    shape_auto = None
    try:
        # python-pptx 中 AUTO_SHAPE 类型 shape 有 auto_shape_type 属性
        if hasattr(shape, 'auto_shape_type'):
            shape_auto = shape.auto_shape_type
    except Exception:
        pass

    if shape_auto is None:
        return None

    # 坐标转换（EMU → 英寸 → fabric.js像素）
    left = shape.left.inches
    top = shape.top.inches
    width = shape.width.inches
    height = shape.height.inches
    left, top, width, height = _ppt_to_fabric_coords(
        left, top, width, height,
        slide_w=slide_w, slide_h=slide_h
    )

    fill_color = _get_fill_color(shape)
    stroke_color, stroke_width = _get_stroke(shape)

    if shape_auto in _RECT_SHAPES:
        obj = {
            'type': 'rect',
            'version': '5.3.0',
            'left': left,
            'top': top,
            'width': width,
            'height': height,
            'fill': fill_color,
            'stroke': stroke_color,
            'strokeWidth': stroke_width,
            'strokeLineJoin': 'round',
            'strokeUniform': True,
            'originX': 'left',
            'originY': 'top',
            'borderColor': '#409EFF',
            'cornerColor': '#409EFF',
            'cornerSize': 6,
            'transparentCorners': False,
        }
        # 圆角矩形
        if shape_auto == MSO_SHAPE.ROUNDED_RECTANGLE:
            rx = _get_corner_radius(shape)
            if rx > 0:
                obj['rx'] = rx
                obj['ry'] = rx
        return obj

    elif shape_auto in _OVAL_SHAPES:
        return {
            'type': 'ellipse',
            'version': '5.3.0',
            'left': left,
            'top': top,
            'rx': width / 2,
            'ry': height / 2,
            'fill': fill_color,
            'stroke': stroke_color,
            'strokeWidth': stroke_width,
            'strokeUniform': True,
            'originX': 'left',
            'originY': 'top',
            'borderColor': '#409EFF',
            'cornerColor': '#409EFF',
            'cornerSize': 6,
            'transparentCorners': False,
        }

    return None