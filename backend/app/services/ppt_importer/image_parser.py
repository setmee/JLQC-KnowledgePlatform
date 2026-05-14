"""
PPT导入 - 图片解析模块
将PPT图片提取保存并转换为fabric.js image对象
"""
import io
import uuid
from pathlib import Path
from PIL import Image as PILImage

from .utils import _ppt_to_fabric_coords

# 图片MIME类型到扩展名的映射
_IMAGE_EXT_MAP = {
    'image/png': '.png',
    'image/jpeg': '.jpg',
    'image/gif': '.gif',
    'image/bmp': '.bmp',
    'image/tiff': '.tiff',
    'image/x-emf': '.emf',
    'image/x-wmf': '.wmf',
}


def _convert_image(shape, img_dir: Path, department_code: str = None,
                   slide_w: float = None, slide_h: float = None):
    """转换图片为fabric.js对象
    
    Args:
        shape: PPT形状对象
        img_dir: 图片保存目录
        department_code: 部门代码
        slide_w: 实际幻灯片宽度（英寸）
        slide_h: 实际幻灯片高度（英寸）
    """
    if shape.shape_type != 13:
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
    
    src = ''
    
    try:
        image = shape.image
        image_blob = image.blob
        content_type = image.content_type
        
        ext = _IMAGE_EXT_MAP.get(content_type, '.png')
        filename = f'{uuid.uuid4()}{ext}'
        file_path = img_dir / filename
        
        with open(file_path, 'wb') as f:
            f.write(image_blob)
        
        if department_code:
            src = f'/uploads/{department_code}data/img/{filename}'
        else:
            src = f'/uploads/img/{filename}'
        
        print(f"[PPTX导入] 提取图片: {src} ({content_type}, {len(image_blob)} bytes)")
        
        try:
            pil_img = PILImage.open(io.BytesIO(image_blob))
            orig_w, orig_h = pil_img.size
            pil_img.close()
        except Exception as pe:
            print(f"[PPTX导入] 获取图片尺寸失败: {pe}，使用默认值")
            orig_w, orig_h = w, h
        
    except Exception as e:
        print(f"[PPTX导入] 图片提取失败: {e}")
        orig_w, orig_h = w, h
    
    scale_x = w / orig_w if orig_w > 0 else 1
    scale_y = h / orig_h if orig_h > 0 else 1
    
    obj = {
        'type': 'image',
        'version': '5.3.0',
        'left': x,
        'top': y,
        'width': orig_w,
        'height': orig_h,
        'scaleX': scale_x,
        'scaleY': scale_y,
        'src': src,
        'cropX': 0,
        'cropY': 0,
        'crossOrigin': 'anonymous'
    }
    
    return obj
