"""数据迁移脚本：将数据库中的document content迁移到文件系统

使用方法：
    cd backend
    python migrate_content.py
"""

import sys
import os
import json
from pathlib import Path

# 确保能导入app模块
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from sqlalchemy import create_engine, text
from app.config import settings
from app.services.content_storage import save_content, get_docs_dir


def migrate():
    """执行迁移"""
    engine = create_engine(settings.DATABASE_URL)
    
    # 确保docs目录存在
    docs_dir = get_docs_dir()
    print(f"📁 内容文件目录: {docs_dir}")
    
    with engine.connect() as conn:
        # 查询所有有content的文档
        result = conn.execute(text("SELECT id, content FROM documents WHERE content IS NOT NULL"))
        rows = result.fetchall()
        
        if not rows:
            print("✅ 没有需要迁移的文档，跳过")
            return
        
        print(f"📋 找到 {len(rows)} 个文档需要迁移")
        
        migrated = 0
        skipped = 0
        
        for row in rows:
            doc_id = row[0]
            content = row[1]
            
            if content is None:
                skipped += 1
                continue
            
            # 写入文件系统
            save_content(doc_id, content)
            
            # 清空数据库中的content字段
            conn.execute(
                text("UPDATE documents SET content = NULL WHERE id = :id"),
                {"id": doc_id}
            )
            
            migrated += 1
            content_size = len(json.dumps(content, ensure_ascii=False))
            print(f"  ✓ 文档 #{doc_id} 迁移完成 ({content_size:,} 字符)")
        
        conn.commit()
    
    print(f"\n🎉 迁移完成！成功: {migrated}, 跳过: {skipped}")


if __name__ == "__main__":
    migrate()