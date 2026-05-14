"""
PPT导出 - 文本框处理模块

功能：文本框定位、样式导出、v5格式转换、缩放字号同步、多行文本处理
"""
import json
from pptx.enum.text import PP_ALIGN
from .utils import fabric_to_ppt_coords, apply_run_style

def convert_v5_styles(styles, text):
    """将fabric.js v5 styles格式 [{start,end,style}] 转为v4 {lineIdx:{charIdx:style}}"""
    if not styles or not isinstance(styles, list): return {}
    result = {}
    line_starts = [0]
    for i, ch in enumerate(text):
        if ch == '\n': line_starts.append(i + 1)
    for sr in styles:
        start, end, style = sr.get('start',0), sr.get('end',0), sr.get('style',{})
        if not style: continue
        for li in range(len(line_starts)):
            ls = line_starts[li]
            le = line_starts[li+1]-1 if li+1 < len(line_starts) else len(text)
            os_, oe = max(start,ls), min(end,le)
            if os_ >= oe: continue
            cs, ce = os_-ls, oe-ls
            lk = str(li)
            if lk not in result: result[lk] = {}
            for ci in range(cs, ce): result[lk][str(ci)] = dict(style)
    return result

def add_styled_line(paragraph, line, line_styles, dfs, dfill, dfam, dw, ds, du, dl, sy=1):
    """处理带字符级样式的文本行，相邻相同样式字符合并"""
    if not line: return
    groups = []
    ct, cs = "", None
    for ci in range(len(line)):
        co = line_styles.get(str(ci), {})
        cfs = co.get('fontSize', dfs)
        efs = cfs if cfs == dfs else cfs * sy
        sk = (efs, co.get('fill',dfill), co.get('fontFamily',dfam),
              co.get('fontWeight',dw), co.get('fontStyle',ds),
              co.get('underline',du), co.get('linethrough',dl))
        if cs is None: cs, ct = sk, line[ci]
        elif sk == cs: ct += line[ci]
        else: groups.append((ct,cs)); cs, ct = sk, line[ci]
    if ct: groups.append((ct,cs))
    for t, sk in groups:
        (sz,fl,fm,wt,st,un,lt) = sk
        r = paragraph.add_run(); r.text = t
        apply_run_style(r, sz, fl, fm, wt, st, un, lt)

def add_textbox(slide, obj):
    """添加文本框到PPT幻灯片"""
    left = obj.get('left',0); top = obj.get('top',0)
    width = obj.get('width',200); height = obj.get('height',50)
    sx = obj.get('scaleX',1); sy = obj.get('scaleY',1)
    ox = obj.get('originX','left'); oy = obj.get('originY','top')
    aw, ah = width*sx, height*sy
    if ox=='center': left -= aw/2
    elif ox=='right': left -= aw
    if oy=='center': top -= ah/2
    elif oy=='bottom': top -= ah
    x,y,w,h = fabric_to_ppt_coords(left, top, aw, ah)
    txBox = slide.shapes.add_textbox(x,y,w,h)
    tf = txBox.text_frame; tf.word_wrap = True
    text = obj.get('text','')
    if not text: return
    fs = obj.get('fontSize',20); fc = obj.get('fill','#333333')
    ff = obj.get('fontFamily','Arial'); ta = obj.get('textAlign','left')
    fw = obj.get('fontWeight','normal'); fst = obj.get('fontStyle','normal')
    ul = obj.get('underline',False); lt = obj.get('linethrough',False)
    efs = fs * sy
    if isinstance(fw,(int,float)): fw = 'bold' if fw>=600 else 'normal'
    if isinstance(fst,(int,float)): fst = 'italic' if fst else 'normal'
    rs = obj.get('styles',{})
    styles = convert_v5_styles(rs,text) if isinstance(rs,list) else (rs if isinstance(rs,dict) else {})
    lines = text.split('\n')
    for li, line in enumerate(lines):
        p = tf.paragraphs[0] if li==0 else tf.add_paragraph()
        if ta=='center': p.alignment=PP_ALIGN.CENTER
        elif ta=='right': p.alignment=PP_ALIGN.RIGHT
        else: p.alignment=PP_ALIGN.LEFT
        ls = styles.get(str(li),{})
        if ls: add_styled_line(p,line,ls,efs,fc,ff,fw,fst,ul,lt,sy)
        else:
            r=p.add_run(); r.text=line
            apply_run_style(r,efs,fc,ff,fw,fst,ul,lt)
    lurl = obj.get('linkUrl')
    if lurl and tf.paragraphs:
        for r in tf.paragraphs[0].runs: r.hyperlink.address = lurl
