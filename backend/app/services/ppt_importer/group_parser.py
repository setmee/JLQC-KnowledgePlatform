"""
PPT导入 - 组形状解析模块
将PPTX GROUP递归展平为fabric.js对象列表

策略：递归遍历组内子形状，使用坐标代理调整绝对位置，
     对每个子形状调用现有的转换函数（textbox、image、autoshape等）
"""
from pptx.util import Emu
from lxml import etree

from .utils import _ppt_to_fabric_coords

# XML命名空间
_NS_A = '{http://schemas.openxmlformats.org/drawingml/2006/main}'
_NS_P = '{http://schemas.openxmlformats.org/presentationml/2006/main}'


class _OffsetShape:
    """坐标代理：将组内子形状的相对坐标转换为幻灯片绝对坐标
    
    同时处理位置偏移和尺寸缩放（组坐标变换）
    """
    def __init__(self, shape, offset_x, offset_y, scale_x=1.0, scale_y=1.0):
        # 用 __dict__ 直接设置避免触发 __getattr__
        self.__dict__['_shape'] = shape
        self.__dict__['_offset_x'] = offset_x
        self.__dict__['_offset_y'] = offset_y
        self.__dict__['_scale_x'] = scale_x
        self.__dict__['_scale_y'] = scale_y

    @property
    def left(self):
        return Emu(int(self._shape.left * self._scale_x + self._offset_x))

    @property
    def top(self):
        return Emu(int(self._shape.top * self._scale_y + self._offset_y))

    @property
    def width(self):
        return Emu(int(self._shape.width * self._scale_x))

    @property
    def height(self):
        return Emu(int(self._shape.height * self._scale_y))

    def __getattr__(self, name):
        return getattr(self._shape, name)


def _get_group_transform(group):
    """提取组形状的坐标变换参数
    
    PPTX组形状有两组坐标系：
    - off/ext: 组在幻灯片上的实际位置和尺寸
    - chOff/chExt: 子形状的坐标空间原点和范围
    
    变换公式: absolute = base + child * scale
    其中 base = off - chOff * scale, scale = ext / chExt
    
    Returns:
        (base_x, base_y, scale_x, scale_y) EMU单位
    """
    try:
        # 查找 grpSpPr 下的 xfrm
        grp_sp = group._element
        grp_sp_pr = grp_sp.find(f'{_NS_P}grpSpPr')
        if grp_sp_pr is None:
            # 可能是 p:sp 元素中嵌套
            grp_sp_pr = grp_sp
        
        xfrm = grp_sp_pr.find(f'{_NS_A}xfrm')
        if xfrm is None:
            return group.left, group.top, 1.0, 1.0
        
        off = xfrm.find(f'{_NS_A}off')
        ext = xfrm.find(f'{_NS_A}ext')
        ch_off = xfrm.find(f'{_NS_A}chOff')
        ch_ext = xfrm.find(f'{_NS_A}chExt')
        
        # 组在父坐标系中的位置（对于顶层组，就是幻灯片坐标）
        grp_x = int(off.get('x', 0)) if off is not None else group.left
        grp_y = int(off.get('y', 0)) if off is not None else group.top
        grp_cx = int(ext.get('cx', 1)) if ext is not None else 1
        grp_cy = int(ext.get('cy', 1)) if ext is not None else 1
        
        # 子坐标空间参数
        ch_x = int(ch_off.get('x', 0)) if ch_off is not None else 0
        ch_y = int(ch_off.get('y', 0)) if ch_off is not None else 0
        ch_cx = int(ch_ext.get('cx', grp_cx)) if ch_ext is not None else grp_cx
        ch_cy = int(ch_ext.get('cy', grp_cy)) if ch_ext is not None else grp_cy
        
        # 缩放因子
        scale_x = grp_cx / ch_cx if ch_cx else 1.0
        scale_y = grp_cy / ch_cy if ch_cy else 1.0
        
        # 基准偏移: absolute = base + child * scale
        base_x = grp_x - int(ch_x * scale_x)
        base_y = grp_y - int(ch_y * scale_y)
        
        return base_x, base_y, scale_x, scale_y
    except Exception as e:
        print(f"[PPTX导入] 获取组变换参数失败: {e}，使用简单偏移")
        return group.left, group.top, 1.0, 1.0


def _dispatch_child(child_shape, slide_hlinks, embedded_files, img_dir,
                    files_dir, department_code, slide_w, slide_h):
    """根据子形状类型分派到对应的转换函数（与 _main.py 逻辑一致）
    
    Args:
        child_shape: 子形状（可能是 _OffsetShape 代理）
        其他参数同 _main.py 中的转换函数参数
    
    Returns:
        dict or None: fabric.js JSON对象
    """
    from .text_parser import _convert_textbox
    from .image_parser import _convert_image
    from .table_parser import _convert_table
    from .shape_parser import _convert_autoshape
    from .shape_renderer import _convert_shape_as_image
    from .line_parser import _convert_line
    from .ole_parser import _convert_ole_object
    
    results = []  # 收集所有对象（形状+可能附加的文本框）
    
    try:
        # LINE线条/连接线（通过XML标签 cxnSp 检测）
        _tag = getattr(getattr(child_shape, '_element', None), 'tag', '')
        if _tag.endswith('}cxnSp') or 'cxnSp' in _tag:
            return [_convert_line(child_shape, slide_w, slide_h)]
        
        # 表格优先
        if hasattr(child_shape, 'has_table') and child_shape.has_table:
            return [_convert_table(child_shape, slide_w, slide_h)]
        
        # AUTO_SHAPE (type=1)
        if child_shape.shape_type == 1:
            obj = _convert_autoshape(child_shape, slide_w, slide_h)
            if obj:
                results.append(obj)
                # BUG FIX: rect/oval也可能含文字，需要额外添加文本框
                if hasattr(child_shape, 'has_text_frame') and child_shape.has_text_frame:
                    txt = child_shape.text.strip() if child_shape.text else ''
                    if txt:
                        txt_obj = _convert_textbox(child_shape, slide_hlinks, embedded_files,
                                                  files_dir, department_code, slide_w, slide_h)
                        if txt_obj:
                            results.append(txt_obj)
                return results
            # 不是rect/oval，尝试渲染为图片
            img_obj = _convert_shape_as_image(
                child_shape, img_dir, department_code, slide_w, slide_h)
            if img_obj:
                results.append(img_obj)
            # 尝试textbox
            if hasattr(child_shape, 'has_text_frame') and child_shape.has_text_frame:
                txt_obj = _convert_textbox(child_shape, slide_hlinks, embedded_files,
                                          files_dir, department_code, slide_w, slide_h)
                if txt_obj:
                    results.append(txt_obj)
            return results if results else None
        
        # 文本框
        if hasattr(child_shape, 'has_text_frame') and child_shape.has_text_frame:
            txt_obj = _convert_textbox(child_shape, slide_hlinks, embedded_files,
                                      files_dir, department_code, slide_w, slide_h)
            return [txt_obj] if txt_obj else None
        
        # 图片
        if child_shape.shape_type == 13:
            img_obj = _convert_image(child_shape, img_dir, department_code, slide_w, slide_h)
            return [img_obj] if img_obj else None
        
        # OLE对象
        if child_shape.shape_type == 7:
            ole_obj = _convert_ole_object(child_shape, slide_hlinks, embedded_files,
                                         slide_w, slide_h)
            return [ole_obj] if ole_obj else None
        
        # 其他类型：尝试提取文本
        if hasattr(child_shape, 'has_text_frame') and child_shape.has_text_frame:
            txt_obj = _convert_textbox(child_shape, slide_hlinks, embedded_files,
                                      files_dir, department_code, slide_w, slide_h)
            return [txt_obj] if txt_obj else None
        
    except Exception as e:
        print(f"[PPTX导入] 组内子形状转换失败 type={child_shape.shape_type}: {e}")
    
    return None


def _flatten_group(group, slide_hlinks, embedded_files, img_dir, files_dir,
                   department_code, slide_w, slide_h,
                   parent_offset_x=0, parent_offset_y=0,
                   parent_scale_x=1.0, parent_scale_y=1.0):
    """递归展平组形状，返回所有子形状的fabric.js对象列表
    
    Args:
        group: python-pptx GroupShape 对象
        slide_hlinks: 当前幻灯片的超链接映射
        embedded_files: 嵌入文件映射
        img_dir: 图片保存目录
        files_dir: 文件保存目录
        department_code: 部门代码
        slide_w, slide_h: 幻灯片尺寸（英寸）
        parent_offset_x/y: 父级坐标偏移（EMU）
        parent_scale_x/y: 父级缩放因子
    
    Returns:
        list[dict]: fabric.js JSON对象列表
    """
    # 获取当前组的坐标变换参数（在父坐标系中）
    base_x, base_y, local_scale_x, local_scale_y = _get_group_transform(group)
    
    # 组合父子变换:
    # absolute = parent_offset + parent_scale * (base + local_scale * child)
    #          = (parent_offset + parent_scale * base) + (parent_scale * local_scale) * child
    combined_offset_x = parent_offset_x + int(parent_scale_x * base_x)
    combined_offset_y = parent_offset_y + int(parent_scale_y * base_y)
    combined_scale_x = parent_scale_x * local_scale_x
    combined_scale_y = parent_scale_y * local_scale_y
    
    results = []
    child_count = 0
    
    for child in group.shapes:
        try:
            if child.shape_type == 6:  # 嵌套GROUP - 递归
                nested = _flatten_group(
                    child, slide_hlinks, embedded_files, img_dir, files_dir,
                    department_code, slide_w, slide_h,
                    combined_offset_x, combined_offset_y,
                    combined_scale_x, combined_scale_y
                )
                results.extend(nested)
                child_count += len(nested)
            else:
                # 创建坐标代理
                proxy = _OffsetShape(
                    child, combined_offset_x, combined_offset_y,
                    combined_scale_x, combined_scale_y
                )
                obj_or_list = _dispatch_child(
                    proxy, slide_hlinks, embedded_files, img_dir, files_dir,
                    department_code, slide_w, slide_h
                )
                if obj_or_list:
                    # _dispatch_child 返回列表（可能包含形状+文本框）
                    if isinstance(obj_or_list, list):
                        results.extend(obj_or_list)
                        child_count += len(obj_or_list)
                    else:
                        results.append(obj_or_list)
                        child_count += 1
        except Exception as e:
            print(f"[PPTX导入] 组内子形状处理失败: {e}")
            continue
    
    print(f"[PPTX导入] 展平组 '{getattr(group, 'name', '?')}' → {child_count} 个对象")
    return results