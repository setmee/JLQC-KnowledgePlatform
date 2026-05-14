"""
PPT导入 - 表格解析模块
将PPT表格转换为fabric.js Group对象
"""
from pptx.util import Pt, Emu
from pptx.enum.text import PP_ALIGN
from pptx.dml.color import RGBColor

from .utils import _ppt_to_fabric_coords, _parse_color, _parse_font_size, _get_run_style


def _convert_table(shape, slide_w: float = None, slide_h: float = None):
    """转换表格为fabric.js Group对象
    
    关键：fabric.js Group中子对象的坐标是相对于Group中心的，
    需要将所有坐标偏移 (-w/2, -h/2)
    
    Args:
        shape: PPT形状对象
        slide_w: 实际幻灯片宽度（英寸）
        slide_h: 实际幻灯片高度（英寸）
    """
    if not shape.has_table:
        return None
    
    table = shape.table
    rows_count = len(table.rows)
    cols_count = len(table.columns)
    
    if rows_count == 0 or cols_count == 0:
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
    
    # 计算单元格大小
    cell_w = w / cols_count
    cell_h = h / rows_count
    
    # Group中心偏移量
    cx = w / 2
    cy = h / 2
    
    objects = []
    
    # 1. 添加水平边框线（坐标相对Group中心偏移）
    for i in range(rows_count + 1):
        is_border = (i == 0 or i == rows_count)
        line = {
            'type': 'line',
            'version': '5.3.0',
            'x1': -cx,
            'y1': i * cell_h - cy,
            'x2': w - cx,
            'y2': i * cell_h - cy,
            'stroke': '#333',
            'strokeWidth': 2 if is_border else 1,
            'selectable': False,
            'evented': False
        }
        objects.append(line)
    
    # 2. 添加垂直边框线
    for j in range(cols_count + 1):
        is_border = (j == 0 or j == cols_count)
        line = {
            'type': 'line',
            'version': '5.3.0',
            'x1': j * cell_w - cx,
            'y1': -cy,
            'x2': j * cell_w - cx,
            'y2': h - cy,
            'stroke': '#333',
            'strokeWidth': 2 if is_border else 1,
            'selectable': False,
            'evented': False
        }
        objects.append(line)
    
    # 3. 添加单元格文本（坐标相对Group中心偏移）
    for i in range(rows_count):
        for j in range(cols_count):
            try:
                cell = table.cell(i, j)
            except Exception:
                continue
            
            if not cell:
                continue
            
            # _Cell 总是有 text_frame（不需要 has_text_frame 检查）
            # 获取单元格文本
            cell_text = ''
            cell_styles = {}
            char_offset = 0
            
            for para in cell.text_frame.paragraphs:
                if cell_text:
                    cell_text += '\n'
                    char_offset += 1
                for run in para.runs:
                    run_text = run.text
                    run_style = _get_run_style(run)
                    
                    if run_style:
                        for ci in range(len(run_text)):
                            cell_styles[char_offset + ci] = run_style
                    
                    cell_text += run_text
                    char_offset += len(run_text)
            
            cell_text = cell_text.strip()
            
            # 获取单元格文本默认样式
            first_para = cell.text_frame.paragraphs[0] if cell.text_frame.paragraphs else None
            first_run = first_para.runs[0] if first_para and first_para.runs else None
            
            font_size = 14
            fill_color = '#333'
            font_family = 'Arial, sans-serif'
            font_weight = 'normal'
            font_style = 'normal'
            text_align = 'center'
            
            if first_run:
                try:
                    if first_run.font.size:
                        font_size = _parse_font_size(first_run.font.size.pt) or 14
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
            if cell_styles:
                fabric_styles['0'] = {}
                for char_idx, style_dict in sorted(cell_styles.items()):
                    fabric_styles['0'][str(char_idx)] = style_dict
            
            # 创建文本对象 - 坐标相对Group中心偏移
            cell_text_obj = {
                'type': 'textbox',
                'version': '5.3.0',
                'left': j * cell_w + cell_w / 2 - cx,
                'top': i * cell_h + cell_h / 2 - cy,
                'width': cell_w,
                'height': cell_h,
                'fontSize': font_size,
                'fontWeight': font_weight,
                'fontStyle': font_style,
                'fontFamily': font_family,
                'fill': fill_color,
                'textAlign': text_align,
                'text': cell_text if cell_text else '',
                'styles': fabric_styles,
                'editable': True,
                'selectable': False,
                'evented': False,
                'isTableCell': True,
                'originX': 'center',
                'originY': 'center',
                'lineHeight': 1,
                'padding': 0,
                'hasControls': False,
                'hasBorders': False,
                'lockMovementX': True,
                'lockMovementY': True
            }
            objects.append(cell_text_obj)
    
    # 创建分组
    table_obj = {
        'type': 'group',
        'version': '5.3.0',
        'left': x,
        'top': y,
        'width': w,
        'height': h,
        'scaleX': 1,
        'scaleY': 1,
        'objects': objects,
        'isTableGroup': True,
        'objectCaching': False,
        'selectable': True,
        'evented': True,
        'borderColor': '#409EFF',
        'cornerColor': '#409EFF',
        'cornerSize': 8,
        'transparentCorners': False
    }
    
    return table_obj
