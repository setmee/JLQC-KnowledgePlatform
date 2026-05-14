import json, sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

d = json.load(open(r'd:\DevelopmentRequirements\demo4\uploads\SCdata\docs\2.json', 'r', encoding='utf-8'))
# Print top-level keys
print("Top-level keys:", list(d.keys()))
print("Pages count:", len(d.get('pages', [])))
print()
# Print first page structure
p0 = d['pages'][0]
print("Page[0] keys:", list(p0.keys()))
print("Page[0] content (first 3000 chars):")
print(json.dumps(p0, ensure_ascii=False, indent=2)[:3000])
print()
# Check if there are slides with images
for i in [0, 1, 10, 50]:
    if i < len(d['pages']):
        p = d['pages'][i]
        print(f"Page[{i}] keys: {list(p.keys())}")