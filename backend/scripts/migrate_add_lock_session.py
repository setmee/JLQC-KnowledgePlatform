"""迁移脚本：为 documents 表添加 locked_session 字段"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import text
from app.models import engine


def migrate():
    with engine.connect() as conn:
        try:
            conn.execute(text("""
                ALTER TABLE documents ADD COLUMN locked_session VARCHAR(64) DEFAULT NULL 
                COMMENT '编辑锁会话ID（区分同一用户不同标签页）'
            """))
            conn.commit()
            print("✅ locked_session 字段已添加到 documents 表")
        except Exception as e:
            if 'Duplicate' in str(e) or 'duplicate' in str(e):
                print("⚠️  locked_session 字段已存在，跳过")
            else:
                print(f"❌ 迁移失败: {e}")


if __name__ == "__main__":
    migrate()