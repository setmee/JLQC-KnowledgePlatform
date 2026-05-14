import sys
sys.path.insert(0, '.')
from app.core.database import SessionLocal
from app.models.user import User, UserRole
from app.core.security import get_password_hash
from app.models.department import Department

db = SessionLocal()
try:
    # Check if already exists
    u = db.query(User).filter(User.username == 'TheGuangyun').first()
    if u:
        print(f'TheGuangyun already exists: id={u.id}, role={u.role}')
        # Fix role if needed
        if u.role != UserRole.SUPER_ADMIN:
            u.role = UserRole.SUPER_ADMIN
            u.is_active = True
            db.commit()
            print(f'Fixed: role set to super_admin')
        else:
            print('Already super_admin, no changes needed')
    else:
        # 超级管理员归属系统管理部
        dept = db.query(Department).filter(Department.name == '系统管理部').first()
        if not dept:
            dept = Department(name='系统管理部', code='SYS', admin_prefix='sys')
            db.add(dept)
            db.commit()
            db.refresh(dept)
            print(f'已创建系统管理部 (id={dept.id})')
        print(f'Using department: {dept.id} - {dept.name}')
        
        # Create super admin
        user = User(
            username='TheGuangyun',
            password_hash=get_password_hash('admin123'),
            real_name='刘光宇',
            email='guangyu@jlqc.com',
            role=UserRole.SUPER_ADMIN,
            department_id=dept.id,
            is_active=True,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        print(f'✅ Created TheGuangyun: id={user.id}, role={user.role}, active={user.is_active}')
    
    # List all users
    print('\nAll users:')
    for x in db.query(User).all():
        print(f'  {x.id}: {x.username} role={x.role} active={x.is_active}')
finally:
    db.close()