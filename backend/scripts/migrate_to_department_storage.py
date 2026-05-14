"""
按部门分类存储文件迁移脚本

将现有文件从统一目录迁移到按部门分类的目录结构

迁移规则（基于用户提供的信息）：
- 文档7,8,9,10,11 → 生产部 (SCdata)
- 文档12 → 质量部 (ZLdata)
- 所有图片 → 生产部 (SCdata)

目标结构：
backend/uploads/
├── SCdata/          # 生产部
│   ├── docs/       # JSON文档数据
│   ├── img/        # 图片文件
│   └── files/      # 原始上传文件
├── GYdata/          # 工艺部
├── ZLdata/          # 质量部
├── GCdata/          # 工程部
└── WLdata/          # 物流部
"""

import shutil
from pathlib import Path
import sys
import os

# 添加项目根目录到Python路径
sys.path.insert(0, str(Path(__file__).parent))

from app.models import get_db
from app.models.document import Document
from app.models.department import Department
from app.config import settings


def get_department_code_map(db):
    """获取部门ID到代码的映射"""
    departments = db.query(Department.id, Department.code).all()
    return {dept_id: code for dept_id, code in departments}


def get_document_department_map(db):
    """获取文档ID到部门ID的映射"""
    documents = db.query(Document.id, Document.department_id).all()
    return {doc_id: dept_id for doc_id, dept_id in documents}


def migrate_docs(department_code_map, document_department_map):
    """迁移文档JSON文件"""
    print("\n" + "="*60)
    print("开始迁移文档文件...")
    print("="*60)
    
    source_dir = Path(settings.UPLOAD_DIR) / "docs"
    if not source_dir.exists():
        print("✓ 源目录不存在，跳过文档迁移")
        return
    
    migrated_count = 0
    failed_count = 0
    
    for json_file in source_dir.glob("*.json"):
        try:
            doc_id = int(json_file.stem)
            
            # 获取部门ID
            if doc_id not in document_department_map:
                print(f"  ⚠ 文档 {doc_id} 不在数据库中，跳过")
                failed_count += 1
                continue
            
            dept_id = document_department_map[doc_id]
            
            # 获取部门代码
            if dept_id not in department_code_map:
                print(f"  ⚠ 文档 {doc_id} 的部门ID {dept_id} 不存在，跳过")
                failed_count += 1
                continue
            
            dept_code = department_code_map[dept_id]
            
            # 创建目标目录
            target_dir = Path(settings.UPLOAD_DIR) / f"{dept_code}data" / "docs"
            target_dir.mkdir(parents=True, exist_ok=True)
            
            # 移动文件
            target_file = target_dir / json_file.name
            shutil.move(str(json_file), str(target_file))
            
            print(f"  ✓ {json_file.name} → {dept_code}data/docs/{json_file.name}")
            migrated_count += 1
            
        except Exception as e:
            print(f"  ✗ 迁移 {json_file.name} 失败: {e}")
            failed_count += 1
    
    print(f"\n文档迁移完成: {migrated_count} 个成功, {failed_count} 个失败")
    
    # 如果源目录为空，删除它
    if source_dir.exists() and not any(source_dir.iterdir()):
        source_dir.rmdir()
        print("✓ 已删除空的源目录: docs/")


def migrate_images():
    """迁移图片文件（根据用户需求，所有图片归生产部）"""
    print("\n" + "="*60)
    print("开始迁移图片文件...")
    print("="*60)
    
    source_dir = Path(settings.UPLOAD_DIR) / "images"
    if not source_dir.exists():
        print("✓ 源目录不存在，跳过图片迁移")
        return
    
    migrated_count = 0
    failed_count = 0
    
    # 所有图片归生产部 (SC)
    target_dir = Path(settings.UPLOAD_DIR) / "SCdata" / "img"
    target_dir.mkdir(parents=True, exist_ok=True)
    
    for image_file in source_dir.iterdir():
        if image_file.is_file():
            try:
                target_file = target_dir / image_file.name
                shutil.move(str(image_file), str(target_file))
                
                print(f"  ✓ {image_file.name} → SCdata/img/{image_file.name}")
                migrated_count += 1
                
            except Exception as e:
                print(f"  ✗ 迁移 {image_file.name} 失败: {e}")
                failed_count += 1
    
    print(f"\n图片迁移完成: {migrated_count} 个成功, {failed_count} 个失败")
    
    # 如果源目录为空，删除它
    if source_dir.exists() and not any(source_dir.iterdir()):
        source_dir.rmdir()
        print("✓ 已删除空的源目录: images/")


def migrate_documents_files(department_code_map, document_department_map):
    """迁移上传的文档文件（PPT/PDF等）"""
    print("\n" + "="*60)
    print("开始迁移上传的文档文件...")
    print("="*60)
    
    source_dir = Path(settings.UPLOAD_DIR) / "documents"
    if not source_dir.exists():
        print("✓ 源目录不存在，跳过文档文件迁移")
        return
    
    # 首先获取所有文档的file_path
    db = next(get_db())
    file_mappings = {}
    
    try:
        documents = db.query(Document.id, Document.file_path).filter(
            Document.file_path.isnot(None)
        ).all()
        
        for doc_id, file_path in documents:
            if file_path:
                file_mappings[file_path] = doc_id
        
        if not file_mappings:
            print("✓ 没有找到需要迁移的文档文件")
            return
        
        migrated_count = 0
        failed_count = 0
        
        # 遍历源目录中的文件
        for file_item in source_dir.iterdir():
            if not file_item.is_file():
                continue
            
            try:
                # 尝试找到对应的文档
                relative_path = str(file_item.relative_to(settings.UPLOAD_DIR))
                
                if relative_path in file_mappings:
                    doc_id = file_mappings[relative_path]
                    
                    # 获取部门ID和代码
                    dept_id = document_department_map.get(doc_id)
                    if not dept_id or dept_id not in department_code_map:
                        print(f"  ⚠ 文档 {doc_id} 的部门信息无效，跳过")
                        failed_count += 1
                        continue
                    
                    dept_code = department_code_map[dept_id]
                    
                    # 创建目标目录
                    target_dir = Path(settings.UPLOAD_DIR) / f"{dept_code}data" / "files"
                    target_dir.mkdir(parents=True, exist_ok=True)
                    
                    # 移动文件
                    target_file = target_dir / file_item.name
                    shutil.move(str(file_item), str(target_file))
                    
                    # 更新数据库中的file_path
                    new_relative_path = str(target_file.relative_to(settings.UPLOAD_DIR))
                    document = db.query(Document).filter(Document.id == doc_id).first()
                    if document:
                        document.file_path = new_relative_path
                        db.commit()
                    
                    print(f"  ✓ {file_item.name} → {dept_code}data/files/{file_item.name} (文档ID: {doc_id})")
                    migrated_count += 1
                else:
                    print(f"  ⚠ {file_item.name} 未找到对应的文档记录，跳过")
                    failed_count += 1
                    
            except Exception as e:
                print(f"  ✗ 迁移 {file_item.name} 失败: {e}")
                failed_count += 1
        
        print(f"\n文档文件迁移完成: {migrated_count} 个成功, {failed_count} 个失败")
        
    finally:
        db.close()
    
    # 如果源目录为空，删除它
    if source_dir.exists() and not any(source_dir.iterdir()):
        source_dir.rmdir()
        print("✓ 已删除空的源目录: documents/")


def print_summary():
    """打印迁移摘要"""
    print("\n" + "="*60)
    print("迁移摘要")
    print("="*60)
    
    upload_dir = Path(settings.UPLOAD_DIR)
    
    print("\n新目录结构:")
    for dept_code in ["SC", "GY", "ZL", "GC", "WL"]:
        dept_dir = upload_dir / f"{dept_code}data"
        if dept_dir.exists():
            print(f"\n{dept_code}data/")
            for subdir in ["docs", "img", "files"]:
                subdir_path = dept_dir / subdir
                if subdir_path.exists():
                    file_count = len(list(subdir_path.iterdir()))
                    print(f"  └── {subdir}/ ({file_count} 个文件)")
                else:
                    print(f"  └── {subdir}/ (空)")
        else:
            print(f"\n{dept_code}data/ (不存在)")
    
    print("\n旧目录状态:")
    for old_dir in ["docs", "images", "documents"]:
        old_path = upload_dir / old_dir
        if old_path.exists():
            file_count = len(list(old_path.iterdir()))
            print(f"  {old_dir}/ ({file_count} 个文件 - 未迁移)")
        else:
            print(f"  {old_dir}/ (已删除)")


def main():
    """主函数"""
    print("="*60)
    print("按部门分类存储文件迁移脚本")
    print("="*60)
    
    # 获取数据库会话
    db = next(get_db())
    
    try:
        # 获取映射
        department_code_map = get_department_code_map(db)
        document_department_map = get_document_department_map(db)
        
        print("\n部门映射:")
        for dept_id, code in sorted(department_code_map.items()):
            print(f"  部门ID {dept_id} → {code}data")
        
        print(f"\n找到 {len(document_department_map)} 个文档")
        
        # 确认迁移
        print("\n⚠️  即将开始迁移，请确认:")
        response = input("是否继续? (yes/no): ")
        
        if response.lower() != "yes":
            print("已取消迁移")
            return
        
        # 执行迁移
        migrate_docs(department_code_map, document_department_map)
        migrate_images()
        migrate_documents_files(department_code_map, document_department_map)
        
        # 打印摘要
        print_summary()
        
        print("\n" + "="*60)
        print("迁移完成！")
        print("="*60)
        
    except Exception as e:
        print(f"\n✗ 迁移过程中发生错误: {e}")
        import traceback
        traceback.print_exc()
    finally:
        db.close()


if __name__ == "__main__":
    main()