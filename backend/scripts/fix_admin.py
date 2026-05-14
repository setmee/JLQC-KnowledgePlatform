"""修复被删除的超级管理员账号"""
import sys
sys.path.insert(0, '.')

from app.models import SessionLocal
from app.models.user import User, UserRole
from app.models.department import Department
from app.core.security import get_password_hash

db = SessionLocal()

# 检查是否已存在
user = db.query(User).filter(User.username == 'TheGuangyun').first()
if user:
    print(f"✅ TheGuangyun 已存在: id={user.id}, role={user.role}, role_type={type(user.role)}")
    # 确保是 super_admin
    role_str = user.role.value if hasattr(user.role, 'value') else str(user.role)
    print(f"   role_str={role_str}")
    if role_str != "super_admin":
        user.role = UserRole.SUPER_ADMIN
        db.commit()
        print("   ✅ 已修复角色为 super_admin")
else:
    print("❌ TheGuangyun 不存在，正在创建...")
    # 获取第一个部门
    dept = db.query(Department).first()
    if not dept:
        print("❌ 没有部门，无法创建用户")
        sys.exit(1)
    
    new_user = User(
        username="TheGuangyun",
        password_hash=get_password_hash("admin123"),
        real_name="超级管理员",
        email="admin@jlqc.com",
        role=UserRole.SUPER_ADMIN,
        department_id=dept.id,
        is_active=True,
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    print(f"✅ 已创建 TheGuangyun: id={new_user.id}, role={new_user.role}")

# 列出所有用户
print("\n当前所有用户:")
for u in db.query(User).all():
    rs = u.role.value if hasattr(u.role, 'value') else str(u.role)
    print(f"  id={u.id}, username={u.username}, role={rs}, active={u.is_active}")

db.close()