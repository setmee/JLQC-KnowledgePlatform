"""
PPT导入形状渲染模块 - 将不支持的AutoShape用Pillow渲染为PNG图片

支持渲染的形状：
- DONUT（空心圆）
- ISOSCELES_TRIANGLE（三角形）
- STAR_5_POINT（五角星）
- CIRCULAR_ARROW（循环箭头）
- RIGHT_ARROW（右箭头）
- CURVED_LEFT_ARROW / CURVED_UP_ARROW（弯曲箭头）
- CLOUD（云形）
- BALLOON（气球）
- 其他未识别形状（降级为圆角矩形）
"""
import io
import math
import uuid
from pathlib import Path
from PIL import Image, ImageDraw

from .utils import _ppt_to_fabric_coords, _parse_color
from .shape_parser import _get_fill_color, _get_stroke


# 需要渲染的AutoShape类型
_RENDERABLE_SHAPES = {
    'DONUT', 'ISOSCELES_TRIANGLE', 'STAR_5_POINT',
    'CIRCULAR_ARROW', 'RIGHT_ARROW',
    'CURVED_LEFT_ARROW', 'CURVED_UP_ARROW',
    'CLOUD', 'BALLOON',
    'CHEVRON', 'BENT_ARROW', 'UTURN_ARROW',
    'LIGHTNING_BOLT', 'HEART',
}


def _is_renderable_shape(shape) -> bool:
    """判断该形状是否需要渲染为图片"""
    try:
        if shape.shape_type != 1:  # AUTO_SHAPE
            return False
        ast = shape.auto_shape_type
        return ast.name in _RENDERABLE_SHAPES
    except Exception:
        return False


def _hex_to_rgb(hex_color: str):
    """将#RRGGBB转换为(R,G,B)元组"""
    if not hex_color or hex_color == 'transparent':
        return None
    try:
        hex_color = hex_color.lstrip('#')
        return tuple(int(hex_color[i:i+2], 16) for i in (0, 2, 4))
    except Exception:
        return None


def _render_donut(draw, w, h, fill_rgb, stroke_rgb, stroke_w):
    """渲染空心圆（DONUT）"""
    cx, cy = w // 2, h // 2
    outer_rx, outer_ry = w // 2 - stroke_w, h // 2 - stroke_w
    inner_rx, inner_ry = int(outer_rx * 0.55), int(outer_ry * 0.55)
    
    # 外圆
    if fill_rgb:
        draw.ellipse([cx-outer_rx, cy-outer_ry, cx+outer_rx, cy+outer_ry], fill=fill_rgb)
    if stroke_rgb:
        draw.ellipse([cx-outer_rx, cy-outer_ry, cx+outer_rx, cy+outer_ry], 
                     outline=stroke_rgb, width=max(1, stroke_w))
    # 内圆（挖空）
    draw.ellipse([cx-inner_rx, cy-inner_ry, cx+inner_rx, cy+inner_ry], fill=(0, 0, 0, 0))


def _render_triangle(draw, w, h, fill_rgb, stroke_rgb, stroke_w):
    """渲染等腰三角形"""
    margin = stroke_w + 1
    points = [
        (w // 2, margin),           # 顶部中点
        (w - margin, h - margin),   # 右下
        (margin, h - margin),       # 左下
    ]
    if fill_rgb:
        draw.polygon(points, fill=fill_rgb)
    if stroke_rgb:
        draw.polygon(points, outline=stroke_rgb, width=max(1, stroke_w))


def _render_star(draw, w, h, fill_rgb, stroke_rgb, stroke_w, points_count=5):
    """渲染五角星"""
    cx, cy = w // 2, h // 2
    outer_r = min(w, h) // 2 - stroke_w - 1
    inner_r = int(outer_r * 0.382)  # 五角星内外半径比
    
    pts = []
    for i in range(points_count * 2):
        angle = math.radians(-90 + i * 180 / points_count)
        r = outer_r if i % 2 == 0 else inner_r
        pts.append((cx + int(r * math.cos(angle)), cy + int(r * math.sin(angle))))
    
    if fill_rgb:
        draw.polygon(pts, fill=fill_rgb)
    if stroke_rgb:
        draw.polygon(pts, outline=stroke_rgb, width=max(1, stroke_w))


def _render_arrow(draw, w, h, fill_rgb, stroke_rgb, stroke_w):
    """渲染右箭头"""
    margin = stroke_w + 1
    arrow_w = w // 3
    pts = [
        (margin, h // 3),                   # 左上
        (w - arrow_w - margin, h // 3),     # 箭柄右上
        (w - arrow_w - margin, margin),     # 箭柄到箭头过渡
        (w - margin, h // 2),               # 箭头尖端
        (w - arrow_w - margin, h - margin), # 箭柄到箭头过渡下
        (w - arrow_w - margin, 2*h // 3),   # 箭柄右下
        (margin, 2*h // 3),                 # 左下
    ]
    if fill_rgb:
        draw.polygon(pts, fill=fill_rgb)
    if stroke_rgb:
        draw.polygon(pts, outline=stroke_rgb, width=max(1, stroke_w))


def _render_circular_arrow(draw, w, h, fill_rgb, stroke_rgb, stroke_w):
    """渲染循环箭头（简化为弧线+箭头）"""
    cx, cy = w // 2, h // 2
    r = min(w, h) // 2 - stroke_w * 2 - 2
    
    # 画弧线（3/4圆弧）
    bbox = [cx - r, cy - r, cx + r, cy + r]
    if fill_rgb:
        draw.arc(bbox, start=45, end=315, fill=fill_rgb, width=max(stroke_w * 2, 4))
    if stroke_rgb:
        draw.arc(bbox, start=45, end=315, fill=stroke_rgb, width=max(stroke_w * 2, 4))
    
    # 箭头（在弧线末端）
    arrow_angle = math.radians(45)
    ax = cx + int(r * math.cos(arrow_angle))
    ay = cy - int(r * math.sin(arrow_angle))
    arrow_size = max(r // 4, 6)
    pts = [
        (ax, ay),
        (ax - arrow_size, ay - arrow_size // 2),
        (ax - arrow_size // 2, ay + arrow_size),
    ]
    if fill_rgb:
        draw.polygon(pts, fill=fill_rgb)


def _render_cloud(draw, w, h, fill_rgb, stroke_rgb, stroke_w):
    """渲染云形（简化为多个重叠圆）"""
    cx, cy = w // 2, h // 2
    # 多个圆组成云形
    circles = [
        (cx, cy, min(w, h) // 3),
        (cx - w // 4, cy + h // 8, min(w, h) // 4),
        (cx + w // 4, cy + h // 8, min(w, h) // 4),
        (cx - w // 6, cy - h // 6, min(w, h) // 4),
        (cx + w // 6, cy - h // 6, min(w, h) // 4),
    ]
    for ccx, ccy, cr in circles:
        if fill_rgb:
            draw.ellipse([ccx-cr, ccy-cr, ccx+cr, ccy+cr], fill=fill_rgb)
        if stroke_rgb:
            draw.ellipse([ccx-cr, ccy-cr, ccx+cr, ccy+cr], outline=stroke_rgb, width=max(1, stroke_w))


def _render_rounded_rect(draw, w, h, fill_rgb, stroke_rgb, stroke_w):
    """降级渲染：圆角矩形"""
    margin = stroke_w + 1
    radius = min(w, h) // 5
    if fill_rgb:
        draw.rounded_rectangle([margin, margin, w-margin-1, h-margin-1], 
                               radius=radius, fill=fill_rgb)
    if stroke_rgb:
        draw.rounded_rectangle([margin, margin, w-margin-1, h-margin-1], 
                               radius=radius, outline=stroke_rgb, width=max(1, stroke_w))


def _render_shape_to_image(shape, scale=4.0):
    """
    将PPTX AutoShape渲染为Pillow Image
    
    Args:
        shape: pptx形状对象
        scale: 渲染放大倍数（提高清晰度）
    
    Returns:
        PIL.Image: 渲染后的RGBA图像
    """
    # 获取尺寸（以像素为单位，按比例放大）
    w_pt = shape.width / 12700  # EMU → pt
    h_pt = shape.height / 12700
    img_w = max(int(w_pt * scale), 8)
    img_h = max(int(h_pt * scale), 8)
    
    # 创建透明背景图片
    img = Image.new('RGBA', (img_w, img_h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    
    # 获取填充色和边框
    fill_color = _get_fill_color(shape)
    stroke_color, stroke_w_pt = _get_stroke(shape)
    
    fill_rgb = _hex_to_rgb(fill_color)
    stroke_rgb = _hex_to_rgb(stroke_color)
    stroke_w = max(int(stroke_w_pt * scale / 2), 1)
    
    # 获取形状类型
    shape_name = 'RECTANGLE'
    try:
        shape_name = shape.auto_shape_type.name
    except Exception:
        pass
    
    # 根据形状类型选择渲染方法
    if shape_name == 'DONUT':
        _render_donut(draw, img_w, img_h, fill_rgb, stroke_rgb, stroke_w)
    elif shape_name == 'ISOSCELES_TRIANGLE':
        _render_triangle(draw, img_w, img_h, fill_rgb, stroke_rgb, stroke_w)
    elif shape_name == 'STAR_5_POINT':
        _render_star(draw, img_w, img_h, fill_rgb, stroke_rgb, stroke_w)
    elif shape_name in ('RIGHT_ARROW', 'CURVED_LEFT_ARROW', 'CURVED_UP_ARROW'):
        _render_arrow(draw, img_w, img_h, fill_rgb, stroke_rgb, stroke_w)
    elif shape_name == 'CIRCULAR_ARROW':
        _render_circular_arrow(draw, img_w, img_h, fill_rgb, stroke_rgb, stroke_w)
    elif shape_name == 'CLOUD':
        _render_cloud(draw, img_w, img_h, fill_rgb, stroke_rgb, stroke_w)
    else:
        # 降级为圆角矩形
        _render_rounded_rect(draw, img_w, img_h, fill_rgb, stroke_rgb, stroke_w)
    
    # 处理旋转
    if hasattr(shape, 'rotation') and shape.rotation:
        img = img.rotate(-shape.rotation, resample=Image.BICUBIC, expand=True)
    
    return img


def _convert_shape_as_image(shape, img_dir, department_code, slide_w, slide_h):
    """
    将不支持的AutoShape渲染为PNG图片，返回fabric.Image对象
    
    Args:
        shape: pptx形状对象
        img_dir: 图片保存目录
        department_code: 部门代码
        slide_w: 幻灯片宽度（英寸）
        slide_h: 幻灯片高度（英寸）
    
    Returns:
        dict: fabric.js Image对象，或None
    """
    if not _is_renderable_shape(shape):
        return None
    
    try:
        # 渲染形状为图片
        img = _render_shape_to_image(shape, scale=4.0)
        
        # 保存为PNG
        filename = f'shape_{uuid.uuid4().hex[:8]}.png'
        if department_code:
            img_path = img_dir / filename
        else:
            img_path = img_dir / filename
        
        img.save(img_path, 'PNG')
        
        # 坐标转换
        left_in = shape.left.inches
        top_in = shape.top.inches
        width_in = shape.width.inches
        height_in = shape.height.inches
        left, top, width, height = _ppt_to_fabric_coords(
            left_in, top_in, width_in, height_in,
            slide_w=slide_w, slide_h=slide_h
        )
        
        # 构建URL路径
        if department_code:
            src = f'/uploads/{department_code}data/img/{filename}'
        else:
            src = f'/uploads/img/{filename}'
        
        return {
            'type': 'image',
            'version': '5.3.0',
            'left': left,
            'top': top,
            'width': width,
            'height': height,
            'scaleX': 1,
            'scaleY': 1,
            'src': src,
            'originX': 'left',
            'originY': 'top',
            'borderColor': '#409EFF',
            'cornerColor': '#409EFF',
            'cornerSize': 6,
            'transparentCorners': False,
        }
    except Exception as e:
        print(f"[shape_renderer] 渲染形状失败: {e}")
        return None