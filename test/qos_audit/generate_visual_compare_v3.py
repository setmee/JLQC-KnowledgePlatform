"""生成V3的可视化对比，同时展示V2和V3的图片差异"""
import json, sys, io, os, base64

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

GT_PATH = r'd:\DevelopmentRequirements\demo4\demo4\test\qos_audit\groundtruth.json'
V3_RESULT = r'd:\DevelopmentRequirements\demo4\demo4\test\qos_audit\conversion_result_v3.json'
V3_IMG_DIR = r'd:\DevelopmentRequirements\demo4\demo4\test\qos_audit\slides_output_v3'
OUTPUT = r'd:\DevelopmentRequirements\demo4\demo4\test\qos_audit\visual_compare_v3.html'

gt = json.load(open(GT_PATH, 'r', encoding='utf-8'))
v3 = json.load(open(V3_RESULT, 'r', encoding='utf-8'))

slide_w_in = gt.get("slide_width_in", 13.333)
slide_h_in = gt.get("slide_height_in", 7.5)
EMU_PER_INCH = 914400

pages_html = []
for i in range(min(len(gt["pages"]), len(v3["pages"]), 20)):
    gt_page = gt["pages"][i]
    v3_page = v3["pages"][i]
    
    img_path = os.path.join(V3_IMG_DIR, f"page_{i}.png")
    img_b64 = ""
    if os.path.exists(img_path):
        with open(img_path, 'rb') as f:
            img_b64 = base64.b64encode(f.read()).decode()
    
    img_w = v3_page.get("width", 2667)
    img_h = v3_page.get("height", 1500)
    scale_x = img_w / (slide_w_in * EMU_PER_INCH)
    scale_y = img_h / (slide_h_in * EMU_PER_INCH)
    
    # PPT原始文本框 - 红色
    pptx_overlays = ""
    pptx_info = []
    for shape in gt_page.get("shapes", []):
        ti = shape.get("text_info")
        if not ti or not ti.get("full_text", "").strip():
            continue
        text = ti["full_text"].strip()
        x_pct = shape["left_emu"] * scale_x / img_w * 100
        y_pct = shape["top_emu"] * scale_y / img_h * 100
        w_pct = shape["width_emu"] * scale_x / img_w * 100
        h_pct = shape["height_emu"] * scale_y / img_h * 100
        
        esc = text[:80].replace('"', '"').replace('<', '<')
        font = ""
        for p in ti.get("paragraphs", []):
            for r in p.get("runs", []):
                font += f"{r.get('font_name','?')} {r.get('font_size_pt','?')}pt"
                if r.get('font_color'): font += f" #{r['font_color']}"
                font += "; "
            break
        
        pptx_overlays += f'<div class="pptx-box" style="left:{x_pct:.2f}%;top:{y_pct:.2f}%;width:{w_pct:.2f}%;height:{h_pct:.2f}%" title="[PPTX] {esc}&#10;{font}"></div>'
        pptx_info.append(f'<div class="info pptx-info">🔴 PPTX: {esc}<br/><span class="font">{font}</span></div>')
    
    # V3文本块 - 绿色
    v3_overlays = ""
    v3_info = []
    for t in v3_page.get("texts", []):
        x_pct = t["x"] / img_w * 100
        y_pct = t["y"] / img_h * 100
        w_pct = t["w"] / img_w * 100
        h_pct = t["h"] / img_h * 100
        esc = t["text"][:80].replace('"', '"').replace('<', '<')
        font = ""
        for s in (t.get("spans") or [])[:1]:
            font = f"{s.get('font','?')} {s.get('size',0)}pt"
        
        v3_overlays += f'<div class="v3-box" style="left:{x_pct:.2f}%;top:{y_pct:.2f}%;width:{w_pct:.2f}%;height:{h_pct:.2f}%" title="[V3] {esc}&#10;{font}"></div>'
        v3_info.append(f'<div class="info v3-info">🟢 V3: {esc}<br/><span class="font">{font}</span></div>')
    
    # 非文本形状
    other = ""
    for shape in gt_page.get("shapes", []):
        if shape.get("type") in ["PICTURE", "AUTO_SHAPE", "GROUP_SHAPE"]:
            x_pct = shape["left_emu"] * scale_x / img_w * 100
            y_pct = shape["top_emu"] * scale_y / img_h * 100
            w_pct = shape["width_emu"] * scale_x / img_w * 100
            h_pct = shape["height_emu"] * scale_y / img_h * 100
            bc = "blue" if shape["type"] == "PICTURE" else "orange"
            other += f'<div class="other" style="left:{x_pct:.2f}%;top:{y_pct:.2f}%;width:{w_pct:.2f}%;height:{h_pct:.2f}%;border-color:{bc}" title="{shape["type"]} {shape.get("name","")}"></div>'
    
    pages_html.append(f'''
    <div class="page-section" id="page-{i}">
        <div class="hdr">
            <h3>第 {i+1} 页</h3>
            <div class="badges">
                <span class="b pptx">PPTX文本: {gt_page["summary"]["text_shapes"]}</span>
                <span class="b v3">V3块: {len(v3_page["texts"])}</span>
                <span class="b img">图片: {gt_page["summary"]["image_shapes"]}</span>
            </div>
        </div>
        <div class="main">
            <div class="slide">
                <img src="data:image/png;base64,{img_b64}" />
                <div class="ov">{pptx_overlays}{v3_overlays}{other}</div>
            </div>
            <div class="panel">
                <h4>位置对比</h4>
                <div class="info-list">{"".join(pptx_info[:8])}{"".join(v3_info[:8])}</div>
            </div>
        </div>
    </div>''')

css = """
body{font-family:"Microsoft YaHei",sans-serif;margin:0;padding:20px;background:#1a1a2e;color:#eee}
h1{color:#e94560;border-bottom:2px solid #e94560}
.page-section{background:#16213e;margin:15px 0;padding:15px;border-radius:8px}
.hdr{display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;margin-bottom:8px}
.b{display:inline-block;padding:2px 8px;border-radius:4px;font-size:11px;margin:0 3px}
.b.pptx{background:#e94560;color:#fff}
.b.v3{background:#0f3460;color:#a8e6cf}
.b.img{background:#533483;color:#ddd}
.main{display:flex;gap:15px}
.slide{position:relative;flex:2}
.slide img{width:100%;display:block;border-radius:4px}
.ov{position:absolute;top:0;left:0;width:100%;height:100%}
.pptx-box{position:absolute;border:2px solid #e94560;background:rgba(233,69,96,0.15);cursor:pointer}
.pptx-box:hover{background:rgba(233,69,96,0.4)}
.v3-box{position:absolute;border:2px solid #a8e6cf;background:rgba(168,230,207,0.15);cursor:pointer}
.v3-box:hover{background:rgba(168,230,207,0.4)}
.other{position:absolute;border:1px dashed;opacity:0.5}
.panel{flex:1;max-height:500px;overflow-y:auto;background:#0f3460;border-radius:4px;padding:10px}
.panel h4{margin:0 0 8px;color:#a8e6cf;font-size:13px}
.info{padding:5px 8px;margin:3px 0;border-radius:3px;font-size:11px;line-height:1.3}
.pptx-info{background:rgba(233,69,96,0.2);border-left:2px solid #e94560}
.v3-info{background:rgba(168,230,207,0.15);border-left:2px solid #a8e6cf}
.font{color:#888;font-size:10px}
.legend{margin-top:8px;font-size:11px}
.legend span{margin-right:12px}
.l-pptx{color:#e94560}
.l-v3{color:#a8e6cf}
.nav{position:fixed;bottom:20px;right:20px;z-index:999;display:flex;gap:8px}
.nav button{padding:10px 16px;border:none;border-radius:6px;cursor:pointer;font-size:14px}
"""

js = """
let c=0;const ps=document.querySelectorAll('.page-section');
function show(n){ps.forEach((p,i)=>p.style.display=i===n?'block':'none');c=n;window.scrollTo(0,0)}
document.addEventListener('keydown',e=>{if(e.key==='ArrowDown'||e.key==='ArrowRight')show(Math.min(c+1,ps.length-1));if(e.key==='ArrowUp'||e.key==='ArrowLeft')show(Math.max(c-1,0))});
show(0);
"""

html = f'''<!DOCTYPE html><html lang="zh-CN">
<head><meta charset="UTF-8"><title>QOS1.0 V3 PPTX vs 转换对比</title>
<style>{css}</style></head>
<body>
<h1>V3: PPTX原始位置 vs impress_pdf_Export转换</h1>
<div class="legend"><span class="l-pptx">🔴 红框=PPTX原始文本框</span><span class="l-v3">🟢 绿框=V3转换文本块</span></div>
<p>方向键翻页 | 鼠标悬停查看详情</p>
{''.join(pages_html)}
<div class="nav">
<button onclick="show(Math.max(c-1,0))" style="background:#fff">⬆</button>
<button onclick="show(Math.min(c+1,ps=document.querySelectorAll('.page-section').length-1))" style="background:#a8e6cf">⬇</button>
</div>
<script>{js}</script>
</body></html>'''

with open(OUTPUT, 'w', encoding='utf-8') as f:
    f.write(html)
print(f"V3对比已生成: {OUTPUT}")
print(f"大小: {os.path.getsize(OUTPUT)/1024/1024:.1f} MB")