"""生成PPT原始内容 vs 网页Fabric.js渲染的对比HTML"""
import json, sys, io, os, base64
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

GT_PATH = r'd:\DevelopmentRequirements\demo4\demo4\test\qos_audit\groundtruth.json'
WEB_PATH = r'd:\DevelopmentRequirements\demo4\uploads\SCdata\docs\2.json'
V3_DIR = r'd:\DevelopmentRequirements\demo4\demo4\test\qos_audit\slides_output_v3'
OUTPUT = r'd:\DevelopmentRequirements\demo4\demo4\test\qos_audit\pptx_vs_web_compare.html'

gt = json.load(open(GT_PATH, 'r', encoding='utf-8'))
web = json.load(open(WEB_PATH, 'r', encoding='utf-8'))

slide_w = gt.get("slide_width_in", 13.333)
slide_h = gt.get("slide_height_in", 7.5)
EMU_PER_INCH = 914400
WEB_SCALE = 1280  # Fabric.js canvas width

pages = []
for i in range(min(len(gt["pages"]), len(web["pages"]), 20)):
    gt_page = gt["pages"][i]
    web_page = web["pages"][i]
    
    # V3渲染图片作为参考背景
    img_path = os.path.join(V3_DIR, f"page_{i}.png")
    img_b64 = ""
    if os.path.exists(img_path):
        with open(img_path, 'rb') as f:
            img_b64 = base64.b64encode(f.read()).decode()
    
    # 统计Fabric.js对象
    obj_types = {}
    for obj in web_page.get("objects", []):
        t = obj.get("type", "?")
        obj_types[t] = obj_types.get(t, 0) + 1
    
    type_str = " | ".join(f"{t}:{c}" for t, c in sorted(obj_types.items()))
    
    # PPT原始文本框数量
    gt_texts = gt_page["summary"]["text_shapes"]
    gt_imgs = gt_page["summary"]["image_shapes"]
    gt_groups = gt_page["summary"]["group_shapes"]
    
    # Fabric.js textbox数量
    web_texts = obj_types.get("textbox", 0) + obj_types.get("i-text", 0)
    web_rects = obj_types.get("rect", 0)
    web_lines = obj_types.get("line", 0)
    web_imgs = obj_types.get("image", 0)
    
    pages.append(f'''
    <div class="page" id="p{i}">
        <h3>第 {i+1} 页</h3>
        <div class="stats">
            <span class="tag pptx-tag">PPTX: 文本框{gt_texts} 图片{gt_imgs} 组合{gt_groups}</span>
            <span class="tag web-tag">Web Fabric.js: textbox:{web_texts} rect:{web_rects} line:{web_lines} image:{web_imgs}</span>
        </div>
        <div class="compare">
            <div class="side">
                <div class="label ref">参考: PDF渲染图 (V3)</div>
                <img src="data:image/png;base64,{img_b64}" />
            </div>
            <div class="side">
                <div class="label web">网页: Fabric.js对象列表</div>
                <div class="obj-list" id="obj-list-{i}"></div>
            </div>
        </div>
    </div>''')

# 生成Fabric.js对象的文本摘要（嵌入JS中）
web_data_summary = []
for i in range(min(len(web["pages"]), 20)):
    objs = web["pages"][i].get("objects", [])
    summary = []
    for obj in objs:
        t = obj.get("type", "?")
        x = round(obj.get("left", 0), 1)
        y = round(obj.get("top", 0), 1)
        w = round(obj.get("width", 0), 1)
        h = round(obj.get("height", 0), 1)
        fill = obj.get("fill", "")
        text = obj.get("text", "")[:40] if t in ["textbox", "i-text"] else ""
        summary.append(f"{t} ({x},{y}) {w}x{h} {fill} {text}")
    web_data_summary.append(summary)

css = """
body{font-family:"Microsoft YaHei",sans-serif;margin:0;padding:20px;background:#1a1a2e;color:#eee}
h1{color:#e94560;border-bottom:2px solid #e94560}
.page{margin:20px 0;padding:15px;background:#16213e;border-radius:8px}
.page h3{margin:0 0 8px;color:#a8e6cf}
.stats{margin-bottom:8px}
.tag{display:inline-block;padding:3px 8px;border-radius:4px;font-size:11px;margin:0 4px}
.pptx-tag{background:#e94560;color:#fff}
.web-tag{background:#0f3460;color:#a8e6cf}
.compare{display:flex;gap:10px}
.side{flex:1;text-align:center}
.side img{width:100%;border-radius:4px;border:2px solid #333}
.label{padding:5px 10px;font-size:12px;font-weight:bold;margin-bottom:5px;border-radius:3px}
.ref{background:#533483;color:#ddd}
.web{background:#2E7D32;color:#fff}
.obj-list{background:#111;border-radius:4px;padding:8px;text-align:left;max-height:500px;overflow-y:auto;font-size:10px;line-height:1.4;color:#ccc}
.obj-item{padding:2px 4px;border-bottom:1px solid #222}
.obj-item.textbox{color:#a8e6cf}
.obj-item.rect{color:#ffd93d}
.obj-item.line{color:#ff6b6b}
.obj-item.image{color:#6bcb77}
.nav{position:fixed;bottom:20px;right:20px;z-index:999;display:flex;gap:8px}
.nav button{padding:10px 16px;border:none;border-radius:6px;cursor:pointer;font-size:14px}
"""

html = f'''<!DOCTYPE html><html lang="zh-CN">
<head><meta charset="UTF-8"><title>PPTX原始 vs 网页Fabric.js对比</title>
<style>{css}</style></head>
<body>
<h1>QOS1.0 PPTX原始内容 vs 网页Fabric.js渲染对比</h1>
<p>此报告对比PPT原始结构与网页实际显示数据（Fabric.js JSON）</p>
<p>左侧=PDF渲染参考图 | 右侧=网页Fabric.js对象列表 | 方向键翻页</p>
{''.join(pages)}
<div class="nav">
<button onclick="nav(-1)" style="background:#fff">&#x2B06;</button>
<button onclick="nav(1)" style="background:#a8e6cf;color:#000">&#x2B07;</button>
</div>
<script>
var webData = {json.dumps(web_data_summary)};
for(var i=0;i<webData.length;i++){{
    var el=document.getElementById("obj-list-"+i);
    if(!el)continue;
    var html="";
    for(var j=0;j<webData[i].length;j++){{
        var cls=webData[i][j].split(" ")[0];
        html+='<div class="obj-item '+cls+'">'+webData[i][j]+'</div>';
    }}
    el.innerHTML=html;
}}
var c=0,ps=document.querySelectorAll('.page');
function show(n){{for(var i=0;i<ps.length;i++)ps[i].style.display=i===n?'block':'none';c=n;window.scrollTo(0,0)}}
function nav(d){{show(Math.max(0,Math.min(ps.length-1,c+d)))}}
document.addEventListener('keydown',function(e){{if(e.key==='ArrowDown')nav(1);if(e.key==='ArrowUp')nav(-1)}});
show(0);
</script></body></html>'''

with open(OUTPUT, 'w', encoding='utf-8') as f:
    f.write(html)
print(f"已生成: {OUTPUT}")
print(f"大小: {os.path.getsize(OUTPUT)/1024/1024:.1f} MB")