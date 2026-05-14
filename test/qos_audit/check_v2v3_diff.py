"""检查V2 vs V3图片差异 - 逐像素对比"""
import sys, io, os
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
from PIL import Image
import numpy as np

V2_DIR = r'd:\DevelopmentRequirements\demo4\demo4\test\qos_audit\slides_output_v2'
V3_DIR = r'd:\DevelopmentRequirements\demo4\demo4\test\qos_audit\slides_output_v3'

print("=" * 70)
print("  V2 (writer_pdf_Export) vs V3 (impress_pdf_Export) 像素差异分析")
print("=" * 70)

total_pages = 131
diff_pages = 0
same_pages = 0

for i in range(total_pages):
    v2_path = os.path.join(V2_DIR, f"page_{i}.png")
    v3_path = os.path.join(V3_DIR, f"page_{i}.png")
    
    if not os.path.exists(v2_path) or not os.path.exists(v3_path):
        continue
    
    v2 = np.array(Image.open(v2_path))
    v3 = np.array(Image.open(v3_path))
    
    if v2.shape != v3.shape:
        print(f"  第{i+1}页: 尺寸不同 V2={v2.shape} V3={v3.shape}")
        diff_pages += 1
        continue
    
    # 计算像素差异
    diff = np.abs(v2.astype(int) - v3.astype(int))
    total_pixels = v2.shape[0] * v2.shape[1]
    changed_pixels = np.sum(np.any(diff > 0, axis=2))
    diff_pct = changed_pixels / total_pixels * 100
    
    # 平均差异
    avg_diff = np.mean(diff)
    max_diff = np.max(diff)
    
    status = ""
    if diff_pct < 0.01:
        status = "✅ 完全相同"
        same_pages += 1
    elif diff_pct < 1:
        status = "⚠️ 轻微差异"
        diff_pages += 1
    elif diff_pct < 10:
        status = "🔶 中等差异"
        diff_pages += 1
    else:
        status = "🔴 重大差异"
        diff_pages += 1
    
    if diff_pct >= 0.01:  # 只显示有差异的页面
        print(f"  第{i+1:3d}页: {status} 差异像素={diff_pct:.2f}% 平均偏差={avg_diff:.1f} 最大偏差={max_diff}")

print(f"\n{'=' * 70}")
print(f"  统计: {same_pages}页完全相同, {diff_pages}页有差异")
print(f"  结论: {'V2和V3效果完全相同，filter更改未产生影响' if same_pages == total_pages else 'V2和V3存在差异，需要进一步分析'}")
print(f"{'=' * 70}")