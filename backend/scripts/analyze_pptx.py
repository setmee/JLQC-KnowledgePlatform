"""精简诊断：统计形状类型 + 分析GROUP内部结构"""
import sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE
from lxml import etree
from collections import Counter

pptx_path = r'd:\project\demo4\test\测试上传.pptx'
prs = Presentation(pptx_path)

type_counter = Counter()
group_details = []

def analyze_shape(shape, depth=0):
    st = shape.shape_type
    name = getattr(shape, 'name', '?')
    type_counter[f"type={st}"] += 1
    
    indent = "  " * depth
    
    # GROUP: recurse into children
    if st == 6:  # GROUP
        group_shapes = shape.shapes
        group_details.append(f"{indent}GROUP '{name}' has {len(group_shapes)} children:")
        for child in group_shapes:
            analyze_shape(child, depth+1)
        return
    
    # AutoShape
    if st == 1:
        try:
            ast = shape.auto_shape_type
            type_counter[f"  auto_shape={ast}"] += 1
        except:
            pass
    
    # Text
    if hasattr(shape, 'has_text_frame') and shape.has_text_frame:
        txt = shape.text_frame.text[:50]
        if txt.strip():
            type_counter[f"  has_text"] += 1

print(f"幻灯片数量: {len(prs.slides)}")
print()

# 只分析前5页的GROUP结构，足够定位问题
count = 0
for si, slide in enumerate(prs.slides):
    if count >= 5:
        break
    count += 1
    print(f"\n=== 第 {si+1} 页 ===")
    for shape in slide.shapes:
        analyze_shape(shape)

print("\n\n=== 形状类型统计 ===")
for k, v in sorted(type_counter.items(), key=lambda x: -x[1]):
    print(f"  {k}: {v}")

print("\n\n=== GROUP 内部结构 ===")
for line in group_details[:50]:
    print(line)