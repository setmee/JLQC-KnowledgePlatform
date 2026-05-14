"""显示差异报告摘要"""
import json, sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

d = json.load(open(r'd:\DevelopmentRequirements\demo4\demo4\test\qos_audit\diff_report.json', 'r', encoding='utf-8'))
s = d['summary']

print("=== QOS1.0 测试摘要 ===")
print(f"总页数: {d['total_pages']}")
for k, v in s.items():
    print(f"  {k}: {v}")

# 问题类型分布
types = {}
fonts = set()
for p in d['pages']:
    for issue in p['issues']:
        t = issue['type']
        types[t] = types.get(t, 0) + 1
        if t == 'SPECIAL_FONTS':
            for f in issue.get('fonts', []):
                fonts.add(f)

print("\n问题类型分布:")
for t, c in sorted(types.items(), key=lambda x: -x[1]):
    print(f"  {t}: {c}次")

avg_diff = sum(p['stats'].get('pptx_text_items_recursive', 0) - p['stats'].get('conv_text_blocks', 0) for p in d['pages']) / len(d['pages'])
print(f"\n平均文本差异(PPTX-转换): {avg_diff:.1f} 块/页")
print(f"特殊字体: {sorted(fonts)}")

# 找出文本差异最大的页面
print("\n文本差异最大的10页:")
diffs = []
for p in d['pages']:
    diff = p['stats'].get('pptx_text_items_recursive', 0) - p['stats'].get('conv_text_blocks', 0)
    diffs.append((p['page_number'], diff, p['stats']))
diffs.sort(key=lambda x: abs(x[1]), reverse=True)
for pn, diff, stats in diffs[:10]:
    print(f"  第{pn}页: 差异={diff} (PPTX文本项={stats.get('pptx_text_items_recursive',0)}, 转换文本块={stats.get('conv_text_blocks',0)})")