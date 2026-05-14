"""
PPT导入 - 自由曲线形状解析模块
将PPTX FREEFORM转换为fabric.js对象

策略：
- 有文本的FREEFORM → fabric.Textbox（保留位置、尺寸、文本样式）
- 无文本的FREEFORM → fabric.Path（保留路径形状、填充色、边框）
"""
from lxml import etree

from .utils import _ppt_to_fabric_coords, _parse_color
from .text_parser import _convert_textbox

# XML命名空间
_NS_A = '{http://schemas.openxmlformats.org/drawingml/2006/main}'


def _get_freeform_fill_color(sp_element):
    """从FREEFORM形状XML中提取填充色"""
    try:
        sp_pr = sp_element.find(f'{_NS_A}spPr')
        if sp_pr is None:
            # 可能是 p:sp 元素中的 spPr
            sp_pr = sp_element.find(f'.//{_NS_A}spPr')
        if sp_pr is None:
            return 'transparent'
        
        # solidFill
        solid = sp_pr.find(f'{_NS_A}solidFill')
        if solid is not None:
            srgb = solid.find(f'{_NS_A}srgbClr')
            if srgb is not None:
                return f'#{srgb.get("val", "333333")}'
            # 可能是 theme 颜色
            scheme = solid.find(f'{_NS_A}schemeClr')
            if scheme is not None:
                # 简化处理，返回默认深色
                return '#333333'
        
        # noFill
        no_fill = sp_pr.find(f'{_NS_A}noFill')
        if no_fill is not None:
            return 'transparent'
        
        # gradFill - 简化为取第一个颜色
        grad = sp_pr.find(f'{_NS_A}gradFill')
        if grad is not None:
            gs_lst = grad.find(f'{_NS_A}gsLst')
            if gs_lst is not None:
                first_gs = gs_lst.find(f'{_NS_A}gs')
                if first_gs is not None:
                    srgb = first_gs.find(f'{_NS_A}srgbClr')
                    if srgb is not None:
                        return f'#{srgb.get("val", "333333")}'
    except Exception:
        pass
    return 'transparent'


def _get_freeform_stroke(sp_element):
    """从FREEFORM形状XML中提取边框色和宽度"""
    stroke_color = None
    stroke_width = 2
    try:
        sp_pr = sp_element.find(f'{_NS_A}spPr')
        if sp_pr is None:
            sp_pr = sp_element.find(f'.//{_NS_A}spPr')
        if sp_pr is None:
            return stroke_color, stroke_width
        
        ln = sp_pr.find(f'{_NS_A}ln')
        if ln is not None:
            # 线宽 (EMU → pt近似)
            w = ln.get('w')
            if w:
                stroke_width = int(w) / 12700
            
            solid = ln.find(f'{_NS_A}solidFill')
            if solid is not None:
                srgb = solid.find(f'{_NS_A}srgbClr')
                if srgb is not None:
                    stroke_color = f'#{srgb.get("val", "333333")}'
        
        # noFill 在 ln 中表示无线条
        if ln is not None:
            no_fill = ln.find(f'{_NS_A}noFill')
            if no_fill is not None:
                return None, 0
    except Exception:
        pass
    return stroke_color, stroke_width


def _parse_path_to_fabric(sp_element, shape_width_emu, shape_height_emu, 
                          fabric_w, fabric_h):
    """从XML解析路径数据并转换为fabric.js Path格式
    
    Args:
        sp_element: 形状XML元素
        shape_width_emu, shape_height_emu: 原始形状尺寸（EMU）
        fabric_w, fabric_h: 转换后的fabric.js尺寸
    
    Returns:
        str: fabric.js path字符串（M/L/Q/C/Z命令）
    """
    try:
        # 查找 path 元素
        path_el = sp_element.find(f'.//{_NS_A}path')
        if path_el is None:
            return None
        
        # 路径坐标系的宽高
        path_w = int(path_el.get('w', shape_width_emu))
        path_h = int(path_el.get('h', shape_height_emu))
        
        # 路径坐标 → fabric坐标 的缩放因子
        sx = fabric_w / path_w if path_w else 1
        sy = fabric_h / path_h if path_h else 1
        
        path_cmds = []
        for child in path_el:
            tag = child.tag.replace(_NS_A, '')
            
            if tag == 'moveTo':
                pt = child.find(f'{_NS_A}pt')
                if pt is not None:
                    x = int(pt.get('x', 0)) * sx
                    y = int(pt.get('y', 0)) * sy
                    path_cmds.append(f'M {x:.1f} {y:.1f}')
            
            elif tag == 'lnTo':
                pt = child.find(f'{_NS_A}pt')
                if pt is not None:
                    x = int(pt.get('x', 0)) * sx
                    y = int(pt.get('y', 0)) * sy
                    path_cmds.append(f'L {x:.1f} {y:.1f}')
            
            elif tag == 'quadBezTo':
                pts = child.findall(f'{_NS_A}pt')
                if len(pts) >= 2:
                    x1 = int(pts[0].get('x', 0)) * sx
                    y1 = int(pts[0].get('y', 0)) * sy
                    x2 = int(pts[1].get('x', 0)) * sx
                    y2 = int(pts[1].get('y', 0)) * sy
                    path_cmds.append(f'Q {x1:.1f} {y1:.1f} {x2:.1f} {y2:.1f}')
            
            elif tag == 'cubicBezTo':
                pts = child.findall(f'{_NS_A}pt')
                if len(pts) >= 3:
                    x1 = int(pts[0].get('x', 0)) * sx
                    y1 = int(pts[0].get('y', 0)) * sy
                    x2 = int(pts[1].get('x', 0)) * sx
                    y2 = int(pts[1].get('y', 0)) * sy
                    x3 = int(pts[2].get('x', 0)) * sx
                    y3 = int(pts[2].get('y', 0)) * sy
                    path_cmds.append(f'C {x1:.1f} {y1:.1f} {x2:.1f} {y2:.1f} {x3:.1f} {y3:.1f}')
            
            elif tag == 'close':
                path_cmds.append('Z')
        
        if path_cmds:
            return ' '.join(path_cmds)
    except Exception as e:
        print(f"[PPTX导入] 路径解析失败: {e}")
    
    return None


def _convert_freeform(shape, slide_hlinks, embedded_files, files_dir,
                      department_code, slide_w, slide_h):
    """将PPTX FREEFORM形状转换为fabric.js对象
    
    有文本 → fabric.Textbox
    无文本 → fabric.Path
    
    Args:
        shape: python-pptx FreeformBuilder结果形状
        其他参数同 _convert_textbox
    
    Returns:
        dict or None: fabric.js JSON对象
    """
    # 获取位置和尺寸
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
    
    # 优先处理文本内容（大多数FREEFORM都有文本）
    if hasattr(shape, 'has_text_frame') and shape.has_text_frame:
        text = shape.text_frame.text.strip() if shape.text_frame else ''
        if text:
            # 有文本，作为textbox导入
            obj = _convert_textbox(shape, slide_hlinks, embedded_files,
                                  files_dir, department_code, slide_w, slide_h)
            if obj:
                return obj
    
    # 无文本，尝试导入为Path
    sp_element = shape._element
    path_str = _parse_path_to_fabric(
        sp_element, shape.width, shape.height, w, h
    )
    
    if path_str:
        fill_color = _get_freeform_fill_color(sp_element)
        stroke_color, stroke_width = _get_freeform_stroke(sp_element)
        
        obj = {
            'type': 'path',
            'version': '5.3.0',
            'left': x,
            'top': y,
            'width': w,
            'height': h,
            'path': path_str,
            'fill': fill_color,
            'stroke': stroke_color if stroke_color else '#333333',
            'strokeWidth': max(stroke_width, 1),
            'strokeLineCap': 'round',
            'strokeLineJoin': 'round',
            'strokeUniform': True,
            'originX': 'left',
            'originY': 'top',
        }
        
        if stroke_color is None:
            obj['stroke'] = 'transparent'
            obj['strokeWidth'] = 0
        
        return obj
    
    # 无法解析路径，创建一个简单的矩形占位符
    print(f"[PPTX导入] FREEFORM无法解析路径 '{getattr(shape, 'name', '?')}'，跳过")
    return None