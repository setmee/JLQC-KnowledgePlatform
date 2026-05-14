"""
数据库初始化脚本
- 创建数据库
- 创建所有表
- 初始化部门和管理员数据
"""
import sys
import os

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session
from app.config import settings
from app.models import Base
from app.models.department import Department
from app.models.user import User
from app.core.security import get_password_hash


# 部门配置
DEPARTMENTS = [
    {"name": "生产部", "code": "SC", "admin_prefix": "SC", "admin_username": "SC_admin"},
    {"name": "工艺部", "code": "GY", "admin_prefix": "GY", "admin_username": "GY_admin"},
    {"name": "质量部", "code": "ZL", "admin_prefix": "ZL", "admin_username": "ZL_admin"},
    {"name": "工程部", "code": "GC", "admin_prefix": "GC", "admin_username": "GC_admin"},
    {"name": "物流部", "code": "WL", "admin_prefix": "WL", "admin_username": "WL_admin"},
]

ADMIN_DEFAULT_PASSWORD = "admin123456"


def create_database():
    """创建数据库（如果不存在）"""
    # 连接MySQL服务器（不指定数据库）
    base_url = settings.DATABASE_URL.rsplit("/", 1)[0]
    engine = create_engine(base_url, isolation_level="AUTOCOMMIT")
    
    db_name = settings.DATABASE_URL.rsplit("/", 1)[1].split("?")[0]
    
    with engine.connect() as conn:
        # 检查数据库是否存在
        result = conn.execute(text(f"SHOW DATABASES LIKE '{db_name}'"))
        exists = result.fetchone()
        
        if exists:
            conn.execute(text(f"DROP DATABASE `{db_name}`"))
            print(f"🗑️  已删除旧数据库 '{db_name}'")
        
        conn.execute(text(f"CREATE DATABASE `{db_name}` DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"))
        print(f"✅ 数据库 '{db_name}' 创建成功")
    
    engine.dispose()


def create_tables():
    """创建所有表"""
    engine = create_engine(settings.DATABASE_URL)
    
    # 导入所有模型以确保它们被注册
    from app.models import department, user, document, comment, operation_log, linked_file
    
    Base.metadata.create_all(bind=engine)
    print("✅ 所有数据表创建成功")
    
    engine.dispose()


def seed_data():
    """初始化部门和管理员数据"""
    engine = create_engine(settings.DATABASE_URL)
    session = Session(bind=engine)
    
    try:
        # 检查是否已有部门数据
        existing_depts = session.query(Department).count()
        if existing_depts > 0:
            print("ℹ️  部门数据已存在，跳过初始化")
            return
        
        # 创建部门和管理员
        for dept_info in DEPARTMENTS:
            # 创建部门
            department = Department(
                name=dept_info["name"],
                code=dept_info["code"],
                admin_prefix=dept_info["admin_prefix"]
            )
            session.add(department)
            session.flush()  # 获取department.id
            
            # 创建部门管理员
            admin_user = User(
                username=dept_info["admin_username"],
                password_hash=get_password_hash(ADMIN_DEFAULT_PASSWORD),
                real_name=f"{dept_info['name']}管理员",
                role="admin",
                department_id=department.id,
                is_active=True,
                is_muted=False
            )
            session.add(admin_user)
            
            print(f"  ✅ 创建部门: {dept_info['name']}，管理员: {dept_info['admin_username']}")
        
        session.commit()
        print(f"\n✅ 初始化完成！共创建 {len(DEPARTMENTS)} 个部门和管理员账号")
        print(f"📋 管理员默认密码: {ADMIN_DEFAULT_PASSWORD}")
        print("\n管理员账号列表:")
        for dept_info in DEPARTMENTS:
            print(f"  - {dept_info['admin_username']} ({dept_info['name']})")
        
    except Exception as e:
        session.rollback()
        print(f"❌ 初始化数据失败: {e}")
        raise
    finally:
        session.close()
        engine.dispose()


def main():
    print("=" * 50)
    print("🚀 开始初始化数据库...")
    print("=" * 50)
    
    # 1. 创建数据库
    print("\n📦 步骤1: 创建数据库")
    create_database()
    
    # 2. 创建表
    print("\n📦 步骤2: 创建数据表")
    create_tables()
    
    # 3. 初始化数据
    print("\n📦 步骤3: 初始化部门和管理员数据")
    seed_data()
    
    print("\n" + "=" * 50)
    print("🎉 数据库初始化完成！")
    print("=" * 50)


if __name__ == "__main__":
    main()