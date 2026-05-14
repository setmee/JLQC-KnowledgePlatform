"""
诊断 ppt_importer 转换问题：
1. 运行 pptx_to_fabric() 获取转换结果
2. 对比 groundtruth.json 定位丢失的文本
3. 分析 group 内文字丢失
4. 检查坐标错位
"""
import sys, io, json, os, traceback
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
sys.path.insert(0, r'd:\DevelopmentRequirements\demo4\demo4\backend')

# 设置Django/FastAPI环境变量（避免导入报错）
os.environ.setdefault('UPLOAD_DIR', r'd:\DevelopmentRequirements\demo4\uploads')

from pptx import Presentation
from pptx.util import Emu

PPTX_PATH = r'd:\DevelopmentRequirements\demo4\QOS1.0-定稿-1(1).pptx'
GT_PATH = r'd:\DevelopmentRequirements\demo4\demo4\test\qos_audit\groundtruth.json'

# 加载groundtruth
gt = json.load(open(GT_PATH, 'r', encoding='utf-8'))

# 直接用 python-pptx 分析PPT内容，同时调用 ppt_importer 的关键函数
prs = Presentation(PPTX_PATH)
slide_w = prs.slide_width / 914400.0
slide_h = prs.slide_height / 914400.0
print(f"幻灯片尺寸: {slide_w:.3f}\" x {slide_h:.3f}\"")
print(f"总页数: {len(prs.slides)}")

# ========================================================
# 分析1: 逐页统计所有形状类型和文本内容
# ========================================================
print("\n" + "=" * 80)
print("  分析1: 逐形状统计 - 找出丢失的文本")
print("=" * 80)

total_shapes = 0
total_with_text = 0
total_with_textframe = 0
total_empty_text = 0
total_groups = 0
total_group_children = 0
total_group_text_missing = 0

# 各shape_type统计
type_counter = {}
# 丢失文本的详细
missing_texts = []

for slide_idx, slide in enumerate(prs.slides):
    for shape in slide.shapes:
        total_shapes += 1
        st = shape.shape_type
        type_counter[st] = type_counter.get(st, 0) + 1
        
        has_tf = hasattr(shape, 'has_text_frame') and shape.has_text_frame
        if has_tf:
            total_with_textframe += 1
            text = shape.text_frame.text.strip() if shape.text_frame.text else ''
            if text:
                total_with_text += 1
            else:
                total_empty_text += 1
        
        # GROUP分析
        if st == 6:  # GROUP
            total_groups += 1
            try:
                children = shape.shapes
                group_text_count = 0
                group_child_count = 0
                group_texts = []
                
                for child in children:
                    group_child_count += 1
                    total_group_children += 1
                    child_has_tf = hasattr(child, 'has_text_frame') and child.has_text_frame
                    if child_has_tf:
                        child_text = child.text_frame.text.strip() if child.text_frame.text else ''
                        if child_text:
                            group_text_count += 1
                            group_texts.append(child_text[:50])
                    
                    # 嵌套GROUP
                    if child.shape_type == 6:
                        try:
                            for nested in child.shapes:
                                group_child_count += 1
                                total_group_children += 1
                                n_has_tf = hasattr(nested, 'has_text_frame') and nested.has_text_frame
                                if n_has_tf:
                                    n_text = nested.text_frame.text.strip() if nested.text_frame.text else ''
                                    if n_text:
                                        group_text_count += 1
                                        group_texts.append(n_text[:50])
                        except:
                            pass
                
                if group_text_count == 0 and group_child_count > 0:
                    total_group_text_missing += 1
                    if slide_idx < 5:  # 只打印前5页的详情
                        print(f"\n  ⚠️ 第{slide_idx+1}页 GROUP '{shape.name}' 有{group_child_count}个子形状但无文字!")
                        print(f"     组位置: left={shape.left}, top={shape.top}")
            except Exception as e:
                print(f"  ❌ 第{slide_idx+1}页 GROUP 解析错误: {e}")

print(f"\n{'─'*60}")
print(f"  总形状数: {total_shapes}")
print(f"  有text_frame的形状: {total_with_textframe}")
print(f"  有非空文本的形状: {total_with_text}")
print(f"  有text_frame但文本为空: {total_empty_text}")
print(f"  GROUP形状: {total_groups}")
print(f"  GROUP子形状总数: {total_group_children}")
print(f"  无文字的GROUP: {total_group_text_missing}")

print(f"\n  形状类型分布:")
for st, count in sorted(type_counter.items(), key=lambda x: -x[1]):
    names = {
        1: 'AUTO_SHAPE', 6: 'GROUP', 7: 'GRAPHICAL_FRAME/OLE',
        9: 'LINE', 13: 'PICTURE', 14: 'PLACEHOLDER', 17: 'TEXT_BOX',
        19: 'LINE', 24: 'LEGACY_DIAGRAM', 31: 'TABLE',
    }
    print(f"    type={st:>2} ({names.get(st, 'OTHER'):>20}): {count}")

# ========================================================
# 分析2: 对比 groundtruth 统计
# ========================================================
print("\n" + "=" * 80)
print("  分析2: groundtruth vs pptx 直接解析 对比")
print("=" * 80)

gt_total_texts = 0
gt_group_with_text = 0
gt_group_texts_in_children = 0

for page in gt["pages"]:
    for shape in page.get("shapes", []):
        ti = shape.get("text_info")
        if ti and ti.get("full_text", "").strip():
            gt_total_texts += 1
        
        if shape.get("type") == "GROUP":
            children = shape.get("children", [])
            has_child_text = False
            for child in children:
                cti = child.get("text_info")
                if cti and cti.get("full_text", "").strip():
                    gt_group_texts_in_children += 1
                    has_child_text = True
                    # 检查嵌套
                    for nested in child.get("children", []):
                        nti = nested.get("text_info")
                        if nti and nti.get("full_text", "").strip():
                            gt_group_texts_in_children += 1
            if has_child_text:
                gt_group_with_text += 1

print(f"  GroundTruth 有文本的形状总数: {gt_total_texts}")
print(f"  GroundTruth 有文字的GROUP: {gt_group_with_text}")
print(f"  GroundTruth GROUP内文字形状: {gt_group_texts_in_children}")

# ========================================================
# 分析3: 运行 ppt_importer 的 text_parser 提取文本
# ========================================================
print("\n" + "=" * 80)
print("  分析3: 运行 ppt_importer 文本提取 - 找出丢弃的文本")
print("=" * 80)

from backend.app.services.ppt_importer.text_parser import _convert_textbox
from backend.app.services.ppt_importer.group_parser import _flatten_group

extracted_texts = []
failed_texts = []
group_extracted = 0
group_failed = 0

for slide_idx, slide in enumerate(prs.slides):
    slide_hlinks = {}
    for shape in slide.shapes:
        try:
            has_tf = hasattr(shape, 'has_text_frame') and shape.has_text_frame
            original_text = ''
            if has_tf:
                original_text = shape.text_frame.text.strip() if shape.text_frame.text else ''
            
            if shape.shape_type == 6:  # GROUP
                # 测试 group 展平
                try:
                    group_objs = _flatten_group(
                        shape, {}, {}, None, None, None, slide_w, slide_h
                    )
                    group_text_objs = [o for o in group_objs if o and o.get('type') == 'textbox']
                    group_extracted += len(group_text_objs)
                    
                    if original_text and not group_text_objs:
                        group_failed += 1
                        if group_failed <= 10:
                            print(f"\n  ⚠️ 第{slide_idx+1}页 GROUP '{shape.name}' 展平后无文字!")
                            print(f"     原始文本: '{original_text[:80]}'")
                            print(f"     子形状数: {len(shape.shapes)}")
                            # 详细检查子形状
                            for ci, child in enumerate(shape.shapes):
                                c_has_tf = hasattr(child, 'has_text_frame') and child.has_text_frame
                                c_text = child.text_frame.text.strip() if c_has_tf and child.text_frame.text else ''
                                c_type = child.shape_type
                                print(f"       子形状[{ci}] type={c_type} has_tf={c_has_tf} text='{c_text[:50]}'")
                except Exception as e:
                    group_failed += 1
                    if group_failed <= 5:
                        print(f"\n  ❌ 第{slide_idx+1}页 GROUP '{shape.name}' 展平失败: {e}")
                        traceback.print_exc()
                continue
            
            if has_tf and original_text:
                try:
                    obj = _convert_textbox(shape, {}, {}, None, None, slide_w, slide_h)
                    if obj:
                        extracted_texts.append(obj['text'])
                    else:
                        failed_texts.append({
                            'page': slide_idx + 1,
                            'name': shape.name,
                            'text': original_text[:80],
                            'type': shape.shape_type,
                            'reason': 'returned None'
                        })
                except Exception as e:
                    failed_texts.append({
                        'page': slide_idx + 1,
                        'name': shape.name,
                        'text': original_text[:80],
                        'type': shape.shape_type,
                        'reason': str(e)
                    })
        except Exception as e:
            pass

print(f"\n  成功提取文本: {len(extracted_texts)}")
print(f"  提取失败文本: {len(failed_texts)}")
print(f"  GROUP展平成功提取文字: {group_extracted}")
print(f"  GROUP展平后丢失文字: {group_failed}")

if failed_texts:
    print(f"\n  失败详情（前20条）:")
    for ft in failed_texts[:20]:
        print(f"    第{ft['page']}页 '{ft['name']}' type={ft['type']}: '{ft['text']}' → {ft['reason']}")

# ========================================================
# 分析4: 检查 text_parser 对空paragraph/run的处理
# ========================================================
print("\n" + "=" * 80)
print("  分析4: 文本提取问题根因分析")
print("=" * 80)

empty_run_count = 0
no_run_paragraphs = 0
whitespace_only = 0
shape_type_mismatch = 0

for slide_idx, slide in enumerate(prs.slides):
    for shape in slide.shapes:
        if shape.shape_type == 6:
            continue
        
        has_tf = hasattr(shape, 'has_text_frame') and shape.has_text_frame
        if not has_tf:
            continue
        
        text_frame = shape.text_frame
        full_text = text_frame.text.strip() if text_frame.text else ''
        
        if not full_text:
            continue
        
        # 检查 paragraphs/runs 结构
        for para_idx, para in enumerate(text_frame.paragraphs):
            if not para.runs:
                # 有文本但没有runs（可能是通过XML直接设置的）
                para_text = para.text.strip() if para.text else ''
                if para_text:
                    no_run_paragraphs += 1
                    if no_run_paragraphs <= 10:
                        print(f"  ⚠️ 第{slide_idx+1}页 '{shape.name}' para[{para_idx}] 有文本但无runs!")
                        print(f"     para.text='{para_text[:60]}'")
                        print(f"     shape.type={shape.shape_type}, name='{shape.name}'")
            else:
                for run in para.runs:
                    if not run.text:
                        empty_run_count += 1
        
        # 检查shape_type是否在 _main.py 的处理分支中
        st = shape.shape_type
        # _main.py 处理: line, table, group(type=6), freeform(type=5), 
        # autoshape(type=1), has_text_frame, picture(type=13), ole(type=7), else
        # 但有些shape_type可能没有匹配的分支
        if st not in (1, 5, 6, 7, 9, 13, 14, 17, 19, 31):
            shape_type_mismatch += 1
            if shape_type_mismatch <= 5:
                print(f"  ⚠️ 第{slide_idx+1}页 shape_type={st} 可能未被处理!")
                print(f"     name='{shape.name}', text='{full_text[:50]}'")

print(f"\n  无runs的段落: {no_run_paragraphs}")
print(f"  空runs: {empty_run_count}")
print(f"  未知shape_type: {shape_type_mismatch}")

# ========================================================
# 分析5: 深入检查 group 子形状的 shape_type 分布
# ========================================================
print("\n" + "=" * 80)
print("  分析5: GROUP子形状类型分布")
print("=" * 80)

group_child_types = {}
group_child_no_dispatch = 0

for slide_idx, slide in enumerate(prs.slides):
    for shape in slide.shapes:
        if shape.shape_type != 6:
            continue
        try:
            for child in shape.shapes:
                cst = child.shape_type
                group_child_types[cst] = group_child_types.get(cst, 0) + 1
                
                # 检查 group_parser._dispatch_child 是否能处理
                has_tf = hasattr(child, 'has_text_frame') and child.has_text_frame
                child_text = child.text_frame.text.strip() if has_tf and child.text_frame.text else ''
                
                # dispatch_child 处理: cxnSp, table, type=1, has_text_frame, type=13, type=7
                # 不处理的: type=5(freeform), type=14(placeholder), type=17(text_box), etc.
                if cst not in (1, 6, 7, 13) and not has_tf:
                    # 检查是否是line
                    tag = getattr(getattr(child, '_element', None), 'tag', '')
                    is_line = tag.endswith('}cxnSp') or 'cxnSp' in tag
                    if not is_line and child_text:
                        group_child_no_dispatch += 1
                        if group_child_no_dispatch <= 10:
                            print(f"  ⚠️ GROUP内子形状 type={cst} 不在dispatch范围但有文字!")
                            print(f"     text='{child_text[:50]}'")
        except:
            pass

names = {
    1: 'AUTO_SHAPE', 6: 'GROUP', 7: 'GRAPHICAL_FRAME/OLE',
    9: 'LINE', 13: 'PICTURE', 14: 'PLACEHOLDER', 17: 'TEXT_BOX',
    19: 'LINE', 24: 'LEGACY_DIAGRAM', 31: 'TABLE',
}
print(f"\n  GROUP子形状类型分布:")
for cst, count in sorted(group_child_types.items(), key=lambda x: -x[1]):
    print(f"    type={cst:>2} ({names.get(cst, 'OTHER'):>20}): {count}")
print(f"\n  GROUP内未被dispatch但有文字的子形状: {group_child_no_dispatch}")

# ========================================================
# 分析6: 检查 _main.py 中 AUTO_SHAPE 分支遗漏文字
# ========================================================
print("\n" + "=" * 80)
print("  分析6: AUTO_SHAPE(type=1) 的文字处理检查")
print("=" * 80)

autoshape_with_text = 0
autoshape_text_as_textbox = 0
autoshape_text_lost = 0

for slide_idx, slide in enumerate(prs.slides):
    for shape in slide.shapes:
        if shape.shape_type != 1:
            continue
        has_tf = hasattr(shape, 'has_text_frame') and shape.has_text_frame
        if not has_tf:
            continue
        text = shape.text_frame.text.strip() if shape.text_frame.text else ''
        if not text:
            continue
        
        autoshape_with_text += 1
        
        # 在 _main.py 中，type=1 先走 _convert_autoshape
        # 如果返回None（非rect/oval），走 _convert_shape_as_image
        # 然后如果还有文字，额外添加 _convert_textbox
        from backend.app.services.ppt_importer.shape_parser import _convert_autoshape
        auto_obj = _convert_autoshape(shape, slide_w, slide_h)
        
        if auto_obj is None:
            # 不是rect/oval，检查是否能渲染为图片
            from backend.app.services.ppt_importer.shape_renderer import _is_renderable_shape
            is_renderable = _is_renderable_shape(shape)
            if is_renderable:
                # 会走渲染为图片，然后检查文字
                # _main.py 中: if hasattr(shape, 'text_frame') and shape.has_text_frame: ...
                # 这段逻辑是正确的
                autoshape_text_as_textbox += 1
            else:
                # 不是renderable，_convert_shape_as_image返回None
                # _main.py中: 如果不是rect/oval且不可渲染，只走_textbox
                # 但代码逻辑是：先 _convert_autoshape → None, 然后 _convert_shape_as_image → None
                # 然后才检查 text_frame
                autoshape_text_as_textbox += 1
        else:
            # 是rect/oval，_main.py 只返回rect/ellipse
            # 不会检查文字！这是BUG
            autoshape_text_lost += 1
            if autoshape_text_lost <= 10:
                print(f"  ⚠️ 第{slide_idx+1}页 AUTO_SHAPE '{shape.name}' 有文字但被当作纯形状!")
                print(f"     auto_shape_type: {shape.auto_shape_type}")
                print(f"     text: '{text[:60]}'")

print(f"\n  AUTO_SHAPE含文字: {autoshape_with_text}")
print(f"  正确提取为textbox: {autoshape_text_as_textbox}")
print(f"  文字丢失（被当作纯形状）: {autoshape_text_lost}")

print("\n" + "=" * 80)
print("  诊断完成")
print("=" * 80)
