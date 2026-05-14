"""分析转换质量：字体缺失、样式问题等"""
import sys, io, json, os

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

# 1. 检查groundtruth中的字体信息
gt_path = r'd:\DevelopmentRequirements\demo4\demo4\test\qos_audit\groundtruth.json'
with open(gt_path, 'r', encoding='utf-8') as f:
    gt = json.load(f)

# 收集PPT中使用的所有字体
pptx_fonts = set()
for page in gt["pages"]:
    for shape in page.get("shapes", []):
        for para in shape.get("paragraphs", []):
            for run in para.get("runs", []):
                font = run.get("font_name", "")
                if font:
                    pptx_fonts.add(font)

print("=" * 60)
print("  PPTX中使用的字体:")
print("=" * 60)
for f in sorted(pptx_fonts):
    print(f"  - {f}")

# 2. 检查转换结果中的字体信息
result_path = r'd:\DevelopmentRequirements\demo4\demo4\test\qos_audit\conversion_result_v2.json'
with open(result_path, 'r', encoding='utf-8') as f:
    result = json.load(f)

pdf_fonts = set()
for page in result["pages"]:
    for text in page.get("texts", []):
        for span in text.get("spans", []):
            font = span.get("font", "")
            if font:
                pdf_fonts.add(font)

print(f"\n{'=' * 60}")
print("  PDF/转换后识别的字体:")
print("=" * 60)
for f in sorted(pdf_fonts):
    print(f"  - {f}")

# 3. 对比差异
missing_fonts = pptx_fonts - pdf_fonts
replaced_fonts = pdf_fonts - pptx_fonts
print(f"\n{'=' * 60}")
print(f"  可能缺失/替换的字体 ({len(missing_fonts)}):")
print("=" * 60)
for f in sorted(missing_fonts):
    print(f"  ❌ {f}")

print(f"\n  新出现的替代字体 ({len(replaced_fonts)}):")
for f in sorted(replaced_fonts):
    print(f"  ➡️ {f}")

# 4. 检查图片尺寸
print(f"\n{'=' * 60}")
print("  图片尺寸信息:")
print("=" * 60)
img_dir = r'd:\DevelopmentRequirements\demo4\demo4\test\qos_audit\slides_output_v2'
if os.path.exists(img_dir):
    from PIL import Image
    img = Image.open(os.path.join(img_dir, "page_0.png"))
    print(f"  page_0.png: {img.size[0]}x{img.size[1]} pixels")
    img.close()
    
    # 检查几个代表性页面
    for pg in [5, 10, 20, 50]:
        path = os.path.join(img_dir, f"page_{pg}.png")
        if os.path.exists(path):
            img = Image.open(path)
            print(f"  page_{pg}.png: {img.size[0]}x{img.size[1]} pixels")
            img.close()

# 5. 分析几个具体页面的内容对比
print(f"\n{'=' * 60}")
print("  逐页内容对比（前10页详情）:")
print("=" * 60)
for i in range(min(10, len(gt["pages"]), len(result["pages"]))):
    gt_page = gt["pages"][i]
    res_page = result["pages"][i]
    
    gt_texts = []
    for shape in gt_page.get("shapes", []):
        for para in shape.get("paragraphs", []):
            text = para.get("text", "").strip()
            if text:
                gt_texts.append(text)
    
    res_texts = [t["text"].strip() for t in res_page.get("texts", [])]
    
    # 检查内容是否匹配
    gt_flat = " ".join(gt_texts)
    res_flat = " ".join(res_texts)
    
    # 简单比较字符数
    print(f"\n  第{i+1}页:")
    print(f"    PPTX文本项: {len(gt_texts)}, 总字符: {len(gt_flat)}")
    print(f"    转换文本块: {len(res_texts)}, 总字符: {len(res_flat)}")
    
    # 检查是否有文本丢失
    if len(gt_flat) > 0:
        coverage = 0
        for t in gt_texts:
            if t in res_flat or t.replace(" ", "") in res_flat.replace(" ", ""):
                coverage += 1
        pct = coverage / len(gt_texts) * 100 if gt_texts else 0
        print(f"    文本覆盖率: {pct:.0f}% ({coverage}/{len(gt_texts)}项)")

# 6. 检查系统已安装字体
print(f"\n{'=' * 60}")
print("  系统字体检查:")
print("=" * 60)
import glob
sys_fonts = set()
for f in glob.glob(r"C:\Windows\Fonts\*"):
    fname = os.path.splitext(os.path.basename(f))[0]
    sys_fonts.add(fname.lower())

for font in sorted(pptx_fonts):
    fname = font.lower().replace(" ", "")
    found = any(fname in sf for sf in sys_fonts)
    status = "✅ 已安装" if found else "❌ 未安装"
    print(f"  {status}: {font}")

print(f"\n  系统字体总数: {len(sys_fonts)}")