"""
统一迁移脚本 — 一次性修复所有已知问题
运行方式: cd backend && python -m migrate_unified
"""
import sys
import os

# 确保能导入 app 模块
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.models import engine, SessionLocal
from sqlalchemy import text, inspect


def run_migration():
    """执行所有迁移"""
    session = SessionLocal()
    try:
        inspector = inspect(engine)
        
        print("=" * 60)
        print("开始统一迁移...")
        print("=" * 60)
        
        # 1. 修复 user 表 role 枚举（MySQL）
        if 'mysql' in str(engine.url):
            print("\n[1/5] 修复 user.role 枚举类型...")
            try:
                session.execute(text("ALTER TABLE user MODIFY COLUMN role ENUM('super_admin','admin','user') NOT NULL DEFAULT 'user'"))
                session.commit()
                print("  ✅ user.role 枚举已更新")
            except Exception as e:
                session.rollback()
                if 'Duplicate' in str(e) or 'same' in str(e).lower():
                    print("  ⏭️  枚举已是最新，跳过")
                else:
                    print(f"  ⚠️  跳过: {e}")
        else:
            print("\n[1/5] 非 MySQL 数据库，跳过枚举修复")
        
        # 2. 修复 document 表 status 枚举
        if 'mysql' in str(engine.url):
            print("\n[2/5] 修复 document.status 枚举类型...")
            try:
                session.execute(text("ALTER TABLE document MODIFY COLUMN status ENUM('draft','published','archived') NOT NULL DEFAULT 'draft'"))
                session.commit()
                print("  ✅ document.status 枚举已更新")
            except Exception as e:
                session.rollback()
                if 'Duplicate' in str(e) or 'same' in str(e).lower():
                    print("  ⏭️  枚举已是最新，跳过")
                else:
                    print(f"  ⚠️  跳过: {e}")
        else:
            print("\n[2/5] 非 MySQL 数据库，跳过枚举修复")
        
        # 3. 检查并创建 department 表
        print("\n[3/5] 检查 department 表...")
        if 'department' not in inspector.get_table_names():
            session.execute(text("""
                CREATE TABLE department (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    name VARCHAR(100) NOT NULL UNIQUE,
                    code VARCHAR(50) NOT NULL UNIQUE,
                    description VARCHAR(500),
                    created_by INT,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                    FOREIGN KEY (created_by) REFERENCES user(id) ON DELETE SET NULL
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
            """))
            session.commit()
            print("  ✅ department 表已创建")
        else:
            print("  ⏭️  department 表已存在")
        
        # 4. 检查并创建 operation_log 表
        print("\n[4/5] 检查 operation_log 表...")
        if 'operation_log' not in inspector.get_table_names():
            session.execute(text("""
                CREATE TABLE operation_log (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    user_id INT NOT NULL,
                    action VARCHAR(50) NOT NULL,
                    target_type VARCHAR(50),
                    target_id INT,
                    detail TEXT,
                    ip_address VARCHAR(50),
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (user_id) REFERENCES user(id) ON DELETE CASCADE,
                    INDEX idx_user_id (user_id),
                    INDEX idx_action (action),
                    INDEX idx_created_at (created_at)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
            """))
            session.commit()
            print("  ✅ operation_log 表已创建")
        else:
            print("  ⏭️  operation_log 表已存在")
        
        # 5. 确保 user 表有 department_id 外键
        print("\n[5/5] 检查 user.department_id 列...")
        columns = [c['name'] for c in inspector.get_columns('user')]
        if 'department_id' not in columns:
            session.execute(text("""
                ALTER TABLE user ADD COLUMN department_id INT,
                ADD FOREIGN KEY (department_id) REFERENCES department(id) ON DELETE SET NULL
            """))
            session.commit()
            print("  ✅ user.department_id 已添加")
        else:
            print("  ⏭️  user.department_id 已存在")
        
        print("\n" + "=" * 60)
        print("✅ 统一迁移完成！")
        print("=" * 60)
        
    except Exception as e:
        session.rollback()
        print(f"\n❌ 迁移失败: {e}")
        import traceback
        traceback.print_exc()
    finally:
        session.close()


if __name__ == "__main__":
    run_migration()