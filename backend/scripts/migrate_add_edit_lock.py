"""迁移脚本：添加编辑锁字段 + super_admin 角色"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import text
from app.models import engine


def migrate():
    with engine.connect() as conn:
        # 1. 添加编辑锁字段
        try:
            conn.execute(text("ALTER TABLE documents ADD COLUMN locked_by INTEGER NULL"))
            print("✅ 添加 documents.locked_by")
        except Exception as e:
            if 'Duplicate' in str(e) or 'duplicate' in str(e).lower():
                print("⏭️  locked_by 已存在，跳过")
            else:
                print(f"⚠️  locked_by: {e}")

        try:
            conn.execute(text("ALTER TABLE documents ADD COLUMN locked_at DATETIME NULL"))
            print("✅ 添加 documents.locked_at")
        except Exception as e:
            if 'Duplicate' in str(e) or 'duplicate' in str(e).lower():
                print("⏭️  locked_at 已存在，跳过")
            else:
                print(f"⚠️  locked_at: {e}")

        # 2. 添加外键约束
        try:
            conn.execute(text("""
                ALTER TABLE documents ADD CONSTRAINT fk_documents_locked_by
                FOREIGN KEY (locked_by) REFERENCES users(id)
            """))
            print("✅ 添加外键 fk_documents_locked_by")
        except Exception as e:
            if 'Duplicate' in str(e) or 'duplicate' in str(e).lower() or 'already exists' in str(e).lower():
                print("⏭️  外键已存在，跳过")
            else:
                print(f"⚠️  外键: {e}")

        # 3. 修改 role 枚举，添加 SUPER_ADMIN
        # MySQL 需要修改枚举类型；SQLAlchemy 存储枚举名（大写）
        try:
            conn.execute(text("""
                ALTER TABLE users MODIFY COLUMN role 
                ENUM('SUPER_ADMIN','ADMIN','USER') NOT NULL DEFAULT 'USER'
            """))
            print("✅ 更新 users.role 枚举（添加 SUPER_ADMIN）")
        except Exception as e:
            print(f"⚠️  role枚举: {e}")

        # 更新已有 admin 记录的枚举值为大写
        try:
            conn.execute(text("UPDATE users SET role='ADMIN' WHERE role='admin'"))
            conn.execute(text("UPDATE users SET role='USER' WHERE role='user'"))
            print("✅ 更新已有用户角色值为大写")
        except Exception as e:
            print(f"⚠️  更新角色值: {e}")

        conn.commit()
        print("\n🎉 迁移完成")


if __name__ == "__main__":
    migrate()