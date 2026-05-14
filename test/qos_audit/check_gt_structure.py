"""检查groundtruth数据结构"""
import json, sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

gt = json.load(open(r'd:\DevelopmentRequirements\demo4\demo4\test\qos_audit\groundtruth.json', 'r', encoding='utf-8'))

# 顶层keys
print("顶层keys:", list(gt.keys()))
print("总页数:", len(gt.get("pages", [])))

# 第1页结构
p = gt["pages"][0]
print("\n第1页 keys:", list(p.keys()))
print("第1页 summary:", json.dumps(p.get("summary"), ensure_ascii=False))

# shapes结构
shapes = p.get("shapes", [])
print(f"\n第1页 shapes数量: {len(shapes)}")
if shapes:
    s = shapes[0]
    print("第1个shape keys:", list(s.keys()))
    print("第1个shape:", json.dumps(s, ensure_ascii=False)[:800])

# 第2页（可能更有内容）
if len(gt["pages"]) > 1:
    p2 = gt["pages"][1]
    shapes2 = p2.get("shapes", [])
    print(f"\n第2页 shapes数量: {len(shapes2)}")
    if shapes2:
        s2 = shapes2[0]
        print("第2页第1个shape:", json.dumps(s2, ensure_ascii=False)[:800])
    # 看看paragraphs有没有
    for si, sh in enumerate(shapes2[:3]):
        paras = sh.get("paragraphs", [])
        print(f"  shape[{si}] paragraphs: {len(paras)}")
        for pi, pa in enumerate(paras[:2]):
            print(f"    para[{pi}]: {json.dumps(pa, ensure_ascii=False)[:300]}")

# 转换结果对比
result = json.load(open(r'd:\DevelopmentRequirements\demo4\demo4\test\qos_audit\conversion_result_v2.json', 'r', encoding='utf-8'))
print(f"\n转换结果第1页:")
r0 = result["pages"][0]
print(f"  width={r0['width']}, height={r0['height']}, texts={len(r0['texts'])}")
for t in r0["texts"][:5]:
    print(f"  text: x={t['x']}, y={t['y']}, w={t['w']}, h={t['h']}, text='{t['text'][:50]}'")