"""重建 theguangyun 超级管理员账号"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from app.core.database import SessionLocal
from app.models.user import User, UserRole
from app.core.security import get_password_hash

def main():
    db = SessionLocal()
    try:
        # 检查是否已存在
        existing = db.query(User).filter(User.username == "theguangyun").first()
        if existing:
            print(f"theguangyun 已存在 (id={existing.id}, role={existing.role})")
            # 确保是 super_admin
            if existing.role != UserRole.SUPER_ADMIN:
                existing.role = UserRole.SUPER_ADMIN
                print("已升级为 super_admin")
            # 确保是激活状态
            if not existing.is_active:
                existing.is_active = True
                print("已激活账号")
            # 重置密码
            existing.password_hash = get_password_hash("admin123")
            print("已重置密码为 admin123")
            db.commit()
            print("✅ theguangyun 账号已修复")
        else:
            # 需要找到系统管理部，超级管理员专属部门
            from app.models.department import Department
            dept = db.query(Department).filter(Department.name == '系统管理部').first()
            if not dept:
                dept = Department(name='系统管理部', code='SYS', admin_prefix='sys')
                db.add(dept)
                db.commit()
                db.refresh(dept)
                print(f"已创建系统管理部 (id={dept.id})")
            dept_id = dept.id
            
            user = User(
                username="theguangyun",
                password_hash=get_password_hash("admin123"),
                real_name="GuangyuLiu",
                email="theguangyun@jlqc.com",
                department_id=dept_id,
                role=UserRole.SUPER_ADMIN,
                is_active=True,
                is_muted=False
            )
            db.add(user)
            db.commit()
            db.refresh(user)
            print(f"✅ 已创建 theguangyun 超级管理员 (id={user.id}, dept={dept_id})")
            print("   密码: admin123")
    finally:
        db.close()

if __name__ == "__main__":
    main()