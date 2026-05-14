"""
PPT导出 - 图片处理模块

功能：图片路径规范化、多部门回退查找、origin偏移修正、本地/base64/HTTP三种来源
"""
import io, re
from pathlib import Path
from .utils import fabric_to_ppt_coords

def normalize_image_path(src, department_code=None):
    """规范化图片路径：旧路径/绝对URL → 当前正确的相对路径"""
    if not src: return src
    if src.startswith('http'):
        try:
            from urllib.parse import urlparse
            p = urlparse(src)
            for attr in ('pathname','path'):
                v = getattr(p,attr,None) or ''
                if v.startswith('/uploads/'): src=v; break
            else: return src
        except: return src
    if src.startswith('/uploads/') and re.match(r'/uploads/[A-Z]+data/', src): return src
    if src.startswith('/uploads/') and department_code:
        du = department_code.upper()
        src = re.sub(r'/uploads/images/',f'/uploads/{du}data/img/',src)
        src = re.sub(r'/uploads/docs/',f'/uploads/{du}data/docs/',src)
        src = re.sub(r'/uploads/files/',f'/uploads/{du}data/files/',src)
    return src

def find_image_file(src, upload_dir=None):
    """查找图片文件路径，支持多部门回退"""
    if not upload_dir or not src: return None
    up = Path(upload_dir)
    if src.startswith('/uploads/'):
        rp = src.lstrip('/uploads/')
        fp = up / rp
        if fp.exists(): return str(fp)
        fn = src.split('/')[-1]
        if fn:
            for dd in up.iterdir():
                if dd.is_dir() and dd.name.endswith('data'):
                    c = dd/'img'/fn
                    if c.exists(): return str(c)
    return None

def add_image(slide, obj, upload_dir=None, department_code=None):
    """添加图片到PPT幻灯片"""
    left=obj.get('left',0); top=obj.get('top',0)
    width=obj.get('width',200); height=obj.get('height',200)
    sx=obj.get('scaleX',1); sy=obj.get('scaleY',1)
    ox=obj.get('originX','left'); oy=obj.get('originY','top')
    aw,ah=width*sx,height*sy
    if ox=='center': left-=aw/2
    elif ox=='right': left-=aw
    if oy=='center': top-=ah/2
    elif oy=='bottom': top-=ah
    x,y,w,h=fabric_to_ppt_coords(left,top,aw,ah)
    src=normalize_image_path(obj.get('src',''),department_code)
    if not src: return
    imgd=None
    if src.startswith('/uploads/') and upload_dir:
        ff=find_image_file(src,upload_dir)
        if ff: imgd=ff
    elif src.startswith('data:image'):
        import base64
        try:
            _,d=src.split(',',1); imgd=io.BytesIO(base64.b64decode(d))
        except: return
    elif src.startswith('http'):
        try:
            import requests; r=requests.get(src,timeout=10)
            if r.status_code==200: imgd=io.BytesIO(r.content)
        except: return
    if imgd:
        try: slide.shapes.add_picture(imgd,x,y,w,h)
        except Exception as e: print(f"[PPT导出] 图片失败: {e}")
