"""生成V2 vs V3逐页图片对比（前10页）"""
import json, sys, io, os, base64
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

V2_DIR = r'd:\DevelopmentRequirements\demo4\demo4\test\qos_audit\slides_output_v2'
V3_DIR = r'd:\DevelopmentRequirements\demo4\demo4\test\qos_audit\slides_output_v3'
GT_PATH = r'd:\DevelopmentRequirements\demo4\demo4\test\qos_audit\groundtruth.json'
OUTPUT = r'd:\DevelopmentRequirements\demo4\demo4\test\qos_audit\v2_vs_v3_compare.html'

gt = json.load(open(GT_PATH, 'r', encoding='utf-8'))

pages = []
for i in range(min(10, len(gt["pages"]))):
    v2_path = os.path.join(V2_DIR, f"page_{i}.png")
    v3_path = os.path.join(V3_DIR, f"page_{i}.png")
    v2_b64, v3_b64 = "", ""
    if os.path.exists(v2_path):
        with open(v2_path, 'rb') as f:
            v2_b64 = base64.b64encode(f.read()).decode()
    if os.path.exists(v3_path):
        with open(v3_path, 'rb') as f:
            v3_b64 = base64.b64encode(f.read()).decode()
    if not v2_b64 and not v3_b64:
        continue
    pages.append('''
    <div class="page" id="p{i}">
        <h3>第 {n} 页</h3>
        <div class="compare">
            <div class="side"><div class="label v2">V2 (writer_pdf_Export)</div><img src="data:image/png;base64,{v2}" /></div>
            <div class="side"><div class="label v3">V3 (impress_pdf_Export)</div><img src="data:image/png;base64,{v3}" /></div>
        </div>
    </div>'''.format(i=i, n=i+1, v2=v2_b64, v3=v3_b64))

css = """
body{font-family:"Microsoft YaHei",sans-serif;margin:0;padding:20px;background:#111;color:#fff}
h1{color:#4CAF50} .page{margin:20px 0;padding:15px;background:#1a1a1a;border-radius:8px}
.page h3{margin:0 0 10px;color:#aaa} .compare{display:flex;gap:10px}
.side{flex:1;text-align:center} .side img{width:100%;border-radius:4px;border:2px solid #333}
.side img:hover{border-color:#4CAF50} .label{padding:5px 10px;font-size:12px;font-weight:bold;margin-bottom:5px;border-radius:3px}
.v2{background:#c62828;color:#fff} .v3{background:#2E7D32;color:#fff}
.nav{position:fixed;bottom:20px;right:20px;z-index:999;display:flex;gap:8px}
.nav button{padding:10px 16px;border:none;border-radius:6px;cursor:pointer;font-size:14px}
"""
js = """
var c=0,ps=document.querySelectorAll('.page');
function show(n){for(var i=0;i<ps.length;i++)ps[i].style.display=i===n?'block':'none';c=n;window.scrollTo(0,0)}
document.addEventListener('keydown',function(e){if(e.key==='ArrowDown'||e.key==='ArrowRight')show(Math.min(c+1,ps.length-1));if(e.key==='ArrowUp'||e.key==='ArrowLeft')show(Math.max(c-1,0))});
show(0);
"""
html = '<!DOCTYPE html><html lang="zh-CN"><head><meta charset="UTF-8"><title>V2 vs V3</title><style>' + css + '</style></head><body>'
html += '<h1>V2 (writer) vs V3 (impress) Filter Comparison</h1><p>Left=V2 | Right=V3 | Arrow keys to navigate</p>'
html += ''.join(pages)
html += '<div class="nav"><button onclick="show(Math.max(c-1,0))" style="background:#fff">&#x2B06;</button>'
html += '<button onclick="show(Math.min(c+1,ps.length-1))" style="background:#4CAF50;color:#fff">&#x2B07;</button></div>'
html += '<script>' + js + '</script></body></html>'

with open(OUTPUT, 'w', encoding='utf-8') as f:
    f.write(html)
print(f"Done: {OUTPUT} ({os.path.getsize(OUTPUT)/1024/1024:.1f} MB)")