"""
PPT导入 - OLE对象/嵌入式文件解析模块
从PPTX中提取嵌入文件、解析超链接关系、转换OLE对象
"""
import io
import uuid
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

from .utils import NS, _ppt_to_fabric_coords, _create_file_link_object

try:
    import olefile as _olefile
except ImportError:
    _olefile = None


def _extract_ole_native_content(file_data: bytes):
    """从OLE复合文档中提取原始文件内容
    
    OLE复合文档(d0cf11e0)包装了原始文件，如PDF。
    通过读取\x01Ole10Native流提取实际文件内容。
    
    Returns:
        tuple: (extracted_data, detected_ext, original_filename) 或 None
    """
    if _olefile is None:
        return None
    
    try:
        import io as _io
        ole = _olefile.OleFileIO(_io.BytesIO(file_data))
        
        # 尝试读取 Ole10Native 流
        for stream_name in ole.listdir():
            sname = stream_name[0] if isinstance(stream_name, (list, tuple)) else stream_name
            if 'Ole10Native' in sname or 'ole10native' in sname.lower():
                native_data = ole.openstream(stream_name).read()
                ole.close()
                
                # 解析OLE10Native头部提取原始文件名
                ole_filename = None
                try:
                    header_start = 6
                    first_null = native_data.find(b'\x00', header_start)
                    if first_null > header_start:
                        raw_name = native_data[header_start:first_null]
                        for enc in ['gbk', 'utf-8', 'latin-1']:
                            try:
                                decoded = raw_name.decode(enc)
                                if decoded and len(decoded) > 2:
                                    ole_filename = decoded
                                    break
                            except Exception:
                                continue
                except Exception:
                    pass
                
                # 在原始数据中搜索已知文件类型的签名
                # PDF: %PDF-
                pdf_idx = native_data.find(b'%PDF-')
                if pdf_idx >= 0:
                    # 找到PDF结束标记
                    eof_idx = native_data.rfind(b'%%EOF')
                    if eof_idx > pdf_idx:
                        return native_data[pdf_idx:eof_idx + 5], '.pdf', ole_filename
                    return native_data[pdf_idx:], '.pdf', ole_filename
                
                # ZIP-based formats
                zip_idx = native_data.find(b'PK\x03\x04')
                if zip_idx >= 0:
                    try:
                        with zipfile.ZipFile(_io.BytesIO(native_data[zip_idx:])) as zf:
                            if '[Content_Types].xml' in zf.namelist():
                                ct = zf.read('[Content_Types].xml').decode('utf-8', errors='ignore')
                                if 'wordprocessingml' in ct: return native_data[zip_idx:], '.docx', ole_filename
                                if 'spreadsheetml' in ct: return native_data[zip_idx:], '.xlsx', ole_filename
                                if 'presentationml' in ct: return native_data[zip_idx:], '.pptx', ole_filename
                    except Exception:
                        pass
                    return native_data[zip_idx:], '.bin', ole_filename
                
                # 未识别的内容，返回原始数据
                return native_data, '.bin', ole_filename
        
        ole.close()
    except Exception as e:
        print(f"[PPTX导入] OLE内容提取失败: {e}")
    
    return None


def _detect_file_type(file_data: bytes, original_name: str) -> str:
    """通过魔术字节检测文件实际类型"""
    # 先检查已知扩展名
    lower_name = original_name.lower()
    for known_ext in ['.pdf', '.docx', '.xlsx', '.pptx', '.doc', '.xls', '.ppt']:
        if lower_name.endswith(known_ext):
            return known_ext
    
    # 通过魔术字节检测
    if len(file_data) >= 5:
        if file_data[:5] == b'%PDF-':
            return '.pdf'
        if file_data[:4] == b'PK\x03\x04':
            try:
                import io, zipfile
                with zipfile.ZipFile(io.BytesIO(file_data)) as zf:
                    if '[Content_Types].xml' in zf.namelist():
                        ct = zf.read('[Content_Types].xml').decode('utf-8', errors='ignore')
                        if 'wordprocessingml' in ct: return '.docx'
                        if 'spreadsheetml' in ct: return '.xlsx'
                        if 'presentationml' in ct: return '.pptx'
            except Exception:
                pass
            return '.bin'
        if file_data[:4] == b'\xd0\xcf\x11\xe0':
            return '.ole'  # OLE复合文档，需要进一步提取
        if file_data[:4] == b'\x89PNG':
            return '.png'
        if file_data[:3] == b'\xff\xd8\xff':
            return '.jpg'
    return Path(original_name).suffix or '.bin'


def _extract_embedded_files(pptx_path: str, files_dir: Path, department_code: str = None) -> dict:
    """从PPTX中提取嵌入的文件（OLE对象等）
    
    Args:
        pptx_path: PPTX文件路径
        files_dir: 文件保存目录
        department_code: 部门代码
        
    Returns:
        dict: {embeddings_file_name: saved_url} 映射
    """
    embedded = {}
    
    try:
        with zipfile.ZipFile(pptx_path, 'r') as zf:
            # 查找 ppt/embeddings/ 下的所有文件
            for name in zf.namelist():
                if name.startswith('ppt/embeddings/'):
                    # 提取文件名
                    original_name = name.split('/')[-1]
                    
                    # 读取文件内容
                    file_data = zf.read(name)
                    
                    # 通过魔术字节检测实际文件类型
                    ext = _detect_file_type(file_data, original_name)
                    
                    # 如果是OLE复合文档，尝试提取内部实际文件内容
                    save_data = file_data
                    if ext == '.ole':
                        ole_result = _extract_ole_native_content(file_data)
                        if ole_result:
                            save_data, ext, ole_original_name = ole_result
                            print(f"[PPTX导入] OLE内容提取成功: {original_name} -> {ext} ({len(save_data)} bytes)")
                    
                    # OLE header original filename override
                    if ole_original_name:
                        original_name = ole_original_name
                    save_name = f'{uuid.uuid4()}{ext}'
                    save_path = files_dir / save_name
                    
                    with open(save_path, 'wb') as f:
                        f.write(save_data)
                    
                    # 构建访问URL
                    if department_code:
                        url = f'/uploads/{department_code}data/files/{save_name}'
                    else:
                        url = f'/uploads/files/{save_name}'
                    
                    embedded[name] = {
                        'url': url,
                        'original_name': original_name,
                        'filename': save_name,
                        'ext': ext
                    }
                    
                    print(f"[PPTX导入] 提取嵌入文件: {original_name} → {url} ({len(file_data)} bytes)")
    
    except Exception as e:
        print(f"[PPTX导入] 提取嵌入文件失败: {e}")
    
    return embedded


def _parse_slide_hyperlinks(pptx_path: str) -> dict:
    """解析PPTX中每张幻灯片的超链接关系
    
    Args:
        pptx_path: PPTX文件路径
        
    Returns:
        dict: {slide_index: {rId: target_url_or_path}}
    """
    result = {}
    
    try:
        with zipfile.ZipFile(pptx_path, 'r') as zf:
            # 查找所有幻灯片的 .rels 文件
            for name in zf.namelist():
                # 匹配 ppt/slides/_rels/slideN.xml.rels
                if name.startswith('ppt/slides/_rels/') and name.endswith('.xml.rels'):
                    # 提取幻灯片编号
                    try:
                        slide_num_str = name.split('slide')[-1].split('.')[0]
                        slide_idx = int(slide_num_str) - 1  # 0-based index
                    except (ValueError, IndexError):
                        continue
                    
                    rels = {}
                    try:
                        rels_xml = zf.read(name)
                        root = ET.fromstring(rels_xml)
                        
                        for rel in root:
                            rel_id = rel.get('Id', '')
                            rel_type = rel.get('Type', '')
                            target = rel.get('Target', '')
                            
                            # 只关注超链接关系
                            if 'hyperlink' in rel_type.lower():
                                rels[rel_id] = target
                            # 也关注OLE对象关系（嵌入文件）
                            elif 'oleobject' in rel_type.lower():
                                rels[rel_id] = target
                        
                        if rels:
                            result[slide_idx] = rels
                    except Exception as e:
                        print(f"[PPTX导入] 解析关系文件失败 {name}: {e}")
    
    except Exception as e:
        print(f"[PPTX导入] 解析幻灯片超链接失败: {e}")
    
    return result


def _convert_ole_object(shape, slide_hlinks: dict = None, embedded_files: dict = None,
                        slide_w: float = None, slide_h: float = None):
    """转换嵌入的OLE对象（如嵌入文件）为fabric.js文件链接对象
    
    OLE对象（shape_type=7）通常是嵌入的文件（如PDF、Excel等），
    通过解析形状的XML获取关联的rId，再匹配已提取的嵌入文件。
    
    Args:
        shape: python-pptx形状对象
        slide_hlinks: 当前幻灯片的超链接映射 {rId: target}
        embedded_files: 嵌入文件映射 {path: {url, ...}}
        slide_w: 实际幻灯片宽度（英寸）
        slide_h: 实际幻灯片高度（英寸）
    """
    if slide_hlinks is None:
        slide_hlinks = {}
    if embedded_files is None:
        embedded_files = {}
    
    left = shape.left.inches
    top = shape.top.inches
    width = shape.width.inches
    height = shape.height.inches
    
    kwargs = {}
    if slide_w is not None:
        kwargs['slide_w'] = slide_w
    if slide_h is not None:
        kwargs['slide_h'] = slide_h
    x, y, w, h = _ppt_to_fabric_coords(left, top, width, height, **kwargs)
    
    # 尝试从形状XML中获取关联的嵌入文件rId
    file_url = None
    display_name = shape.name if hasattr(shape, 'name') else 'embedded_file'
    
    try:
        shape_elem = shape._element
        r_ns = NS["r"]
        
        # 查找 oleObj 元素（注意：标签名是 oleObj 而非 oleObject）
        # XML结构: graphicFrame > graphic > graphicData > AlternateContent > (Choice|Fallback) > oleObj
        for elem in shape_elem.iter():
            tag = elem.tag.split('}')[-1] if '}' in elem.tag else elem.tag
            if tag == 'oleObj':
                # 获取 r:id 属性
                r_id = elem.get(f'{{{r_ns}}}id', '')
                # 也尝试 r:id（无命名空间）——某些PPTX可能不带命名空间前缀
                if not r_id:
                    r_id = elem.get('r:id', '')
                print(f"[PPTX导入] 找到oleObj元素, r:id={r_id}")
                if r_id and r_id in slide_hlinks:
                    target = slide_hlinks[r_id]
                    print(f"[PPTX导入] oleObj rId={r_id} → target={target}")
                    # 匹配已提取的嵌入文件
                    for ef_path, ef_info in embedded_files.items():
                        if target.endswith(ef_path.split('/')[-1]):
                            file_url = ef_info['url']
                            display_name = ef_info.get('original_name', display_name)
                            break
                    if not file_url:
                        # 标准化路径尝试
                        embed_path = target.replace('../', 'ppt/')
                        if embed_path in embedded_files:
                            file_url = embedded_files[embed_path]['url']
                            display_name = embedded_files[embed_path].get('original_name', display_name)
                break  # 只处理第一个 oleObj
    
    except Exception as e:
        print(f"[PPTX导入] 解析OLE对象XML失败: {e}")
        import traceback
        traceback.print_exc()
    
    if not file_url:
        print(f"[PPTX导入] OLE对象未找到关联嵌入文件: {display_name}")
        return None
    
    print(f"[PPTX导入] 找到OLE嵌入文件: {display_name} → {file_url}")
    
    # 创建文件链接图标对象
    return _create_file_link_object(x, y, file_url, display_name, display_name)
