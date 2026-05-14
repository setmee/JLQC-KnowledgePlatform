"""修复 documents.status ENUM 为小写"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import text
from app.models import engine


def fix():
    with engine.connect() as conn:
        try:
            conn.execute(text("""
                ALTER TABLE documents MODIFY COLUMN status 
                ENUM('draft','published') NOT NULL DEFAULT 'draft'
            """))
            print("✅ documents.status ENUM 定义改为小写")
        except Exception as e:
            print(f"⚠️  ENUM修改: {e}")
        
        conn.commit()
        print("🎉 修复完成")


if __name__ == "__main__":
    fix()