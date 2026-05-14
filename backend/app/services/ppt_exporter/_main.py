"""
PPT导出主模块 - 编排各子模块完成fabric.js JSON → PPTX转换

职责：解析JSON、创建Presentation、按类型分发对象、返回二进制数据
"""
import io, json, traceback
from pptx import Presentation
from pptx.util import Inches, Emu
from .utils import CANVAS_W, CANVAS_H, SLIDE_W, SLIDE_H, fabric_to_ppt_coords, parse_color
from .text_handler import add_textbox
from .image_handler import add_image
from .table_handler import add_table_group, is_table_heuristic
from .pdf_handler import add_pdf_link
from .shape_handler import add_rect, add_ellipse

def _add_group(slide, obj, upload_dir=None, department_code=None):
    """递归处理普通Group子对象"""
    objects=obj.get('objects',[])
    gl,gt=obj.get('left',0),obj.get('top',0)
    gsx,gsy=obj.get('scaleX',1),obj.get('scaleY',1)
    for child in objects:
        ct=child.get('type','')
        cl,ct_=child.get('left',0),child.get('top',0)
        csx,csy=child.get('scaleX',1),child.get('scaleY',1)
        adj=dict(child)
        adj['left']=gl+cl*gsx; adj['top']=gt+ct_*gsy
        adj['scaleX']=gsx*csx; adj['scaleY']=gsy*csy
        try:
            if ct in('textbox','i-text'): add_textbox(slide,adj)
            elif ct=='image': add_image(slide,adj,upload_dir,department_code)
            elif ct=='rect': add_rect(slide,adj)
            elif ct=='ellipse': add_ellipse(slide,adj)
        except Exception as e: print(f"[PPT导出] Group子对象失败: {e}")

def _add_line(slide, obj):
    """添加线条到幻灯片"""
    x1,y1,x2,y2=obj.get('x1',0),obj.get('y1',0),obj.get('x2',0),obj.get('y2',0)
    left,top=obj.get('left',0),obj.get('top',0)
    stroke=obj.get('stroke','#000000'); sw=obj.get('strokeWidth',1)
    ox,oy=obj.get('originX','left'),obj.get('originY','top')
    w,h=obj.get('width',0),obj.get('height',0)
    sx,sy=obj.get('scaleX',1),obj.get('scaleY',1)
    cx=left if ox=='center' else left+w*sx/2
    cy=top if oy=='center' else top+h*sy/2
    ax1,ay1=cx+x1*sx,cy+y1*sy; ax2,ay2=cx+x2*sx,cy+y2*sy
    s_x=Emu(int(ax1/CANVAS_W*Inches(SLIDE_W))); s_y=Emu(int(ay1/CANVAS_H*Inches(SLIDE_H)))
    e_x=Emu(int(ax2/CANVAS_W*Inches(SLIDE_W))); e_y=Emu(int(ay2/CANVAS_H*Inches(SLIDE_H)))
    cn=slide.shapes.add_connector(1,s_x,s_y,e_x,e_y)
    cn.line.color.rgb=parse_color(stroke); cn.line.width=Emu(int(sw*12700))

def fabric_to_pptx(content_data, title="未命名文档", upload_dir=None, department_code=None):
    """将fabric.js JSON内容转换为PPTX二进制数据"""
    if isinstance(content_data, str):
        try: content_data=json.loads(content_data)
        except: content_data={}
    pages=[]
    if content_data and 'pages' in content_data: pages=content_data['pages']
    elif content_data and 'objects' in content_data: pages=[content_data]
    else: pages=[{}]
    prs=Presentation(); prs.slide_width=Inches(SLIDE_W); prs.slide_height=Inches(SLIDE_H)
    for pd in pages:
        sl=prs.slides.add_slide(prs.slide_layouts[6])
        for obj in pd.get('objects',[]):
            ot=obj.get('type','')
            try:
                if ot=='group':
                    it=obj.get('isTableGroup',False); ip=obj.get('isPdfLink',False)
                    if ip: add_pdf_link(sl,obj,upload_dir)
                    elif it or is_table_heuristic(obj): add_table_group(sl,obj,upload_dir,department_code)
                    else: _add_group(sl,obj,upload_dir,department_code)
                elif ot in('textbox','i-text'): add_textbox(sl,obj)
                elif ot=='image': add_image(sl,obj,upload_dir,department_code)
                elif ot=='line': _add_line(sl,obj)
                elif ot=='rect': add_rect(sl,obj)
                elif ot=='ellipse': add_ellipse(sl,obj)
            except Exception as e:
                print(f"[PPT导出] 跳过 {ot}: {e}"); traceback.print_exc()
    buf=io.BytesIO(); prs.save(buf); buf.seek(0)
    return buf.getvalue()
