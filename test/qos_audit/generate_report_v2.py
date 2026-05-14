"""生成修复后的对比HTML报告"""
import json, sys, io, os, base64

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

GROUNDTRUTH_PATH = r'd:\DevelopmentRequirements\demo4\demo4\test\qos_audit\groundtruth.json'
OLD_RESULT_PATH = r'd:\DevelopmentRequirements\demo4\demo4\test\qos_audit\conversion_result.json'
NEW_RESULT_PATH = r'd:\DevelopmentRequirements\demo4\demo4\test\qos_audit\conversion_result_v2.json'
IMAGES_DIR = r'd:\DevelopmentRequirements\demo4\demo4\test\qos_audit\slides_output_v2'
REPORT_PATH = r'd:\DevelopmentRequirements\demo4\demo4\test\qos_audit\test_report_v2.html'

with open(GROUNDTRUTH_PATH, 'r', encoding='utf-8') as f:
    gt = json.load(f)
with open(OLD_RESULT_PATH, 'r', encoding='utf-8') as f:
    old_result = json.load(f)
with open(NEW_RESULT_PATH, 'r', encoding='utf-8') as f:
    new_result = json.load(f)

# 计算对比统计
old_total = sum(len(p["texts"]) for p in old_result["pages"])
new_total = sum(len(p["texts"]) for p in new_result["pages"])

# 构建页面数据
pages_html = []
for i in range(min(len(gt["pages"]), len(new_result["pages"]))):
    gt_page = gt["pages"][i]
    old_page = old_result["pages"][i] if i < len(old_result["pages"]) else None
    new_page = new_result["pages"][i]
    
    gt_count = gt_page["summary"]["text_shapes"]
    old_count = len(old_page["texts"]) if old_page else 0
    new_count = len(new_page["texts"])
    
    # 读取图片为base64
    img_filename = f"page_{i}.png"
    img_path = os.path.join(IMAGES_DIR, img_filename)
    img_b64 = ""
    if os.path.exists(img_path):
        with open(img_path, 'rb') as f:
            img_b64 = base64.b64encode(f.read()).decode()
    
    # 构建文本块HTML
    texts_html = ""
    base_w = new_page.get("width", 1920)
    base_h = new_page.get("height", 1080)
    for t in new_page["texts"]:
        left_pct = t["x"] / base_w * 100
        top_pct = t["y"] / base_h * 100
        w_pct = t["w"] / base_w * 100
        h_pct = t["h"] / base_h * 100
        escaped_text = t["text"][:60].replace('"', '"').replace('<', '<')
        texts_html += f'''<div class="tb" style="left:{left_pct:.2f}%;top:{top_pct:.2f}%;width:{w_pct:.2f}%;height:{h_pct:.2f}%" title="{escaped_text}"></div>'''
    
    # 变化指示
    diff_old = old_count - gt_count
    diff_new = new_count - gt_count
    improvement = abs(diff_new) < abs(diff_old)
    status = "✅" if abs(diff_new) <= 2 else ("📈" if improvement else "➡️")
    badge_cls = "improve" if improvement else "same"
    badge_txt = "改善" if improvement else "持平"
    
    pages_html.append(f'''
    <div class="page-section" id="page-{i}">
        <div class="page-header">
            <h3>{status} 第 {i+1} 页</h3>
            <div class="stats">
                <span class="badge gt">PPTX: {gt_count}项</span>
                <span class="badge old">修复前: {old_count}块</span>
                <span class="badge new">修复后: {new_count}块</span>
                <span class="badge {badge_cls}">{badge_txt}</span>
            </div>
        </div>
        <div class="slide-container" style="position:relative;display:inline-block;">
            <img src="data:image/png;base64,{img_b64}" style="max-width:100%;display:block;" />
            <div class="overlay">{texts_html}</div>
        </div>
    </div>''')

# Build HTML template parts separately to avoid f-string conflicts with JS/CSS braces
css_part = """
body{font-family:"Microsoft YaHei",sans-serif;margin:0;padding:20px;background:#f5f5f5}
h1{color:#333;border-bottom:3px solid #4CAF50;padding-bottom:10px}
.summary{background:#fff;padding:20px;border-radius:8px;margin:20px 0;box-shadow:0 2px 8px rgba(0,0,0,.1)}
.compare{display:grid;grid-template-columns:1fr 1fr 1fr;gap:20px;margin:20px 0}
.stat-card{background:#fff;padding:20px;border-radius:8px;text-align:center;box-shadow:0 2px 8px rgba(0,0,0,.1)}
.stat-card h3{margin:0;color:#666;font-size:14px}
.stat-card .num{font-size:36px;font-weight:bold;margin:10px 0}
.stat-card.old .num{color:#e53935}
.stat-card.new .num{color:#4CAF50}
.stat-card.gt .num{color:#1976D2}
.badge{display:inline-block;padding:3px 8px;border-radius:4px;font-size:12px;margin:0 4px}
.badge.gt{background:#E3F2FD;color:#1565C0}
.badge.old{background:#FFEBEE;color:#C62828}
.badge.new{background:#E8F5E9;color:#2E7D32}
.badge.improve{background:#C8E6C9;color:#1B5E20}
.badge.same{background:#FFF3E0;color:#E65100}
.page-section{background:#fff;margin:20px 0;padding:20px;border-radius:8px;box-shadow:0 2px 8px rgba(0,0,0,.1)}
.page-header{display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;flex-wrap:wrap}
.slide-container{position:relative;width:100%}
.overlay{position:absolute;top:0;left:0;width:100%;height:100%}
.tb{position:absolute;border:1px solid rgba(76,175,80,0.5);background:rgba(76,175,80,0.1);cursor:pointer}
.tb:hover{background:rgba(76,175,80,0.3)}
.nav{position:fixed;bottom:20px;right:20px;z-index:999;display:flex;gap:8px}
.nav button{padding:10px 16px;border:none;border-radius:6px;cursor:pointer;font-size:14px;box-shadow:0 2px 8px rgba(0,0,0,.2)}
.nav .prev{background:#fff;color:#333}
.nav .next{background:#4CAF50;color:#fff}
"""

js_part = """
let current=0;
const pages=document.querySelectorAll('.page-section');
function showPage(n){
    pages.forEach(function(p,i){p.style.display=i===n?'block':'none'});
    current=n;window.scrollTo(0,0);
}
function nextPage(){showPage(Math.min(current+1,pages.length-1))}
function prevPage(){showPage(Math.max(current-1,0))}
document.addEventListener('keydown',function(e){
    if(e.key==='ArrowDown'||e.key==='ArrowRight')nextPage();
    if(e.key==='ArrowUp'||e.key==='ArrowLeft')prevPage();
});
showPage(0);
"""

reduction_pct = (1 - new_total / old_total) * 100
gt_total_items = sum(p["summary"]["text_shapes"] for p in gt["pages"])

html = f'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<title>QOS1.0 修复后对比报告</title>
<style>
{css_part}
</style>
</head>
<body>
<h1>📊 QOS1.0 定稿 — 修复后对比报告</h1>

<div class="summary">
    <h2>总体改善</h2>
    <div class="compare">
        <div class="stat-card old"><h3>修复前 总文本块</h3><div class="num">{old_total}</div><p>平均 {old_total/131:.1f} 块/页</p></div>
        <div class="stat-card new"><h3>修复后 总文本块</h3><div class="num">{new_total}</div><p>平均 {new_total/131:.1f} 块/页</p></div>
        <div class="stat-card gt"><h3>PPTX原始文本项</h3><div class="num">{gt_total_items}</div><p>平均 {gt_total_items/131:.1f} 项/页</p></div>
    </div>
    <p style="text-align:center;font-size:24px;color:#4CAF50;font-weight:bold;">文本块减少 {reduction_pct:.1f}%，从 {old_total} 降至 {new_total}</p>
</div>

<h2>逐页对比</h2>
<p>绿色框=合并后的文本块位置 | 鼠标悬停查看文本内容</p>

{''.join(pages_html)}

<div class="nav">
    <button class="prev" onclick="prevPage()">⬆ 上一页</button>
    <button class="next" onclick="nextPage()">下一页 ⬇</button>
</div>

<script>
{js_part}
</script>
</body>
</html>'''

with open(REPORT_PATH, 'w', encoding='utf-8') as f:
    f.write(html)

print(f"报告已生成: {REPORT_PATH}")
print(f"大小: {os.path.getsize(REPORT_PATH)/1024/1024:.1f} MB")