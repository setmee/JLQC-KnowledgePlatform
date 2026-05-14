"""修复前后对比总结"""
import json, sys, io

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

gt = json.load(open(r'd:\DevelopmentRequirements\demo4\demo4\test\qos_audit\groundtruth.json', 'r', encoding='utf-8'))
old = json.load(open(r'd:\DevelopmentRequirements\demo4\demo4\test\qos_audit\conversion_result.json', 'r', encoding='utf-8'))
new = json.load(open(r'd:\DevelopmentRequirements\demo4\demo4\test\qos_audit\conversion_result_v2.json', 'r', encoding='utf-8'))

old_total = sum(len(p["texts"]) for p in old["pages"])
new_total = sum(len(p["texts"]) for p in new["pages"])
gt_total = sum(p["summary"]["text_shapes"] for p in gt["pages"])

print("=" * 60)
print("  QOS1.0 修复前后对比总结")
print("=" * 60)
print(f"\n  PPTX原始文本形状数:    {gt_total:>6}")
print(f"  修复前转换文本块数:     {old_total:>6}")
print(f"  修复后转换文本块数:     {new_total:>6}")
print(f"\n  📊 文本块减少:          {(1-new_total/old_total)*100:.1f}%")
print(f"  📊 修复前膨胀比:        {old_total/gt_total:.1f}x")
print(f"  📊 修复后膨胀比:        {new_total/gt_total:.1f}x")

# 逐页统计改善
improved = 0
same = 0
worse = 0
for i in range(min(len(gt["pages"]), len(new["pages"]), len(old["pages"]))):
    gt_c = gt["pages"][i]["summary"]["text_shapes"]
    old_c = len(old["pages"][i]["texts"])
    new_c = len(new["pages"][i]["texts"])
    if abs(new_c - gt_c) < abs(old_c - gt_c):
        improved += 1
    elif abs(new_c - gt_c) == abs(old_c - gt_c):
        same += 1
    else:
        worse += 1

print(f"\n  逐页改善情况 (131页):")
print(f"    改善: {improved}页")
print(f"    持平: {same}页")
print(f"    变差: {worse}页")

# 文本块分布
old_counts = [len(p["texts"]) for p in old["pages"]]
new_counts = [len(p["texts"]) for p in new["pages"]]
print(f"\n  文本块分布:")
print(f"    修复前: 最少={min(old_counts)}, 最多={max(old_counts)}, 平均={sum(old_counts)/len(old_counts):.1f}")
print(f"    修复后: 最少={min(new_counts)}, 最多={max(new_counts)}, 平均={sum(new_counts)/len(new_counts):.1f}")

# 最多改善的页面
top_improvements = []
for i in range(min(len(old["pages"]), len(new["pages"]))):
    diff = len(old["pages"][i]["texts"]) - len(new["pages"][i]["texts"])
    if diff > 0:
        top_improvements.append((i+1, diff, len(old["pages"][i]["texts"]), len(new["pages"][i]["texts"])))

top_improvements.sort(key=lambda x: -x[1])
print(f"\n  改善最大的Top 10页:")
print(f"    {'页码':>4}  {'减少':>4}  {'修复前':>6}  {'修复后':>6}")
for pg, diff, oc, nc in top_improvements[:10]:
    print(f"    {pg:>4}  {diff:>4}  {oc:>6}  {nc:>6}")

print(f"\n{'=' * 60}")