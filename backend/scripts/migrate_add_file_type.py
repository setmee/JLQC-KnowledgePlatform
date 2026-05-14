"""
迁移脚本：为 documents 表添加 file_type 字段，并回填现有数据
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.models import engine, SessionLocal
from sqlalchemy import text, inspect

def migrate():
    with engine.connect() as conn:
        # 检查 file_type 列是否已存在
        inspector = inspect(engine)
        columns = [col['name'] for col in inspector.get_columns('documents')]
        
        if 'file_type' not in columns:
            print("[迁移] 添加 file_type 列到 documents 表...")
            conn.execute(text("""
                ALTER TABLE documents 
                ADD COLUMN file_type VARCHAR(20) DEFAULT 'slide' COMMENT '文件类型: word/cell/slide'
            """))
            conn.commit()
            print("[迁移] file_type 列添加成功")
        else:
            print("[迁移] file_type 列已存在，跳过")

    # 回填现有数据：从 content JSON 中读取 file_type
    db = SessionLocal()
    try:
        rows = db.execute(text(
            "SELECT id, content FROM documents WHERE file_type IS NULL OR file_type = 'slide'"
        )).fetchall()
        
        updated = 0
        for row in rows:
            doc_id = row[0]
            content = row[1]
            
            if content and isinstance(content, dict):
                ft = content.get('file_type')
                if ft and ft in ('word', 'cell', 'slide'):
                    db.execute(
                        text("UPDATE documents SET file_type = :ft WHERE id = :id"),
                        {"ft": ft, "id": doc_id}
                    )
                    updated += 1
                    print(f"  文档 {doc_id}: file_type -> {ft}")
        
        db.commit()
        print(f"[迁移] 回填完成，更新了 {updated} 条记录")
    finally:
        db.close()

if __name__ == "__main__":
    migrate()