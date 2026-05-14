"""修复脚本：将 users.role ENUM 值回滚为小写，修复登录 500 错误"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import text
from app.models import engine


def fix():
    with engine.connect() as conn:
        # 1. 先把数据改回小写
        try:
            conn.execute(text("UPDATE users SET role='super_admin' WHERE role='SUPER_ADMIN'"))
            conn.execute(text("UPDATE users SET role='admin' WHERE role='ADMIN'"))
            conn.execute(text("UPDATE users SET role='user' WHERE role='USER'"))
            print("✅ 数据回滚为小写值")
        except Exception as e:
            print(f"⚠️  数据回滚: {e}")

        # 2. 修改 ENUM 定义为小写
        try:
            conn.execute(text("""
                ALTER TABLE users MODIFY COLUMN role 
                ENUM('super_admin','admin','user') NOT NULL DEFAULT 'user'
            """))
            print("✅ ENUM 定义改为小写")
        except Exception as e:
            print(f"⚠️  ENUM修改: {e}")

        conn.commit()
        print("\n🎉 修复完成，请重启后端服务")


if __name__ == "__main__":
    fix()