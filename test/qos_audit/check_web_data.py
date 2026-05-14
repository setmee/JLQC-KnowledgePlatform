"""检查网页实际使用的数据"""
import json, sys, io, os
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

WEB_JSON = r'd:\DevelopmentRequirements\demo4\uploads\SCdata\docs\2.json'
V3_RESULT = r'd:\DevelopmentRequirements\demo4\demo4\test\qos_audit\conversion_result_v3.json'

web = json.load(open(WEB_JSON, 'r', encoding='utf-8'))
v3 = json.load(open(V3_RESULT, 'r', encoding='utf-8'))

print("=" * 60)
print("  网页实际数据 (uploads/SCdata/docs/2.json)")
print("=" * 60)
print(f"  format_version: {web.get('format_version')}")
print(f"  total_pages: {web.get('total_pages')}")
print(f"  实际pages数组长度: {len(web.get('pages', []))}")

p0 = web['pages'][0]
print(f"\n  第1页数据:")
print(f"    image: {p0.get('image')}")
print(f"    width: {p0.get('width')}, height: {p0.get('height')}")
print(f"    texts count: {len(p0.get('texts', []))}")
if p0.get('texts'):
    t0 = p0['texts'][0]
    print(f"    text[0]: {json.dumps(t0, ensure_ascii=False)[:200]}")

print(f"\n{'=' * 60}")
print(f"  V3测试数据 (conversion_result_v3.json)")
print(f"{'=' * 60}")
print(f"  format_version: {v3.get('format_version')}")
print(f"  total_pages: {v3.get('total_pages')}")
v3p0 = v3['pages'][0]
print(f"  第1页: width={v3p0.get('width')}, height={v3p0.get('height')}")
print(f"  texts count: {len(v3p0.get('texts', []))}")

# 对比
print(f"\n{'=' * 60}")
print(f"  对比")
print(f"{'=' * 60}")
print(f"  网页页数: {len(web['pages'])}")
print(f"  V3页数: {len(v3['pages'])}")
print(f"  网页图片尺寸: {p0['width']}x{p0['height']}")
print(f"  V3图片尺寸: {v3p0['width']}x{v3p0['height']}")

# 逐页对比文本块数量
print(f"\n  逐页文本块数量对比 (网页 vs V3):")
diff_count = 0
for i in range(min(len(web['pages']), len(v3['pages']))):
    wt = len(web['pages'][i].get('texts', []))
    vt = len(v3['pages'][i].get('texts', []))
    if wt != vt:
        diff_count += 1
        print(f"    第{i+1:3d}页: 网页={wt} V3={vt} 差={wt-vt:+d}")

print(f"\n  有差异的页面: {diff_count}/{min(len(web['pages']), len(v3['pages']))}")

# 检查图片路径格式
print(f"\n  网页图片路径前3个:")
for i in range(3):
    print(f"    {web['pages'][i].get('image')}")