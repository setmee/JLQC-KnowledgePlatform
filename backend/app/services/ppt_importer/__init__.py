"""
PPT导入服务包 - 将PPTX文件转换为fabric.js JSON格式

主入口函数：pptx_to_fabric()
子模块：
- utils: 坐标转换、颜色解析、字体处理等通用工具
- text_parser: 文本框解析（含超链接）
- image_parser: 图片解析与保存
- table_parser: 表格解析
- ole_parser: OLE对象/嵌入式文件解析
"""
from ._main import pptx_to_fabric
__all__ = ['pptx_to_fabric']