import json
d = json.load(open(r'd:\DevelopmentRequirements\demo4\demo4\test\qos_audit\groundtruth.json', 'r', encoding='utf-8'))
p = d['pages'][0]
print("Keys:", list(p.keys()))
print("Has stats:", "stats" in p)
print("Text items:", len(p.get("text_items", [])))
print()
# Find the count key
for k, v in p.items():
    if isinstance(v, (int, float, str)):
        print(f"  {k}: {v}")
    elif isinstance(v, list):
        print(f"  {k}: list[{len(v)}]")
    elif isinstance(v, dict):
        print(f"  {k}: dict keys={list(v.keys())}")