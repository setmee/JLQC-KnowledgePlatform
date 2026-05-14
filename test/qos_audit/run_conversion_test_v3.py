"""使用修正后的impress_pdf_Export重新运行转换测试"""
import sys, io, os, json

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

# 添加backend路径
sys.path.insert(0, r'd:\DevelopmentRequirements\demo4\demo4\backend')

PPTX_PATH = r'd:\DevelopmentRequirements\demo4\QOS1.0-定稿-1(1).pptx'
OUTPUT_DIR = r'd:\DevelopmentRequirements\demo4\demo4\test\qos_audit\slides_output_v3'
RESULT_PATH = r'd:\DevelopmentRequirements\demo4\demo4\test\qos_audit\conversion_result_v3.json'

from app.services.slide_converter.pptx_to_pdf import pptx_to_pdf
from app.services.slide_converter.pdf_to_slides import pdf_to_slides

# Step 1: PPTX → PDF (使用修正后的impress_pdf_Export)
print("=" * 60)
print("  Step 1: PPTX → PDF (impress_pdf_Export)")
print("=" * 60)
pdf_path = pptx_to_pdf(PPTX_PATH, OUTPUT_DIR)
print(f"  PDF: {pdf_path}")

# Step 2: PDF → Slides (带文本块合并)
print(f"\n{'=' * 60}")
print("  Step 2: PDF → Slides (200 DPI, 文本合并)")
print("=" * 60)
result = pdf_to_slides(
    pdf_path=pdf_path,
    output_dir=OUTPUT_DIR,
    dpi=200,
    image_format="png",
    merge_blocks=True
)

# 保存结果
with open(RESULT_PATH, 'w', encoding='utf-8') as f:
    json.dump(result, f, ensure_ascii=False, indent=2)

total_texts = sum(len(p["texts"]) for p in result["pages"])
print(f"\n总页数: {len(result['pages'])}")
print(f"总文本块: {total_texts}")
print(f"平均每页: {total_texts/len(result['pages']):.1f}")

# 对比v2
v2_path = r'd:\DevelopmentRequirements\demo4\demo4\test\qos_audit\conversion_result_v2.json'
if os.path.exists(v2_path):
    v2 = json.load(open(v2_path, 'r', encoding='utf-8'))
    v2_total = sum(len(p["texts"]) for p in v2["pages"])
    print(f"\nV2总文本块: {v2_total}")
    print(f"V3总文本块: {total_texts}")
    print(f"变化: {total_texts - v2_total:+d} ({(total_texts/v2_total-1)*100:+.1f}%)")

print(f"\n结果已保存: {RESULT_PATH}")