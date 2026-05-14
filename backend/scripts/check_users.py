import sys
sys.path.insert(0, '.')
from app.core.database import SessionLocal
from app.models.user import User

db = SessionLocal()
try:
    u = db.query(User).filter(User.username == 'TheGuangyun').first()
    if u:
        print(f'TheGuangyun: id={u.id}, role={u.role}, active={u.is_active}')
    else:
        print('TheGuangyun: NOT FOUND')
    
    print('\nAll users:')
    for x in db.query(User).all():
        print(f'  {x.id}: {x.username} role={x.role} active={x.is_active}')
finally:
    db.close()