"""
阶段3+4: 比对PPTX基准与转换结果，生成可视化HTML测试报告
输入: groundtruth.json, conversion_result.json
输出: diff_report.json, test_report.html
"""
import sys
import io
import json
import os
import html as html_module
import re

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

BASE_DIR = r'd:\DevelopmentRequirements\demo4\demo4\test\qos_audit'
GROUNDTRUTH_PATH = os.path.join(BASE_DIR, 'groundtruth.json')
CONVERSION_PATH = os.path.join(BASE_DIR, 'conversion_result.json')
DIFF_REPORT_PATH = os.path.join(BASE_DIR, 'diff_report.json')
HTML_REPORT_PATH = os.path.join(BASE_DIR, 'test_report.html')
SLIDES_DIR = os.path.join(BASE_DIR, 'slides_output')


def normalize_text(text):
    """标准化文本用于比对"""
    if not text:
        return ""
    # 去除多余空白、换行
    text = re.sub(r'\s+', ' ', text).strip()
    # 全角空格
    text = text.replace('\u3000', ' ')
    return text


def collect_all_pptx_texts(page_data):
    """递归收集PPTX页面中所有文本(包括GROUP内的)"""
    all_texts = []
    
    def _collect_shape(shape):
        if "text_info" in shape and shape["text_info"]["full_text"].strip():
            all_texts.append(normalize_text(shape["text_info"]["full_text"]))
        if "children" in shape:
            for child in shape["children"]:
                _collect_shape(child)
    
    for shape in page_data.get("shapes", []):
        _collect_shape(shape)
    
    return all_texts


def collect_all_pptx_text_shapes(page_data):
    """递归收集所有含文本的形状信息(包括GROUP内的)"""
    shapes = []
    
    def _collect(shape, depth=0):
        info = {
            "type": shape.get("type", "?"),
            "name": shape.get("name", "?"),
            "depth": depth,
        }
        if "left_in" in shape:
            info["left_in"] = shape["left_in"]
            info["top_in"] = shape["top_in"]
            info["width_in"] = shape["width_in"]
            info["height_in"] = shape["height_in"]
        
        if "text_info" in shape:
            txt = shape["text_info"]["full_text"].strip()
            if txt:
                info["text"] = normalize_text(txt)
                info["has_text"] = True
                # 收集字体信息
                fonts = set()
                for para in shape["text_info"].get("paragraphs", []):
                    for run in para.get("runs", []):
                        if run.get("font_name"):
                            fonts.add(run["font_name"])
                if fonts:
                    info["fonts"] = list(fonts)
        
        if "image" in shape:
            info["image_size"] = shape["image"]["size_bytes"]
        
        if "table" in shape:
            info["table"] = f"{shape['table']['rows']}x{shape['table']['cols']}"
        
        if "effects" in shape:
            info["effects"] = shape["effects"]
        
        if "rotation" in shape:
            info["rotation"] = shape["rotation"]
        
        shapes.append(info)
        
        if "children" in shape:
            for child in shape["children"]:
                _collect(child, depth + 1)
    
    for shape in page_data.get("shapes", []):
        _collect(shape)
    
    return shapes


def compare_page(gt_page, conv_page):
    """比对单页内容"""
    result = {
        "page_index": gt_page["page_index"],
        "page_number": gt_page["page_number"],
        "issues": [],
        "stats": {}
    }
    
    # 收集PPTX原始文本
    pptx_texts = collect_all_pptx_texts(gt_page)
    pptx_text_joined = " ".join(pptx_texts).strip()
    
    # 收集转换后的文本
    conv_texts = [normalize_text(t["text"]) for t in conv_page.get("texts", [])]
    conv_text_joined = " ".join(conv_texts).strip()
    
    # 统计
    result["stats"]["pptx_text_shapes"] = gt_page["summary"]["text_shapes"]
    result["stats"]["pptx_image_shapes"] = gt_page["summary"]["image_shapes"]
    result["stats"]["pptx_group_shapes"] = gt_page["summary"]["group_shapes"]
    result["stats"]["pptx_table_shapes"] = gt_page["summary"]["table_shapes"]
    result["stats"]["conv_text_blocks"] = len(conv_texts)
    result["stats"]["pptx_total_shapes"] = gt_page["shapes_count"]
    
    # 详细形状信息
    pptx_shapes = collect_all_pptx_text_shapes(gt_page)
    pptx_shapes_with_text = [s for s in pptx_shapes if s.get("has_text")]
    pptx_shapes_with_images = [s for s in pptx_shapes if "image_size" in s]
    
    result["stats"]["pptx_text_items_recursive"] = len(pptx_shapes_with_text)
    result["stats"]["pptx_image_items_recursive"] = len(pptx_shapes_with_images)
    
    # === 检查1: 文本内容丢失 ===
    # 逐个检查PPTX中的文本是否在转换结果中出现
    missing_texts = []
    for pt in pptx_texts:
        if not pt:
            continue
        # 检查是否在转换文本中能找到(允许部分匹配)
        found = False
        # 先尝试完全包含
        if pt in conv_text_joined:
            found = True
        else:
            # 尝试去掉标点后匹配
            pt_clean = re.sub(r'[^\w\u4e00-\u9fff]', '', pt)
            conv_clean = re.sub(r'[^\w\u4e00-\u9fff]', '', conv_text_joined)
            if pt_clean and pt_clean in conv_clean:
                found = True
            else:
                # 尝试关键词匹配 (至少连续4个字)
                if len(pt_clean) >= 4:
                    max_match = 0
                    for i in range(0, len(pt_clean) - 3):
                        chunk = pt_clean[i:i+4]
                        if chunk in conv_clean:
                            max_match = max(max_match, len(chunk))
                            # 尝试扩展
                            for end in range(i+5, min(i+20, len(pt_clean)+1)):
                                if pt_clean[i:end] in conv_clean:
                                    max_match = max(max_match, end - i)
                                else:
                                    break
                    if max_match >= min(8, len(pt_clean) * 0.5):
                        found = True
        
        if not found and len(pt) > 3:
            missing_texts.append(pt[:100])
    
    if missing_texts:
        issue = {
            "type": "TEXT_LOSS",
            "severity": "HIGH" if len(missing_texts) > 2 else "MEDIUM",
            "count": len(missing_texts),
            "details": missing_texts[:10]  # 最多显示10个
        }
        result["issues"].append(issue)
    
    # === 检查2: 文本数量差异 ===
    text_count_diff = len(pptx_shapes_with_text) - len(conv_texts)
    if abs(text_count_diff) > 5:
        result["issues"].append({
            "type": "TEXT_COUNT_MISMATCH",
            "severity": "MEDIUM",
            "pptx_count": len(pptx_shapes_with_text),
            "conv_count": len(conv_texts),
            "diff": text_count_diff
        })
    
    # === 检查3: 图片丢失 ===
    # 通过形状中图片数量对比PDF中图片块数量（PDF中图片会被渲染到背景图）
    pptx_img_count = len(pptx_shapes_with_images)
    if pptx_img_count > 0:
        # 图片应该被渲染到页面背景图中，这里仅做记录
        result["stats"]["note"] = f"原始有{pptx_img_count}张图片，已渲染到背景图中"
    
    # === 检查4: 特殊元素（GROUP/TABLE/SmartArt）===
    if gt_page["summary"]["group_shapes"] > 0:
        group_count = gt_page["summary"]["group_shapes"]
        result["issues"].append({
            "type": "HAS_GROUP_SHAPES",
            "severity": "INFO",
            "count": group_count,
            "details": "GROUP形状在PDF中会被展平，内部文本提取可能不完整"
        })
    
    if gt_page["summary"]["table_shapes"] > 0:
        result["issues"].append({
            "type": "HAS_TABLE",
            "severity": "INFO",
            "count": gt_page["summary"]["table_shapes"],
            "details": "表格在PDF转换后可能丢失格式"
        })
    
    # === 检查5: 特殊效果 ===
    shapes_with_effects = [s for s in pptx_shapes if "effects" in s]
    if shapes_with_effects:
        result["issues"].append({
            "type": "HAS_EFFECTS",
            "severity": "LOW",
            "count": len(shapes_with_effects),
            "details": "含渐变/阴影等效果的形状可能在转换后视觉差异"
        })
    
    # === 检查6: 特殊字体 ===
    special_fonts = set()
    for s in pptx_shapes_with_text:
        for f in s.get("fonts", []):
            if f not in ["微软雅黑", "等线", "宋体", "Calibri", "Arial"]:
                special_fonts.add(f)
    if special_fonts:
        result["issues"].append({
            "type": "SPECIAL_FONTS",
            "severity": "MEDIUM",
            "fonts": list(special_fonts),
            "details": "特殊字体在LibreOffice中可能被替换"
        })
    
    # === 检查7: 旋转形状 ===
    rotated_shapes = [s for s in pptx_shapes if "rotation" in s]
    if rotated_shapes:
        result["issues"].append({
            "type": "HAS_ROTATION",
            "severity": "LOW",
            "count": len(rotated_shapes),
            "details": "旋转的形状在转换后位置可能偏移"
        })
    
    # === 检查8: 页码对比 ===
    # 检查页码占位符
    page_num_shapes = [s for s in pptx_shapes if s.get("name", "").startswith("灯片编号") or s.get("name", "").startswith("页码")]
    if page_num_shapes:
        for s in page_num_shapes:
            pn_text = s.get("text", "").strip()
            if pn_text and not pn_text.isdigit():
                result["issues"].append({
                    "type": "PAGE_NUMBER_FORMAT",
                    "severity": "LOW",
                    "details": f"页码格式异常: '{pn_text}'"
                })
    
    # 严重度评分
    severity_counts = {"HIGH": 0, "MEDIUM": 0, "LOW": 0, "INFO": 0}
    for issue in result["issues"]:
        sev = issue.get("severity", "INFO")
        severity_counts[sev] = severity_counts.get(sev, 0) + 1
    
    result["severity_counts"] = severity_counts
    result["overall_severity"] = "HIGH" if severity_counts["HIGH"] > 0 else \
                                  "MEDIUM" if severity_counts["MEDIUM"] > 0 else \
                                  "LOW" if severity_counts["LOW"] > 0 else "OK"
    
    # 保存原始数据引用(精简版)
    result["pptx_text_preview"] = pptx_text_joined[:300] if pptx_text_joined else "(空)"
    result["conv_text_preview"] = conv_text_joined[:300] if conv_text_joined else "(空)"
    result["conv_text_blocks"] = conv_texts[:20]  # 前20个文本块
    
    return result


def generate_html_report(gt_data, conv_data, diff_pages):
    """生成可视化HTML测试报告"""
    
    # 全局统计
    total_issues = sum(len(p["issues"]) for p in diff_pages)
    high_issues = sum(p["severity_counts"].get("HIGH", 0) for p in diff_pages)
    medium_issues = sum(p["severity_counts"].get("MEDIUM", 0) for p in diff_pages)
    low_issues = sum(p["severity_counts"].get("LOW", 0) for p in diff_pages)
    info_issues = sum(p["severity_counts"].get("INFO", 0) for p in diff_pages)
    
    pages_with_high = sum(1 for p in diff_pages if p["severity_counts"].get("HIGH", 0) > 0)
    pages_with_medium = sum(1 for p in diff_pages if p["severity_counts"].get("MEDIUM", 0) > 0)
    pages_ok = sum(1 for p in diff_pages if p["overall_severity"] == "OK")
    
    total_pptx_texts = gt_data["global_stats"]["total_text_shapes"]
    total_conv_texts = sum(len(conv_data["pages"][i].get("texts", [])) for i in range(len(conv_data["pages"])))
    
    # 构建页面比对数据 (JSON嵌入到HTML中)
    pages_compare_data = []
    for i, dp in enumerate(diff_pages):
        conv_page = conv_data["pages"][i]
        gt_page = gt_data["pages"][i]
        
        # 文本块坐标(用于叠加显示)
        text_overlays = []
        for tb in conv_page.get("texts", []):
            text_overlays.append({
                "text": tb["text"][:50],
                "x": tb["x"],
                "y": tb["y"],
                "w": tb["w"],
                "h": tb["h"]
            })
        
        pages_compare_data.append({
            "page_index": i,
            "image": conv_page.get("image", f"page_{i}.png"),
            "width": conv_page.get("width", 2667),
            "height": conv_page.get("height", 1500),
            "issues": dp["issues"],
            "severity_counts": dp["severity_counts"],
            "overall_severity": dp["overall_severity"],
            "pptx_text_preview": dp["pptx_text_preview"],
            "conv_text_preview": dp["conv_text_preview"],
            "stats": dp["stats"],
            "text_overlays": text_overlays[:50],  # 限制50个避免HTML过大
            "conv_text_blocks": dp.get("conv_text_blocks", [])[:20]
        })
    
    pages_json = json.dumps(pages_compare_data, ensure_ascii=False)
    
    # 生成严重问题页面列表
    high_pages_html = ""
    for dp in diff_pages:
        if dp["severity_counts"].get("HIGH", 0) > 0:
            issues_text = "; ".join(
                f"{i['type']}({i.get('count', '')})" for i in dp["issues"] if i["severity"] == "HIGH"
            )
            high_pages_html += f'<span class="badge high" onclick="goToPage({dp["page_index"]})">第{dp["page_number"]}页: {issues_text}</span> '
    
    medium_pages_html = ""
    for dp in diff_pages:
        if dp["severity_counts"].get("MEDIUM", 0) > 0 and dp["severity_counts"].get("HIGH", 0) == 0:
            issues_text = "; ".join(
                f"{i['type']}({i.get('count', '')})" for i in dp["issues"] if i["severity"] == "MEDIUM"
            )
            medium_pages_html += f'<span class="badge medium" onclick="goToPage({dp["page_index"]})">第{dp["page_number"]}页</span> '
    
    html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>QOS1.0 定稿 PPTX导入质量检查报告</title>
<style>
* {{ margin: 0; padding: 0; box-sizing: border-box; }}
body {{ font-family: "Microsoft YaHei", "Segoe UI", sans-serif; background: #f5f5f5; color: #333; }}
.header {{ background: linear-gradient(135deg, #1a1a2e, #16213e); color: white; padding: 20px 30px; }}
.header h1 {{ font-size: 22px; margin-bottom: 8px; }}
.header .meta {{ font-size: 13px; color: #aaa; }}
.dashboard {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 15px; padding: 20px 30px; background: white; margin: 15px 20px; border-radius: 10px; box-shadow: 0 2px 8px rgba(0,0,0,0.08); }}
.stat-card {{ text-align: center; padding: 15px; }}
.stat-card .number {{ font-size: 36px; font-weight: bold; }}
.stat-card .label {{ font-size: 13px; color: #666; margin-top: 5px; }}
.stat-card.high .number {{ color: #e74c3c; }}
.stat-card.medium .number {{ color: #f39c12; }}
.stat-card.low .number {{ color: #3498db; }}
.stat-card.ok .number {{ color: #27ae60; }}
.section {{ margin: 15px 20px; background: white; border-radius: 10px; box-shadow: 0 2px 8px rgba(0,0,0,0.08); padding: 20px; }}
.section h2 {{ font-size: 16px; margin-bottom: 12px; padding-bottom: 8px; border-bottom: 2px solid #eee; }}
.badge {{ display: inline-block; padding: 4px 10px; border-radius: 4px; font-size: 12px; margin: 3px; cursor: pointer; }}
.badge.high {{ background: #ffeaa7; color: #d63031; border: 1px solid #d63031; }}
.badge.medium {{ background: #fff3cd; color: #856404; border: 1px solid #856404; }}
.badge.low {{ background: #d1ecf1; color: #0c5460; border: 1px solid #0c5460; }}
.badge.info {{ background: #e8f5e9; color: #2e7d32; border: 1px solid #2e7d32; }}
.viewer {{ margin: 15px 20px; }}
.viewer-controls {{ display: flex; align-items: center; gap: 10px; padding: 12px 20px; background: white; border-radius: 10px 10px 0 0; box-shadow: 0 2px 8px rgba(0,0,0,0.08); }}
.viewer-controls button {{ padding: 6px 16px; border: 1px solid #ddd; background: white; border-radius: 4px; cursor: pointer; font-size: 14px; }}
.viewer-controls button:hover {{ background: #f0f0f0; }}
.viewer-controls input {{ width: 60px; padding: 4px 8px; border: 1px solid #ddd; border-radius: 4px; text-align: center; }}
.viewer-controls .page-info {{ font-size: 14px; color: #666; }}
.viewer-controls .severity-tag {{ padding: 3px 8px; border-radius: 3px; font-size: 12px; font-weight: bold; }}
.severity-tag.HIGH {{ background: #e74c3c; color: white; }}
.severity-tag.MEDIUM {{ background: #f39c12; color: white; }}
.severity-tag.LOW {{ background: #3498db; color: white; }}
.severity-tag.OK {{ background: #27ae60; color: white; }}
.viewer-main {{ display: flex; gap: 0; background: white; border-radius: 0 0 10px 10px; box-shadow: 0 2px 8px rgba(0,0,0,0.08); min-height: 600px; }}
.slide-panel {{ flex: 1; position: relative; background: #2c2c2c; display: flex; align-items: center; justify-content: center; padding: 20px; overflow: auto; }}
.slide-container {{ position: relative; }}
.slide-container img {{ max-width: 100%; max-height: 560px; display: block; }}
.text-overlay {{ position: absolute; border: 1px solid rgba(255,255,0,0.5); background: rgba(255,255,0,0.1); cursor: pointer; font-size: 0; }}
.text-overlay:hover {{ background: rgba(255,255,0,0.3); }}
.text-overlay .tip {{ display: none; position: absolute; top: -25px; left: 0; background: #333; color: white; padding: 2px 6px; border-radius: 3px; font-size: 11px; white-space: nowrap; z-index: 10; }}
.text-overlay:hover .tip {{ display: block; }}
.info-panel {{ width: 380px; border-left: 1px solid #eee; overflow-y: auto; padding: 15px; }}
.info-panel h3 {{ font-size: 14px; margin-bottom: 10px; color: #333; }}
.info-panel .issue-item {{ padding: 8px 10px; margin-bottom: 6px; border-radius: 4px; font-size: 12px; border-left: 3px solid; }}
.issue-item.HIGH {{ background: #fff5f5; border-color: #e74c3c; }}
.issue-item.MEDIUM {{ background: #fffbf0; border-color: #f39c12; }}
.issue-item.LOW {{ background: #f0f8ff; border-color: #3498db; }}
.issue-item.INFO {{ background: #f0fff0; border-color: #27ae60; }}
.issue-item .issue-type {{ font-weight: bold; }}
.issue-item .issue-detail {{ color: #666; margin-top: 3px; }}
.text-preview {{ margin-top: 12px; }}
.text-preview h4 {{ font-size: 13px; color: #666; margin-bottom: 6px; }}
.text-preview pre {{ background: #f8f8f8; padding: 8px; border-radius: 4px; font-size: 11px; max-height: 150px; overflow-y: auto; white-space: pre-wrap; word-break: break-all; }}
.toggle-overlay {{ font-size: 12px; padding: 3px 8px; }}
.stats-grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 6px; margin-bottom: 10px; }}
.stats-grid .stat-item {{ font-size: 12px; padding: 4px 8px; background: #f8f8f8; border-radius: 3px; }}
.stats-grid .stat-item span {{ font-weight: bold; }}
.page-list {{ display: flex; flex-wrap: wrap; gap: 3px; margin-top: 10px; }}
.page-btn {{ width: 32px; height: 24px; border: 1px solid #ddd; background: white; border-radius: 3px; cursor: pointer; font-size: 11px; display: flex; align-items: center; justify-content: center; }}
.page-btn.HIGH {{ background: #e74c3c; color: white; border-color: #e74c3c; }}
.page-btn.MEDIUM {{ background: #f39c12; color: white; border-color: #f39c12; }}
.page-btn.LOW {{ background: #3498db; color: white; border-color: #3498db; }}
.page-btn.OK {{ background: #27ae60; color: white; border-color: #27ae60; }}
.page-btn:hover {{ opacity: 0.8; }}
.page-btn.active {{ outline: 2px solid #333; }}
.legend {{ display: flex; gap: 15px; font-size: 12px; margin-top: 10px; }}
.legend span {{ display: flex; align-items: center; gap: 4px; }}
.legend .dot {{ width: 12px; height: 12px; border-radius: 2px; }}
</style>
</head>
<body>

<div class="header">
    <h1>📋 QOS1.0 定稿 PPTX导入质量检查报告</h1>
    <div class="meta">
        源文件: {gt_data['source_file']} | 
        总页数: {gt_data['total_slides']} | 
        幻灯片尺寸: {gt_data['slide_width_in']}" × {gt_data['slide_height_in']}" |
        转换DPI: {conv_data.get('dpi', 200)}
    </div>
</div>

<div class="dashboard">
    <div class="stat-card high">
        <div class="number">{high_issues}</div>
        <div class="label">🔴 严重问题 (HIGH)</div>
    </div>
    <div class="stat-card medium">
        <div class="number">{medium_issues}</div>
        <div class="label">🟡 中等问题 (MEDIUM)</div>
    </div>
    <div class="stat-card low">
        <div class="number">{low_issues}</div>
        <div class="label">🔵 轻微问题 (LOW)</div>
    </div>
    <div class="stat-card ok">
        <div class="number">{pages_ok}/{gt_data['total_slides']}</div>
        <div class="label">✅ 正常页面</div>
    </div>
    <div class="stat-card">
        <div class="number">{total_pptx_texts}</div>
        <div class="label">PPTX文本形状</div>
    </div>
    <div class="stat-card">
        <div class="number">{total_conv_texts}</div>
        <div class="label">转换文本块</div>
    </div>
    <div class="stat-card">
        <div class="number">{gt_data['global_stats']['total_image_shapes']}</div>
        <div class="label">PPTX图片数</div>
    </div>
    <div class="stat-card">
        <div class="number">{gt_data['global_stats']['total_group_shapes']}</div>
        <div class="label">PPTX组合形状</div>
    </div>
</div>

<div class="section">
    <h2>🚨 严重问题页面 (文本丢失)</h2>
    <div>{high_pages_html if high_pages_html else '<span style="color:green">无严重问题</span>'}</div>
</div>

<div class="section">
    <h2>⚠️ 中等问题页面</h2>
    <div>{medium_pages_html if medium_pages_html else '<span style="color:green">无中等问题</span>'}</div>
</div>

<div class="section">
    <h2>📊 页面质量总览 (点击跳转)</h2>
    <div class="page-list" id="pageList"></div>
    <div class="legend">
        <span><div class="dot" style="background:#e74c3c"></div>严重</span>
        <span><div class="dot" style="background:#f39c12"></div>中等</span>
        <span><div class="dot" style="background:#3498db"></div>轻微</span>
        <span><div class="dot" style="background:#27ae60"></div>正常</span>
    </div>
</div>

<div class="viewer">
    <div class="viewer-controls">
        <button onclick="prevPage()">◀ 上一页</button>
        <button onclick="nextPage()">下一页 ▶</button>
        <span class="page-info">第 <input type="number" id="pageInput" min="1" max="{gt_data['total_slides']}" value="1" onchange="goToPage(this.value-1)"> / {gt_data['total_slides']} 页</span>
        <span class="severity-tag" id="currentSeverity">OK</span>
        <label class="toggle-overlay"><input type="checkbox" id="showOverlay" onchange="toggleOverlay()"> 显示文本块叠加</label>
        <span id="overlayCount" style="font-size:12px;color:#666"></span>
    </div>
    <div class="viewer-main">
        <div class="slide-panel">
            <div class="slide-container" id="slideContainer">
                <img id="slideImage" src="" alt="幻灯片">
                <div id="overlayLayer"></div>
            </div>
        </div>
        <div class="info-panel" id="infoPanel">
            <h3>页面信息</h3>
            <div id="pageStats" class="stats-grid"></div>
            <h3>问题列表</h3>
            <div id="issuesList"></div>
            <div class="text-preview">
                <h4>PPTX原始文本</h4>
                <pre id="pptxText"></pre>
            </div>
            <div class="text-preview">
                <h4>转换提取文本块</h4>
                <pre id="convText"></pre>
            </div>
        </div>
    </div>
</div>

<script>
const pagesData = {pages_json};
let currentPage = 0;
const totalPages = pagesData.length;
let overlayVisible = false;

function init() {{
    renderPageList();
    goToPage(0);
}}

function renderPageList() {{
    const container = document.getElementById('pageList');
    let html = '';
    for (let i = 0; i < totalPages; i++) {{
        const p = pagesData[i];
        const sev = p.overall_severity;
        html += `<div class="page-btn ${{sev}} ${{i===currentPage?'active':''}}" onclick="goToPage(${{i}})" title="第${{i+1}}页 ${{sev}}">${{i+1}}</div>`;
    }}
    container.innerHTML = html;
}}

function goToPage(idx) {{
    if (idx < 0) idx = 0;
    if (idx >= totalPages) idx = totalPages - 1;
    currentPage = idx;
    
    const p = pagesData[idx];
    
    // 更新图片
    document.getElementById('slideImage').src = 'slides_output/' + p.image;
    
    // 更新页码
    document.getElementById('pageInput').value = idx + 1;
    
    // 更新严重度标签
    const sevEl = document.getElementById('currentSeverity');
    sevEl.textContent = p.overall_severity;
    sevEl.className = 'severity-tag ' + p.overall_severity;
    
    // 更新统计
    const stats = p.stats;
    let statsHtml = '';
    const statItems = [
        ['PPTX形状数', stats.pptx_total_shapes || 0],
        ['PPTX文本形状', stats.pptx_text_shapes || 0],
        ['PPTX图片', stats.pptx_image_shapes || 0],
        ['PPTX组合', stats.pptx_group_shapes || 0],
        ['PPTX表格', stats.pptx_table_shapes || 0],
        ['PPTX递归文本项', stats.pptx_text_items_recursive || 0],
        ['转换文本块', stats.conv_text_blocks || 0],
        ['文本差异', (stats.pptx_text_items_recursive || 0) - (stats.conv_text_blocks || 0)],
    ];
    for (const [label, val] of statItems) {{
        const color = typeof val === 'number' && val < 0 ? 'color:#e74c3c' : (val > 0 && label.includes('差异') ? 'color:#f39c12' : '');
        statsHtml += `<div class="stat-item"><span style="${{color}}">${{val}}</span> ${{label}}</div>`;
    }}
    document.getElementById('pageStats').innerHTML = statsHtml;
    
    // 更新问题列表
    let issuesHtml = '';
    if (p.issues.length === 0) {{
        issuesHtml = '<div style="color:green;font-size:13px;">✅ 无问题</div>';
    }} else {{
        for (const issue of p.issues) {{
            let detail = '';
            if (issue.type === 'TEXT_LOSS') {{
                detail = `丢失 ${{issue.count}} 段文本:\\n` + (issue.details || []).join('\\n');
            }} else if (issue.type === 'TEXT_COUNT_MISMATCH') {{
                detail = `PPTX: ${{issue.pptx_count}} → 转换: ${{issue.conv_count}} (差${{issue.diff}})`;
            }} else if (issue.type === 'SPECIAL_FONTS') {{
                detail = `特殊字体: ${{(issue.fonts || []).join(', ')}}`;
            }} else {{
                detail = issue.details || `${{issue.type}} (${{issue.count || ''}})`;
            }}
            issuesHtml += `<div class="issue-item ${{issue.severity}}">
                <div class="issue-type">[${{issue.severity}}] ${{issue.type}}</div>
                <div class="issue-detail">${{detail}}</div>
            </div>`;
        }}
    }}
    document.getElementById('issuesList').innerHTML = issuesHtml;
    
    // 更新文本预览
    document.getElementById('pptxText').textContent = p.pptx_text_preview || '(无文本)';
    document.getElementById('convText').textContent = p.conv_text_preview || '(无文本)';
    
    // 更新文本叠加
    renderOverlay(p);
    
    // 更新页码列表高亮
    renderPageList();
}}

function renderOverlay(p) {{
    const container = document.getElementById('slideContainer');
    const img = document.getElementById('slideImage');
    const layer = document.getElementById('overlayLayer');
    layer.innerHTML = '';
    
    if (!overlayVisible || !p.text_overlays) {{
        document.getElementById('overlayCount').textContent = '';
        return;
    }}
    
    const imgW = img.naturalWidth || p.width;
    const imgH = img.naturalHeight || p.height;
    
    // 等图片加载后计算缩放
    const render = () => {{
        const displayW = img.clientWidth;
        const displayH = img.clientHeight;
        if (!displayW) return;
        
        const scaleX = displayW / imgW;
        const scaleY = displayH / imgH;
        
        let count = 0;
        for (const tb of p.text_overlays) {{
            const div = document.createElement('div');
            div.className = 'text-overlay';
            div.style.left = (tb.x * scaleX) + 'px';
            div.style.top = (tb.y * scaleY) + 'px';
            div.style.width = (tb.w * scaleX) + 'px';
            div.style.height = (tb.h * scaleY) + 'px';
            div.innerHTML = `<span class="tip">${{tb.text}}</span>`;
            layer.appendChild(div);
            count++;
        }}
        document.getElementById('overlayCount').textContent = `(${{count}} 个文本块)`;
    }};
    
    if (img.complete) render();
    else img.onload = render;
}}

function toggleOverlay() {{
    overlayVisible = document.getElementById('showOverlay').checked;
    renderOverlay(pagesData[currentPage]);
}}

function prevPage() {{ goToPage(currentPage - 1); }}
function nextPage() {{ goToPage(currentPage + 1); }}

// 键盘导航
document.addEventListener('keydown', (e) => {{
    if (e.key === 'ArrowLeft') prevPage();
    if (e.key === 'ArrowRight') nextPage();
}});

init();
</script>

</body>
</html>"""
    
    return html


def main():
    print(f"=== QOS1.0 差异比对 ===\n")
    
    # 加载数据
    print(f"[1/4] 加载基准数据...")
    with open(GROUNDTRUTH_PATH, 'r', encoding='utf-8') as f:
        gt_data = json.load(f)
    
    print(f"[2/4] 加载转换结果...")
    with open(CONVERSION_PATH, 'r', encoding='utf-8') as f:
        conv_data = json.load(f)
    
    # 逐页比对
    print(f"[3/4] 逐页比对 {gt_data['total_slides']} 页...")
    diff_pages = []
    
    for i in range(min(gt_data["total_slides"], conv_data["total_pages"])):
        gt_page = gt_data["pages"][i]
        conv_page = conv_data["pages"][i]
        
        result = compare_page(gt_page, conv_page)
        diff_pages.append(result)
        
        if i % 20 == 0:
            sev = result["overall_severity"]
            print(f"  第 {i+1} 页: {sev} (问题数: {len(result['issues'])})")
    
    # 保存差异报告
    diff_report = {
        "source_file": gt_data["source_file"],
        "total_pages": len(diff_pages),
        "summary": {
            "total_issues": sum(len(p["issues"]) for p in diff_pages),
            "high_issues": sum(p["severity_counts"].get("HIGH", 0) for p in diff_pages),
            "medium_issues": sum(p["severity_counts"].get("MEDIUM", 0) for p in diff_pages),
            "low_issues": sum(p["severity_counts"].get("LOW", 0) for p in diff_pages),
            "info_issues": sum(p["severity_counts"].get("INFO", 0) for p in diff_pages),
            "pages_with_high": sum(1 for p in diff_pages if p["severity_counts"].get("HIGH", 0) > 0),
            "pages_with_medium": sum(1 for p in diff_pages if p["severity_counts"].get("MEDIUM", 0) > 0),
            "pages_ok": sum(1 for p in diff_pages if p["overall_severity"] == "OK"),
        },
        "pages": diff_pages
    }
    
    with open(DIFF_REPORT_PATH, 'w', encoding='utf-8') as f:
        json.dump(diff_report, f, ensure_ascii=False, indent=1)
    
    print(f"\n[4/4] 生成HTML报告...")
    html_content = generate_html_report(gt_data, conv_data, diff_pages)
    
    with open(HTML_REPORT_PATH, 'w', encoding='utf-8') as f:
        f.write(html_content)
    
    # 输出统计
    s = diff_report["summary"]
    print(f"\n=== 比对完成 ===")
    print(f"  总页数: {diff_report['total_pages']}")
    print(f"  总问题数: {s['total_issues']}")
    print(f"    HIGH: {s['high_issues']}")
    print(f"    MEDIUM: {s['medium_issues']}")
    print(f"    LOW: {s['low_issues']}")
    print(f"    INFO: {s['info_issues']}")
    print(f"  严重问题页面: {s['pages_with_high']}")
    print(f"  中等问题页面: {s['pages_with_medium']}")
    print(f"  正常页面: {s['pages_ok']}")
    print(f"\n报告文件:")
    print(f"  JSON: {DIFF_REPORT_PATH}")
    print(f"  HTML: {HTML_REPORT_PATH}")
    print(f"  HTML大小: {os.path.getsize(HTML_REPORT_PATH)/1024:.1f} KB")


if __name__ == '__main__':
    main()