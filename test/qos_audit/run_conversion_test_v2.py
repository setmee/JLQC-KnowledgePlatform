"""
阶段2-v2: 使用修复后的转换管线重新转换QOS1.0 PPTX
输出: conversion_result_v2.json - 含合并后的文本块
"""
import sys
import io
import json
import os

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
sys.path.insert(0, r'd:\DevelopmentRequirements\demo4\demo4\backend')

from app.services.slide_converter.pptx_to_pdf import pptx_to_pdf
from app.services.slide_converter.pdf_to_slides import pdf_to_slides

PPTX_PATH = r'd:\DevelopmentRequirements\demo4\QOS1.0-定稿-1(1).pptx'
OUTPUT_DIR = r'd:\DevelopmentRequirements\demo4\demo4\test\qos_audit\slides_output_v2'
RESULT_PATH = r'd:\DevelopmentRequirements\demo4\demo4\test\qos_audit\conversion_result_v2.json'


def main():
    print(f"=== QOS1.0 修复后管线测试 ===\n")
    
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    
    # Step 1: PPTX → PDF (使用优化参数)
    print(f"[Step 1] PPTX → PDF (含字体嵌入+质量优化)")
    pdf_path = pptx_to_pdf(PPTX_PATH, OUTPUT_DIR)
    
    # Step 2: PDF → Slides (启用文本块合并)
    print(f"\n[Step 2] PDF → Slides (启用智能文本块合并)")
    slides_result = pdf_to_slides(
        pdf_path=pdf_path,
        output_dir=OUTPUT_DIR,
        dpi=200,
        merge_blocks=True  # 启用合并
    )
    
    # 修改image路径为本地文件名（用于测试报告）
    for page in slides_result["pages"]:
        page["image"] = page["image"].split("/")[-1]
    
    # 保存结果
    print(f"\n[Step 3] 保存结果到: {RESULT_PATH}")
    with open(RESULT_PATH, 'w', encoding='utf-8') as f:
        json.dump(slides_result, f, ensure_ascii=False, indent=1)
    
    # 统计
    total_text_blocks = sum(len(p["texts"]) for p in slides_result["pages"])
    
    print(f"\n=== 转换完成 ===")
    print(f"  总页数: {slides_result['total_pages']}")
    print(f"  总文本块: {total_text_blocks}")
    
    text_counts = [len(p["texts"]) for p in slides_result["pages"]]
    print(f"  文本块分布: 最少={min(text_counts)}, 最多={max(text_counts)}, 平均={sum(text_counts)/len(text_counts):.1f}")
    
    # 与旧结果对比
    old_result_path = r'd:\DevelopmentRequirements\demo4\demo4\test\qos_audit\conversion_result.json'
    if os.path.exists(old_result_path):
        with open(old_result_path, 'r', encoding='utf-8') as f:
            old_data = json.load(f)
        old_total = sum(len(p["texts"]) for p in old_data["pages"])
        reduction = (1 - total_text_blocks / old_total) * 100 if old_total else 0
        print(f"\n  📊 与修复前对比:")
        print(f"    修复前: {old_total} 文本块")
        print(f"    修复后: {total_text_blocks} 文本块")
        print(f"    减少: {reduction:.1f}%")


if __name__ == '__main__':
    main()