"""
PPT导出 - PDF链接处理模块

功能：PDF/文件链接Group导出为超链接文本框、文件路径解析、file:// URI设置
"""
from pathlib import Path
from pptx.enum.text import PP_ALIGN
from .utils import fabric_to_ppt_coords, apply_run_style

def add_pdf_link(slide, obj, upload_dir=None):
    """导出PDF/文件链接Group到PPT幻灯片"""
    objects=obj.get('objects',[])
    gl=obj.get('left',0); gt=obj.get('top',0)
    gsx=obj.get('scaleX',1); gsy=obj.get('scaleY',1)
    gw=obj.get('width',0); gh=obj.get('height',0)
    al,at,aw,ah=gl,gt,gw*gsx,gh*gsy
    purl=obj.get('pdfUrl',''); pfn=obj.get('pdfFilename','')
    tc=pfn or 'PDF'; tobj=None; robj=None
    for c in objects:
        ct=c.get('type','')
        if ct in('textbox','i-text') and not tobj: tobj=c
        elif ct=='rect': robj=c
    if robj:
        rl=robj.get('left',0); rt=robj.get('top',0)
        rw=robj.get('width',0)*robj.get('scaleX',1); rh=robj.get('height',0)*robj.get('scaleY',1)
        rox=robj.get('originX','left'); roy=robj.get('originY','top')
        if rox=='center': rl-=rw/2
        if roy=='center': rt-=rh/2
        al=gl+rl*gsx; at=gt+rt*gsy; aw=rw*gsx; ah=rh*gsy
    fs,fc,ff,fw,fst,ta=13,'#333','Microsoft YaHei','normal','normal','center'
    if tobj:
        tc=tobj.get('text',tc); fs=tobj.get('fontSize',fs)
        fc=tobj.get('fill',fc); ff=tobj.get('fontFamily',ff)
        fw=tobj.get('fontWeight',fw); fst=tobj.get('fontStyle',fst)
        ta=tobj.get('textAlign',ta)
        if not robj:
            tl=tobj.get('left',0); tt=tobj.get('top',0)
            tw_=tobj.get('width',0)*tobj.get('scaleX',1); th_=tobj.get('height',0)*tobj.get('scaleY',1)
            tox=tobj.get('originX','left'); toy=tobj.get('originY','top')
            if tox=='center': tl-=tw_/2
            if toy=='center': tt-=th_/2
            al=gl+tl*gsx; at=gt+tt*gsy; aw=tw_*gsx; ah=th_*gsy
    x,y,w,h=fabric_to_ppt_coords(al,at,aw,ah)
    txBox=slide.shapes.add_textbox(x,y,w,h)
    tf=txBox.text_frame; tf.word_wrap=True; p=tf.paragraphs[0]
    if ta=='center': p.alignment=PP_ALIGN.CENTER
    elif ta=='right': p.alignment=PP_ALIGN.RIGHT
    r=p.add_run(); r.text=tc
    apply_run_style(r,fs,fc,ff,fw,fst,True,False)
    if purl:
        lu=purl
        if purl.startswith("/uploads/") and upload_dir:
            rp=purl.lstrip("/uploads/")
            fp=Path(upload_dir).resolve()/rp
            if not fp.exists(): fp=Path(upload_dir).resolve().parent/purl.lstrip("/")
            if fp.exists(): lu=fp.as_uri()
        r.hyperlink.address=lu
