"""
PPT导出服务包 - 将fabric.js画布内容导出为PPTX文件

主入口函数：fabric_to_pptx()
子模块：
- utils: 坐标转换、颜色解析、样式设置等通用工具
- text_handler: 文本框导出及样式处理（含v5格式转换）
- image_handler: 图片导出及路径解析（含多部门回退）
- table_handler: 表格导出（line坐标分析+单元格映射）
- pdf_handler: PDF/文件链接导出
"""
from ._main import fabric_to_pptx
__all__ = ['fabric_to_pptx']
