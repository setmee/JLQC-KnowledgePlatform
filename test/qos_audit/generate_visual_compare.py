"""生成PPT原始内容 vs 转换输出的可视化对比HTML"""
import json, sys, io, os, base64

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

GT_PATH = r'd:\DevelopmentRequirements\demo4\demo4\test\qos_audit\groundtruth.json'
RESULT_PATH = r'd:\DevelopmentRequirements\demo4\demo4\test\qos_audit\conversion_result_v2.json'
IMG_DIR = r'd:\DevelopmentRequirements\demo4\demo4\test\qos_audit\slides_output_v2'
OUTPUT = r'd:\DevelopmentRequirements\demo4\demo4\test\qos_audit\visual_compare.html'

gt = json.load(open(GT_PATH, 'r', encoding='utf-8'))
result = json.load(open(RESULT_PATH, 'r', encoding='utf-8'))

# PPT幻灯片尺寸（英寸）
slide_w_in = gt.get("slide_width_in", 13.333)
slide_h_in = gt.get("slide_height_in", 7.5)
# EMU per inch
EMU_PER_INCH = 914400

pages_html = []
for i in range(min(len(gt["pages"]), len(result["pages"]), 20)):  # 前20页
    gt_page = gt["pages"][i]
    res_page = result["pages"][i]
    
    # 读取转换后的图片
    img_path = os.path.join(IMG_DIR, f"page_{i}.png")
    img_b64 = ""
    if os.path.exists(img_path):
        with open(img_path, 'rb') as f:
            img_b64 = base64.b64encode(f.read()).decode()
    
    # 转换后图片尺寸
    img_w = res_page.get("width", 2667)
    img_h = res_page.get("height", 1500)
    scale_x = img_w / (slide_w_in * EMU_PER_INCH)  # EMU -> pixels
    scale_y = img_h / (slide_h_in * EMU_PER_INCH)
    
    # PPT原始文本形状 - 红色框
    pptx_overlays = ""
    pptx_texts = []
    for shape in gt_page.get("shapes", []):
        if shape.get("type") == "TEXT_BOX" or (shape.get("text_info") and shape["text_info"].get("full_text", "").strip()):
            ti = shape.get("text_info", {})
            if not ti:
                continue
            text = ti.get("full_text", "").strip()
            if not text:
                continue
            
            # EMU坐标转像素
            x_px = shape["left_emu"] * scale_x
            y_px = shape["top_emu"] * scale_y
            w_px = shape["width_emu"] * scale_x
            h_px = shape["height_emu"] * scale_y
            
            left_pct = x_px / img_w * 100
            top_pct = y_px / img_h * 100
            w_pct = w_px / img_w * 100
            h_pct = h_px / img_h * 100
            
            # 获取字体信息
            font_info = ""
            for para in ti.get("paragraphs", []):
                for run in para.get("runs", []):
                    fn = run.get("font_name", "?")
                    fs = run.get("font_size_pt", "?")
                    fc = run.get("font_color", "")
                    font_info += f"{fn} {fs}pt"
                    if fc:
                        font_info += f" color:{fc}"
                    font_info += "; "
                break
            
            escaped = text[:80].replace('"', '"').replace('<', '<')
            pptx_overlays += f'<div class="pptx-box" style="left:{left_pct:.2f}%;top:{top_pct:.2f}%;width:{w_pct:.2f}%;height:{h_pct:.2f}%" title="[PPTX] {escaped}&#10;Font: {font_info}"></div>'
            pptx_texts.append(f'<div class="text-item pptx-item"><b>PPTX:</b> <span class="font-info">{font_info}</span><br/><span class="text-preview">{escaped}</span></div>')
    
    # 转换后的文本块 - 绿色框
    pdf_overlays = ""
    pdf_texts = []
    for t in res_page.get("texts", []):
        left_pct = t["x"] / img_w * 100
        top_pct = t["y"] / img_h * 100
        w_pct = t["w"] / img_w * 100
        h_pct = t["h"] / img_h * 100
        escaped = t["text"][:80].replace('"', '"').replace('<', '<')
        
        # 获取字体
        font_info = ""
        for span in (t.get("spans") or []):
            font_info += f"{span.get('font','?')} {span.get('size',0)}pt; "
            break
        
        pdf_overlays += f'<div class="pdf-box" style="left:{left_pct:.2f}%;top:{top_pct:.2f}%;width:{w_pct:.2f}%;height:{h_pct:.2f}%" title="[PDF] {escaped}&#10;Font: {font_info}"></div>'
        pdf_texts.append(f'<div class="text-item pdf-item"><b>PDF:</b> <span class="font-info">{font_info}</span><br/><span class="text-preview">{escaped}</span></div>')
    
    # 其他shape（图片、自选图形等）
    other_shapes = ""
    for shape in gt_page.get("shapes", []):
        if shape.get("type") in ["PICTURE", "AUTO_SHAPE", "GROUP_SHAPE"]:
            x_px = shape["left_emu"] * scale_x
            y_px = shape["top_emu"] * scale_y
            w_px = shape["width_emu"] * scale_x
            h_px = shape["height_emu"] * scale_y
            left_pct = x_px / img_w * 100
            top_pct = y_px / img_h * 100
            w_pct = w_px / img_w * 100
            h_pct = h_px / img_h * 100
            
            color = "rgba(0,0,255,0.3)" if shape["type"] == "PICTURE" else "rgba(255,165,0,0.3)"
            border = "blue" if shape["type"] == "PICTURE" else "orange"
            other_shapes += f'<div class="other-box" style="left:{left_pct:.2f}%;top:{top_pct:.2f}%;width:{w_pct:.2f}%;height:{h_pct:.2f}%;border-color:{border};background:{color}" title="[{shape["type"]}] {shape.get("name","")}"></div>'
    
    pages_html.append(f'''
    <div class="page-section" id="page-{i}">
        <div class="page-header">
            <h3>第 {i+1} 页</h3>
            <div class="stats">
                <span class="badge pptx">PPTX文本框: {gt_page["summary"]["text_shapes"]}</span>
                <span class="badge pdf">PDF文本块: {len(res_page["texts"])}</span>
                <span class="badge img">图片/形状: {gt_page["summary"]["image_shapes"]}</span>
                <span class="badge grp">GROUP: {gt_page["summary"]["group_shapes"]}</span>
            </div>
        </div>
        <div class="compare-container">
            <div class="slide-container">
                <img src="data:image/png;base64,{img_b64}" />
                <div class="overlay">
                    {pptx_overlays}
                    {pdf_overlays}
                    {other_shapes}
                </div>
                <div class="legend">
                    <span class="legend-pptx">■ PPTX原始文本框位置</span>
                    <span class="legend-pdf">■ PDF转换后文本块位置</span>
                    <span class="legend-other">■ 图片/形状</span>
                </div>
            </div>
            <div class="text-panel">
                <h4>文本内容对比</h4>
                <div class="text-list">
                    {"".join(pptx_texts[:10])}
                    {"".join(pdf_texts[:10])}
                </div>
            </div>
        </div>
    </div>''')

css = """
body{font-family:"Microsoft YaHei",sans-serif;margin:0;padding:20px;background:#f5f5f5}
h1{color:#333;border-bottom:3px solid #4CAF50;padding-bottom:10px}
.page-section{background:#fff;margin:20px 0;padding:20px;border-radius:8px;box-shadow:0 2px 8px rgba(0,0,0,.1)}
.page-header{display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;flex-wrap:wrap}
.badge{display:inline-block;padding:3px 8px;border-radius:4px;font-size:12px;margin:0 4px}
.badge.pptx{background:#FFEBEE;color:#C62828}
.badge.pdf{background:#E8F5E9;color:#2E7D32}
.badge.img{background:#E3F2FD;color:#1565C0}
.badge.grp{background:#FFF3E0;color:#E65100}
.compare-container{display:flex;gap:20px}
.slide-container{position:relative;flex:2}
.slide-container img{width:100%;display:block}
.overlay{position:absolute;top:0;left:0;width:100%;height:100%}
.pptx-box{position:absolute;border:2px solid red;background:rgba(255,0,0,0.1);cursor:pointer}
.pptx-box:hover{background:rgba(255,0,0,0.3)}
.pdf-box{position:absolute;border:2px solid green;background:rgba(0,255,0,0.1);cursor:pointer}
.pdf-box:hover{background:rgba(0,255,0,0.3)}
.other-box{position:absolute;border:1px dashed;cursor:pointer}
.text-panel{flex:1;max-height:600px;overflow-y:auto;border-left:1px solid #eee;padding-left:15px}
.text-panel h4{margin-top:0;color:#666}
.text-item{padding:6px 8px;margin:4px 0;border-radius:4px;font-size:12px;line-height:1.4}
.pptx-item{background:#FFEBEE;border-left:3px solid #C62828}
.pdf-item{background:#E8F5E9;border-left:3px solid #2E7D32}
.font-info{color:#666;font-size:11px}
.text-preview{color:#333}
.legend{margin-top:10px;font-size:12px;color:#666}
.legend span{margin-right:15px}
.legend-pptx{color:red}
.legend-pdf{color:green}
.legend-other{color:blue}
.nav{position:fixed;bottom:20px;right:20px;z-index:999;display:flex;gap:8px}
.nav button{padding:10px 16px;border:none;border-radius:6px;cursor:pointer;font-size:14px;box-shadow:0 2px 8px rgba(0,0,0,.2)}
"""

js = """
let current=0;
const pages=document.querySelectorAll('.page-section');
function showPage(n){pages.forEach((p,i)=>p.style.display=i===n?'block':'none');current=n;window.scrollTo(0,0)}
function nextPage(){showPage(Math.min(current+1,pages.length-1))}
function prevPage(){showPage(Math.max(current-1,0))}
document.addEventListener('keydown',e=>{if(e.key==='ArrowDown'||e.key==='ArrowRight')nextPage();if(e.key==='ArrowUp'||e.key==='ArrowLeft')prevPage()});
showPage(0);
"""

html = f'''<!DOCTYPE html>
<html lang="zh-CN">
<head><meta charset="UTF-8"><title>QOS1.0 PPTX vs 转换结果 可视化对比</title>
<style>{css}</style></head>
<body>
<h1>📊 QOS1.0 — PPTX原始 vs 转换输出 对比</h1>
<p>红色框=PPTX原始文本框位置 | 绿色框=PDF转换后文本块位置 | 蓝色=图片 | 橙色=形状 | 鼠标悬停查看详情 | 方向键翻页</p>
{''.join(pages_html)}
<div class="nav">
<button onclick="prevPage()" style="background:#fff;color:#333">⬆ 上一页</button>
<button onclick="nextPage()" style="background:#4CAF50;color:#fff">下一页 ⬇</button>
</div>
<script>{js}</script>
</body></html>'''

with open(OUTPUT, 'w', encoding='utf-8') as f:
    f.write(html)

print(f"可视化对比已生成: {OUTPUT}")
print(f"大小: {os.path.getsize(OUTPUT)/1024/1024:.1f} MB")