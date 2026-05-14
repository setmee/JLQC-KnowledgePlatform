"""详细分析正式文件.pptx的内容结构"""
import sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
from pptx import Presentation
from pptx.enum.text import PP_ALIGN
from collections import Counter

pptx_path = r'd:\project\demo4\test\正式文件.pptx'
prs = Presentation(pptx_path)

VERBOSE = False  # 全局控制
type_counter = Counter()
bg_counter = Counter()

def get_shape_type_name(st):
    names = {
        1: 'AUTO_SHAPE', 6: 'GROUP', 7: 'GRAPHICAL_FRAME',
        9: 'LINE', 13: 'PICTURE', 14: 'PLACEHOLDER', 17: 'TEXT_BOX',
        19: 'LINE', 24: 'LEGACY_DIAGRAM', 31: 'TABLE',
    }
    return names.get(st, f'OTHER({st})')

def analyze_shape(shape, depth=0):
    global VERBOSE
    st = shape.shape_type
    name = getattr(shape, 'name', '?')
    type_name = get_shape_type_name(st)
    type_counter[type_name] += 1
    
    indent = "  " * depth
    
    if VERBOSE:
        left = shape.left
        top = shape.top
        width = shape.width
        height = shape.height
        print(f"{indent}[{type_name}] '{name}' pos=({left/914400:.2f},{top/914400:.2f})in size=({width/914400:.2f},{height/914400:.2f})in")
    
    # GROUP
    if st == 6:
        try:
            children = shape.shapes
            if VERBOSE:
                print(f"{indent}  子形状数: {len(children)}")
            for child in children:
                analyze_shape(child, depth+1)
        except Exception as e:
            if VERBOSE:
                print(f"{indent}  GROUP解析错误: {e}")
        return
    
    # AutoShape
    if st == 1:
        try:
            ast = shape.auto_shape_type
            type_counter[f"AUTO_SHAPE.{ast}"] += 1
            if VERBOSE:
                print(f"{indent}  auto_shape_type: {ast}")
        except:
            pass
    
    # PICTURE
    if st == 13:
        try:
            img = shape.image
            type_counter['图片bytes'] += len(img.blob)
            if VERBOSE:
                print(f"{indent}  图片: {img.content_type}, {len(img.blob)} bytes")
        except:
            pass
    
    # TABLE
    if st == 31:
        try:
            tbl = shape.table
            rows = len(tbl.rows)
            cols = len(tbl.columns)
            type_counter['表格规模'] += rows * cols
            if VERBOSE:
                print(f"{indent}  表格: {rows}行 x {cols}列")
            for r in range(min(rows, 3)):
                for c in range(min(cols, 4)):
                    cell = tbl.cell(r, c)
                    txt = cell.text[:20].replace('\n', ' ')
                    if txt.strip() and VERBOSE:
                        print(f"{indent}    [{r},{c}]: \"{txt}\"")
        except Exception as e:
            if VERBOSE:
                print(f"{indent}  表格解析错误: {e}")
    
    # GRAPHICAL_FRAME
    if st == 7:
        try:
            xml_str = shape._element.xml[:500]
            if 'chart' in xml_str.lower():
                type_counter['Chart'] += 1
                if VERBOSE:
                    print(f"{indent}  -> 图表(Chart)")
            elif 'dgm' in xml_str.lower():
                type_counter['SmartArt'] += 1
                if VERBOSE:
                    print(f"{indent}  -> SmartArt")
            else:
                type_counter['未知GRAPHICAL_FRAME'] += 1
                if VERBOSE:
                    print(f"{indent}  -> 未知GRAPHICAL_FRAME")
        except:
            pass
    
    # 文本分析
    if hasattr(shape, 'has_text_frame') and shape.has_text_frame:
        tf = shape.text_frame
        text = tf.text[:80].replace('\n', '\\n')
        if text.strip():
            if VERBOSE:
                print(f"{indent}  文本: \"{text}\"")
            for para in tf.paragraphs:
                for run in para.runs:
                    font = run.font
                    if VERBOSE and font.size:
                        info = f"字号={font.size.pt}pt"
                        if font.bold: info += " 粗体"
                        if font.name: info += f" 字体={font.name}"
                        print(f"{indent}    \"{run.text[:30]}\" [{info}]")
                    # 统计字体
                    if font.name:
                        type_counter[f"字体:{font.name}"] += 1
                    if font.size:
                        type_counter[f"字号:{font.size.pt}pt"] += 1
    
    # 渐变
    try:
        xml_str = shape._element.xml
        if 'gradFill' in xml_str:
            type_counter['渐变填充'] += 1
            if VERBOSE:
                print(f"{indent}  渐变填充")
        if 'effectLst' in xml_str:
            type_counter['阴影/效果'] += 1
            if VERBOSE:
                print(f"{indent}  阴影/效果")
    except:
        pass
    
    # 旋转
    if hasattr(shape, 'rotation') and shape.rotation:
        type_counter['有旋转'] += 1

# 基本信息
print(f"幻灯片尺寸: {prs.slide_width/914400:.2f} x {prs.slide_height/914400:.2f} 英寸 (16:9)")
print(f"幻灯片数量: {len(prs.slides)}")
print()

# 分析前20页（详细）
VERBOSE = True
for si, slide in enumerate(prs.slides):
    if si >= 20:
        break
    print(f"\n{'='*60}")
    print(f"第 {si+1} 页 (共{len(slide.shapes)}个形状)")
    print(f"{'='*60}")
    
    # 背景
    try:
        bg_xml = slide.background._element.xml
        if 'solidFill' in bg_xml:
            bg_counter['纯色'] += 1
            print("  背景: 纯色填充")
        elif 'gradFill' in bg_xml:
            bg_counter['渐变'] += 1
            print("  背景: 渐变填充")
        elif 'blipFill' in bg_xml:
            bg_counter['图片'] += 1
            print("  背景: 图片填充")
        else:
            bg_counter['其他'] += 1
    except:
        bg_counter['无/继承'] += 1
    
    for shape in slide.shapes:
        analyze_shape(shape)
        if VERBOSE:
            print()

# 统计所有页
VERBOSE = False
for si, slide in enumerate(prs.slides):
    if si < 3:
        continue
    try:
        bg_xml = slide.background._element.xml
        if 'solidFill' in bg_xml:
            bg_counter['纯色'] += 1
        elif 'gradFill' in bg_xml:
            bg_counter['渐变'] += 1
        elif 'blipFill' in bg_xml:
            bg_counter['图片'] += 1
        else:
            bg_counter['其他'] += 1
    except:
        bg_counter['无/继承'] += 1
    
    for shape in slide.shapes:
        analyze_shape(shape)

print(f"\n\n{'='*60}")
print("=== 全局统计 ===")
print(f"{'='*60}")
print(f"\n--- 形状类型 ---")
for k, v in sorted(type_counter.items(), key=lambda x: -x[1]):
    if not k.startswith('字体:') and not k.startswith('字号:'):
        print(f"  {k}: {v}")

print(f"\n--- 背景类型 ---")
for k, v in sorted(bg_counter.items(), key=lambda x: -x[1]):
    print(f"  {k}: {v}")

# 字体前10
font_items = [(k, v) for k, v in type_counter.items() if k.startswith('字体:')]
if font_items:
    print(f"\n--- 使用的字体 (前10) ---")
    for k, v in sorted(font_items, key=lambda x: -x[1])[:10]:
        print(f"  {k}: {v}")

# 字号前10
size_items = [(k, v) for k, v in type_counter.items() if k.startswith('字号:')]
if size_items:
    print(f"\n--- 使用的字号 (前10) ---")
    for k, v in sorted(size_items, key=lambda x: -x[1])[:10]:
        print(f"  {k}: {v}")