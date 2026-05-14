"""
注入超级管理员账户到数据库
用法: cd backend && python -m app.inject_superadmin
此脚本只能手动运行，不能通过前端触发
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.models import engine, get_db
from app.models.user import User, UserRole
from app.core.security import get_password_hash
from sqlalchemy.orm import Session


def inject_superadmin():
    """注入超级管理员账户"""
    db: Session = next(get_db())
    try:
        # 检查是否已存在
        existing = db.query(User).filter(User.username == "TheGuangyun").first()
        if existing:
            # 更新角色为 super_admin
            existing.role = UserRole.SUPER_ADMIN
            existing.password_hash = get_password_hash("LGY@lgy1109")
            db.commit()
            print(f"✅ 已更新用户 {existing.username} 为超级管理员")
            return

        # 获取第一个部门ID
        from app.models.department import Department
        dept = db.query(Department).first()
        if not dept:
            print("❌ 没有找到任何部门，请先初始化数据库")
            return

        user = User(
            username="TheGuangyun",
            password_hash=get_password_hash("LGY@lgy1109"),
            real_name="超级管理员",
            email="superadmin@example.com",
            role=UserRole.SUPER_ADMIN,
            department_id=dept.id,
            is_active=True,
        )
        db.add(user)
        db.commit()
        print(f"✅ 超级管理员账户创建成功 (id={user.id}, dept={dept.name})")
    except Exception as e:
        db.rollback()
        print(f"❌ 创建失败: {e}")
    finally:
        db.close()


if __name__ == "__main__":
    inject_superadmin()