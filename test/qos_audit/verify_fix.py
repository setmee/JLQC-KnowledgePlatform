"""验证 ppt_importer 修复效果 - 直接调用 pptx_to_fabric 对比 groundtruth"""
import sys, io, json, os
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
sys.path.insert(0, r'd:\DevelopmentRequirements\demo4\demo4\backend')

os.environ.setdefault('UPLOAD_DIR', r'd:\DevelopmentRequirements\demo4\uploads')

PPTX_PATH = r'd:\DevelopmentRequirements\demo4\QOS1.0-定稿-1(1).pptx'
GT_PATH = r'd:\DevelopmentRequirements\demo4\demo4\test\qos_audit\groundtruth.json'

from pptx import Presentation

# 加载groundtruth
gt = json.load(open(GT_PATH, 'r', encoding='utf-8'))

# 直接用 python-pptx 收集所有PPT文本作为基准
prs = Presentation(PPTX_PATH)
slide_w = prs.slide_width / 914400.0
slide_h = prs.slide_height / 914400.0

# 收集PPT中所有文本（包括group内部）
all_pptx_texts = []
for slide_idx, slide in enumerate(prs.slides):
    for shape in slide.shapes:
        def collect_texts(sh, depth=0):
            has_tf = hasattr(sh, 'has_text_frame') and sh.has_text_frame
            if has_tf:
                text = sh.text_frame.text.strip() if sh.text_frame.text else ''
                if text:
                    all_pptx_texts.append({
                        'page': slide_idx + 1,
                        'name': sh.name,
                        'text': text,
                        'depth': depth
                    })
            if sh.shape_type == 6:
                try:
                    for child in sh.shapes:
                        collect_texts(child, depth + 1)
                except:
                    pass
        collect_texts(shape)

print(f"PPT总文本数（含group内部）: {len(all_pptx_texts)}")

# 现在调用 ppt_importer
from app.services.ppt_importer._main import pptx_to_fabric

# 创建临时目录
import tempfile
tmp_dir = tempfile.mkdtemp()

result = pptx_to_fabric(PPTX_PATH, 'SC')

# 收集转换结果中的所有文本
converted_texts = []
for page_idx, page in enumerate(result['pages']):
    for obj in page.get('objects', []):
        if obj.get('type') == 'textbox' and obj.get('text', '').strip():
            converted_texts.append({
                'page': page_idx + 1,
                'text': obj['text'].strip()
            })

print(f"转换结果文本数: {len(converted_texts)}")

# 对比
pptx_flat = " ".join(t['text'].replace(" ", "") for t in all_pptx_texts)
converted_flat = " ".join(t['text'].replace(" ", "") for t in converted_texts)

found = 0
missing = []
for t in all_pptx_texts:
    clean = t['text'].replace(" ", "")
    if clean[:10] in converted_flat:
        found += 1
    else:
        missing.append(t)

match_rate = found / len(all_pptx_texts) * 100 if all_pptx_texts else 0

print(f"\n{'='*60}")
print(f"  修复验证结果")
print(f"{'='*60}")
print(f"  PPT文本总数: {len(all_pptx_texts)}")
print(f"  转换后文本数: {len(converted_texts)}")
print(f"  匹配率: {match_rate:.1f}% ({found}/{len(all_pptx_texts)})")
print(f"  缺失文本数: {len(missing)}")

if missing:
    print(f"\n  缺失文本（前20条）:")
    for m in missing[:20]:
        print(f"    第{m['page']}页 '{m['name']}' depth={m['depth']}: '{m['text'][:60]}'")

# 保存转换结果
output_path = r'd:\DevelopmentRequirements\demo4\demo4\test\qos_audit\fixed_conversion_result.json'
with open(output_path, 'w', encoding='utf-8') as f:
    json.dump(result, f, ensure_ascii=False, indent=1)
print(f"\n转换结果已保存: {output_path}")

# 统计每页对象数
print(f"\n  每页对象统计:")
total_objects = 0
for page_idx, page in enumerate(result['pages']):
    objs = page.get('objects', [])
    obj_types = {}
    for o in objs:
        t = o.get('type', '?')
        obj_types[t] = obj_types.get(t, 0) + 1
    total_objects += len(objs)
    if page_idx < 10 or len(objs) < 3:
        type_str = ', '.join(f"{k}:{v}" for k, v in sorted(obj_types.items()))
        print(f"    第{page_idx+1:>3}页: {len(objs):>3}个对象 ({type_str})")

print(f"\n  总对象数: {total_objects}")
