"""创建系统管理部并将 theguangyun 移入"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.database import SessionLocal
from app.models.department import Department
from app.models.user import User, UserRole

db = SessionLocal()

# Check if 系统管理部 already exists
dept = db.query(Department).filter(Department.name == '系统管理部').first()
if not dept:
    dept = Department(name='系统管理部', code='SYS', admin_prefix='sys')
    db.add(dept)
    db.commit()
    db.refresh(dept)
    print(f'Created department: id={dept.id}, name={dept.name}')
else:
    print(f'Department exists: id={dept.id}, name={dept.name}')

# Move theguangyun to 系统管理部
user = db.query(User).filter(User.username == 'theguangyun').first()
if user:
    old_dept_id = user.department_id
    user.department_id = dept.id
    db.commit()
    print(f'Moved theguangyun from dept_id={old_dept_id} to dept_id={dept.id}')
else:
    print('theguangyun user not found')

# Verify
user = db.query(User).filter(User.username == 'theguangyun').first()
print(f'Verify: theguangyun department_id={user.department_id}, role={user.role}')

db.close()