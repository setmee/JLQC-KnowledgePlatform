"""
PPT导出 - 表格处理模块

功能：表格检测(标志+启发式)、line坐标分析→网格、textbox→单元格映射、边框设置
"""
from pptx.util import Emu
from pptx.enum.text import PP_ALIGN
from .utils import fabric_to_ppt_coords, CANVAS_W, CANVAS_H, SLIDE_W, SLIDE_H, apply_run_style

def is_table_heuristic(obj):
    """启发式检测：Group中同时有line和textbox"""
    ch=obj.get('objects',[])
    if len(ch)<3: return False
    return any(c.get('type')=='line' for c in ch) and any(c.get('type') in('textbox','i-text') for c in ch)

def _set_cell_border(cell, color="000000", width="12700"):
    """设置单元格四边实线边框"""
    from pptx.oxml.ns import qn
    from lxml import etree
    tc=cell._tc; tcPr=tc.get_or_add_tcPr()
    for bn in ['a:lnL','a:lnR','a:lnT','a:lnB']:
        b=tcPr.find(qn(bn))
        if b is not None: tcPr.remove(b)
        b=etree.SubElement(tcPr,qn(bn)); b.set('w',width); b.set('cap','flat'); b.set('cmpd','sng')
        sf=etree.SubElement(b,qn('a:solidFill')); sc=etree.SubElement(sf,qn('a:srgbClr')); sc.set('val',color)

def add_table_group(slide, obj, upload_dir=None, department_code=None):
    """添加表格Group到PPT幻灯片"""
    objects=obj.get('objects',[]); gl=obj.get('left',0); gt=obj.get('top',0)
    gsx=obj.get('scaleX',1); gsy=obj.get('scaleY',1)
    gw=obj.get('width',0); gh=obj.get('height',0)
    gox=obj.get('originX','left'); goy=obj.get('originY','top')
    if not objects: return
    lines=[o for o in objects if o.get('type')=='line']
    tbs=[o for o in objects if o.get('type') in('textbox','i-text')]
    if not lines: return
    gcx=gl if gox=='center' else gl+gw*gsx/2
    gcy=gt if goy=='center' else gt+gh*gsy/2
    xp,yp=set(),set()
    for li,lo in enumerate(lines):
        x1,y1,x2,y2=lo.get('x1',0),lo.get('y1',0),lo.get('x2',0),lo.get('y2',0)
        ll,lt=lo.get('left',0),lo.get('top',0)
        lw,lh=lo.get('width',0),lo.get('height',0)
        lsx,lsy=lo.get('scaleX',1),lo.get('scaleY',1)
        lox,loy=lo.get('originX','left'),lo.get('originY','top')
        cx=ll if lox=='center' else ll+lw*lsx/2
        cy=lt if loy=='center' else lt+lh*lsy/2
        ax1,ay1=cx+x1*lsx,cy+y1*lsy; ax2,ay2=cx+x2*lsx,cy+y2*lsy
        if abs(ay1-ay2)<5:
            yp.add(round(ay1)); xp.add(round(min(ax1,ax2))); xp.add(round(max(ax1,ax2)))
        elif abs(ax1-ax2)<5:
            xp.add(round(ax1)); yp.add(round(min(ay1,ay2))); yp.add(round(max(ay1,ay2)))
        else:
            xp.update([round(ax1),round(ax2)]); yp.update([round(ay1),round(ay2)])
    if len(xp)<2 or len(yp)<2: return
    sx_,sy_=sorted(xp),sorted(yp)
    rows,cols=len(sy_)-1,len(sx_)-1
    if rows<=0 or cols<=0: return
    tl=gcx+sx_[0]*gsx; tt=gcy+sy_[0]*gsy
    tw=(sx_[-1]-sx_[0])*gsx; th=(sy_[-1]-sy_[0])*gsy
    x,y,w,h=fabric_to_ppt_coords(tl,tt,tw,th)
    cws=[(sx_[i+1]-sx_[i])/(sx_[-1]-sx_[0]) for i in range(cols)]
    rhs=[(sy_[i+1]-sy_[i])/(sy_[-1]-sy_[0]) for i in range(rows)]
    sh=slide.shapes.add_table(rows,cols,x,y,w,h); tbl=sh.table
    for i,c in enumerate(tbl.columns):
        if i<len(cws): c.width=Emu(int(w*cws[i]))
    for i,r in enumerate(tbl.rows):
        if i<len(rhs): r.height=Emu(int(h*rhs[i]))
    for ri in range(rows):
        for ci in range(cols): _set_cell_border(tbl.cell(ri,ci))
    for tb in tbs:
        tleft,ttop=tb.get('left',0),tb.get('top',0)
        tox,toy=tb.get('originX','left'),tb.get('originY','top')
        tw_,th_=tb.get('width',0),tb.get('height',0)
        ccx=tleft; ccy=ttop
        if tox=='center': ccx=tleft-tw_/2
        if toy=='center': ccy=ttop-th_/2
        ci,ri=-1,-1
        for c in range(cols):
            if sx_[c]<=ccx+1<sx_[c+1]: ci=c; break
        for r in range(rows):
            if sy_[r]<=ccy+1<sy_[r+1]: ri=r; break
        if ri<0 or ci<0: continue
        co=tbl.cell(ri,ci)
        txt=tb.get('text',''); fs=tb.get('fontSize',14); fc=tb.get('fill','#333333')
        ff=tb.get('fontFamily','Arial'); ta=tb.get('textAlign','center')
        fw=tb.get('fontWeight','normal'); fst=tb.get('fontStyle','normal')
        ul=tb.get('underline',False); lt=tb.get('linethrough',False)
        tf=co.text_frame; tf.clear(); p=tf.paragraphs[0]
        if ta=='center': p.alignment=PP_ALIGN.CENTER
        elif ta=='right': p.alignment=PP_ALIGN.RIGHT
        else: p.alignment=PP_ALIGN.LEFT
        r=p.add_run(); r.text=txt
        apply_run_style(r,fs,fc,ff,fw,fst,ul,lt)
