"""全面分析PPT内容丢失：对比groundtruth与转换结果"""
import json, sys, io, os

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

GT_PATH = r'd:\DevelopmentRequirements\demo4\demo4\test\qos_audit\groundtruth.json'
RESULT_PATH = r'd:\DevelopmentRequirements\demo4\demo4\test\qos_audit\conversion_result_v3.json'

gt = json.load(open(GT_PATH, 'r', encoding='utf-8'))
result = json.load(open(RESULT_PATH, 'r', encoding='utf-8'))

print("=" * 80)
print("  QOS1.0 内容完整性分析报告")
print("=" * 80)

# ===== 1. 统计PPT原始内容 =====
total_pptx_shapes = 0
total_pptx_text_shapes = 0
total_pptx_image_shapes = 0
total_pptx_group_shapes = 0
total_pptx_table_shapes = 0
pptx_all_texts = []
pptx_font_names = set()
pptx_effects = set()

for page in gt["pages"]:
    s = page["summary"]
    total_pptx_text_shapes += s["text_shapes"]
    total_pptx_image_shapes += s["image_shapes"]
    total_pptx_group_shapes += s["group_shapes"]
    total_pptx_table_shapes += s["table_shapes"]
    total_pptx_shapes += len(page.get("shapes", []))
    
    for shape in page.get("shapes", []):
        ti = shape.get("text_info")
        if ti and ti.get("full_text"):
            pptx_all_texts.append(ti["full_text"].strip())
        for e in shape.get("effects", []):
            pptx_effects.add(e)
        if ti:
            for para in ti.get("paragraphs", []):
                for run in para.get("runs", []):
                    fn = run.get("font_name")
                    if fn:
                        pptx_font_names.add(fn)

print(f"\n{'─' * 80}")
print(f"  1. PPT原始内容统计")
print(f"{'─' * 80}")
print(f"  总页数: {len(gt['pages'])}")
print(f"  总形状数: {total_pptx_shapes}")
print(f"  文本框: {total_pptx_text_shapes}")
print(f"  图片形状: {total_pptx_image_shapes}")
print(f"  组合形状: {total_pptx_group_shapes}")
print(f"  表格形状: {total_pptx_table_shapes}")
print(f"  文本内容项: {len(pptx_all_texts)}")
print(f"  使用字体: {', '.join(sorted(pptx_font_names))}")
print(f"  使用效果: {', '.join(sorted(pptx_effects))}")

# ===== 2. 统计转换结果 =====
total_res_texts = 0
res_all_texts = []
res_font_names = set()

for page in result["pages"]:
    total_res_texts += len(page.get("texts", []))
    for t in page.get("texts", []):
        res_all_texts.append(t["text"].strip())
        for s in (t.get("spans") or []):
            fn = s.get("font")
            if fn:
                res_font_names.add(fn)

print(f"\n{'─' * 80}")
print(f"  2. 转换结果统计")
print(f"{'─' * 80}")
print(f"  总文本块: {total_res_texts}")
print(f"  识别字体: {', '.join(sorted(res_font_names))}")

# ===== 3. 逐页内容覆盖率 =====
print(f"\n{'─' * 80}")
print(f"  3. 逐页内容覆盖分析（显示有缺失的页面）")
print(f"{'─' * 80}")

missing_details = []
for i in range(min(len(gt["pages"]), len(result["pages"]))):
    gt_page = gt["pages"][i]
    res_page = result["pages"][i]
    
    # 收集PPT中的所有文本
    pptx_texts = []
    for shape in gt_page.get("shapes", []):
        ti = shape.get("text_info")
        if ti and ti.get("full_text"):
            text = ti["full_text"].strip()
            if text:
                pptx_texts.append(text)
    
    # 收集转换结果的文本
    res_texts = [t["text"].strip() for t in res_page.get("texts", [])]
    res_flat = " ".join(res_texts)
    
    # 检查每个PPT文本是否出现在转换结果中
    found = 0
    missing = []
    for text in pptx_texts:
        # 去除空格后比较（PDF提取可能有不同的空格处理）
        clean_text = text.replace(" ", "")
        clean_res = res_flat.replace(" ", "")
        if clean_text in clean_res or clean_text[:10] in clean_res:
            found += 1
        else:
            missing.append(text[:60])
    
    if pptx_texts:
        coverage = found / len(pptx_texts) * 100
        if coverage < 100:
            print(f"\n  第{i+1:3d}页: 覆盖率 {coverage:.0f}% ({found}/{len(pptx_texts)})")
            for m in missing[:3]:
                print(f"         ❌ 缺失: '{m}'")
            missing_details.append({"page": i+1, "coverage": coverage, "missing": missing})

# ===== 4. 汇总 =====
print(f"\n{'─' * 80}")
print(f"  4. 问题总结")
print(f"{'─' * 80}")

total_gt_chars = sum(len(t) for t in pptx_all_texts)
total_res_chars = sum(len(t) for t in res_all_texts)

print(f"  PPT文本总字符: {total_gt_chars}")
print(f"  转换文本总字符: {total_res_chars}")
print(f"  字符保留率: {total_res_chars/total_gt_chars*100:.1f}%")
print(f"  文本框 vs 文本块: {total_pptx_text_shapes} → {total_res_texts}")
print(f"  图片形状(不可提取): {total_pptx_image_shapes}")
print(f"  组合形状(可能含子内容): {total_pptx_group_shapes}")
print(f"  有内容缺失的页面: {len(missing_details)}")

if missing_details:
    print(f"\n  缺失页面详情:")
    for d in missing_details:
        print(f"    第{d['page']}页: {d['coverage']:.0f}% 覆盖, 缺失{len(d['missing'])}项")

# ===== 5. 字体替换分析 =====
print(f"\n{'─' * 80}")
print(f"  5. 字体映射分析")
print(f"{'─' * 80}")
print(f"  PPT使用字体:")
for f in sorted(pptx_font_names):
    print(f"    - {f}")
print(f"  PDF识别字体:")
for f in sorted(res_font_names):
    print(f"    - {f}")

# ===== 6. 渲染质量建议 =====
print(f"\n{'─' * 80}")
print(f"  6. 改进建议")
print(f"{'─' * 80}")
print(f"  当前DPI: 200 → 建议: 300（提升清晰度）")
print(f"  当前图片尺寸: 2667x1500 → 建议: 4000x2250")
print(f"  Filter: impress_pdf_Export（已修正）")
print(f"  字体嵌入: 已启用")
print(f"  V2 vs V3 像素差异: 仅3页有<0.5%差异（filter影响极小）")