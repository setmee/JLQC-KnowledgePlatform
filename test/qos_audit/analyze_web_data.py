"""分析网页Fabric.js数据 vs PPT原始内容的差异"""
import json, sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

GT_PATH = r'd:\DevelopmentRequirements\demo4\demo4\test\qos_audit\groundtruth.json'
WEB_PATH = r'd:\DevelopmentRequirements\demo4\uploads\SCdata\docs\2.json'

gt = json.load(open(GT_PATH, 'r', encoding='utf-8'))
web = json.load(open(WEB_PATH, 'r', encoding='utf-8'))

print("=" * 70)
print("  QOS1.0 网页Fabric.js数据 vs PPT原始内容 差异分析")
print("=" * 70)

# 全局统计
total_pptx_texts = 0
total_web_texts = 0
total_web_rects = 0
total_web_lines = 0
total_web_images = 0
total_web_groups = 0
total_web_other = 0
pages_with_missing = 0

print(f"\n  {'页码':>6} {'PPTX文本':>8} {'Web文本':>8} {'rect':>5} {'line':>5} {'image':>5} {'group':>5} {'other':>5} {'匹配率':>6}")
print(f"  {'─'*70}")

for i in range(min(len(gt["pages"]), len(web["pages"]))):
    gt_page = gt["pages"][i]
    web_page = web["pages"][i]
    
    # PPT文本
    pptx_texts = []
    for shape in gt_page.get("shapes", []):
        ti = shape.get("text_info")
        if ti and ti.get("full_text"):
            t = ti["full_text"].strip()
            if t:
                pptx_texts.append(t)
    
    # Web Fabric.js统计
    obj_types = {}
    web_texts_list = []
    for obj in web_page.get("objects", []):
        t = obj.get("type", "?")
        obj_types[t] = obj_types.get(t, 0) + 1
        if t in ["textbox", "i-text"] and obj.get("text", "").strip():
            web_texts_list.append(obj["text"].strip())
    
    wt = obj_types.get("textbox", 0) + obj_types.get("i-text", 0)
    wr = obj_types.get("rect", 0)
    wl = obj_types.get("line", 0)
    wi = obj_types.get("image", 0)
    wg = obj_types.get("group", 0)
    wo = sum(v for k, v in obj_types.items() if k not in ["textbox", "i-text", "rect", "line", "image", "group"])
    
    total_pptx_texts += len(pptx_texts)
    total_web_texts += wt
    total_web_rects += wr
    total_web_lines += wl
    total_web_images += wi
    total_web_groups += wg
    total_web_other += wo
    
    # 匹配率
    if pptx_texts:
        found = 0
        web_flat = " ".join(web_texts_list).replace(" ", "")
        for t in pptx_texts:
            if t.replace(" ", "")[:10] in web_flat:
                found += 1
        match_rate = found / len(pptx_texts) * 100
    else:
        match_rate = 100
    
    flag = "⚠️" if match_rate < 80 else ("🔶" if match_rate < 100 else "✅")
    if match_rate < 100:
        pages_with_missing += 1
    
    if i < 30 or match_rate < 80:  # 只打印前30页和有问题的页
        print(f"  {flag} {i+1:3d}  {len(pptx_texts):>8} {wt:>8} {wr:>5} {wl:>5} {wi:>5} {wg:>5} {wo:>5} {match_rate:>5.0f}%")

print(f"\n  {'─'*70}")
print(f"  总计:")
print(f"    PPT文本框总数: {total_pptx_texts}")
print(f"    Web textbox: {total_web_texts}")
print(f"    Web rect: {total_web_rects}")
print(f"    Web line: {total_web_lines}")
print(f"    Web image: {total_web_images}")
print(f"    Web group: {total_web_groups}")
print(f"    Web other: {total_web_other}")
print(f"    有内容缺失的页面: {pages_with_missing}/131")
print(f"\n  关键发现:")
print(f"    网页使用旧版 ppt_importer (Fabric.js模式) 导入")
print(f"    流程图错位问题来自 ppt_importer 转换器，而非 slide_converter")
print(f"    ppt_importer代码位置: demo4/backend/app/services/ppt_importer/")
print(f"    模块包括: shape_parser, text_parser, group_parser, image_parser 等")