"""
PPT导入线条解析模块 - PPTX LINE → fabric.Line

支持：
- 直接连接符、直线等 → fabric.Line
- 解析线条颜色、粗细、虚线样式
"""
from .utils import _ppt_to_fabric_coords, _parse_color


def _convert_line(shape, slide_w, slide_h):
    """
    将PPTX LINE形状转换为fabric.js Line对象
    
    Args:
        shape: pptx Line形状
        slide_w: 幻灯片宽度（英寸）
        slide_h: 幻灯片高度（英寸）
    
    Returns:
        dict: fabric.js Line对象
    """
    # 基本坐标
    left_in = shape.left.inches
    top_in = shape.top.inches
    width_in = shape.width.inches
    height_in = shape.height.inches
    
    # 转换为fabric坐标
    left, top, width, height = _ppt_to_fabric_coords(
        left_in, top_in, width_in, height_in,
        slide_w=slide_w, slide_h=slide_h
    )
    
    # LINE的起点和终点
    # PPT中LINE的left/top是包围盒左上角，width/height是包围盒尺寸
    x1 = left
    y1 = top
    x2 = left + width
    y2 = top + height
    
    # 判断线条方向（通过XML判断是否翻转）
    flip_h = False
    flip_v = False
    try:
        sp = shape._element
        ns = {'a': 'http://schemas.openxmlformats.org/drawingml/2006/main',
              'p': 'http://schemas.openxmlformats.org/presentationml/2006/main'}
        xfrm = sp.find('.//a:xfrm', ns)
        if xfrm is not None:
            flip_h = xfrm.get('flipH', '0') == '1'
            flip_v = xfrm.get('flipV', '0') == '1'
    except Exception:
        pass
    
    # 如果水平翻转，交换x坐标
    if flip_h:
        x1, x2 = x2, x1
    # 如果垂直翻转，交换y坐标
    if flip_v:
        y1, y2 = y2, y1
    
    # 提取线条样式
    stroke_color = '#333333'
    stroke_width = 2
    stroke_dash_array = None
    
    try:
        line = shape.line
        # 获取颜色
        if line.color is not None:
            color = _parse_color(line.color)
            if color:
                stroke_color = color
        # 获取粗细
        if line.width is not None:
            stroke_width = line.width / 12700  # EMU → pt → 近似像素
            if stroke_width < 1:
                stroke_width = 1
    except Exception:
        pass
    
    # 检测虚线样式
    try:
        sp = shape._element
        ns = {'a': 'http://schemas.openxmlformats.org/drawingml/2006/main'}
        ln = sp.find('.//a:ln', ns)
        if ln is not None:
            prst_dash = ln.find('a:prstDash', ns)
            if prst_dash is not None:
                dash_type = prst_dash.get('val', 'solid')
                if dash_type == 'dash':
                    stroke_dash_array = [8, 4]
                elif dash_type == 'dashDot':
                    stroke_dash_array = [8, 4, 2, 4]
                elif dash_type == 'dot':
                    stroke_dash_array = [2, 4]
                elif dash_type == 'lgDash':
                    stroke_dash_array = [12, 4]
                elif dash_type == 'sysDash':
                    stroke_dash_array = [4, 4]
    except Exception:
        pass
    
    obj = {
        'type': 'line',
        'version': '5.3.0',
        'x1': x1,
        'y1': y1,
        'x2': x2,
        'y2': y2,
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
    
    if stroke_dash_array:
        obj['strokeDashArray'] = stroke_dash_array
    
    # 旋转角度
    if hasattr(shape, 'rotation') and shape.rotation:
        obj['angle'] = shape.rotation
    
    return obj