"""
数据库迁移：添加 password_set_by 和 password_set_at 字段
并修改 email 字段为 NOT NULL
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.models import engine
from sqlalchemy import text, inspect

def migrate():
    with engine.connect() as conn:
        # 检查并添加 password_set_by
        result = conn.execute(text("SHOW COLUMNS FROM documents LIKE 'password_set_by'"))
        if not result.fetchone():
            conn.execute(text("ALTER TABLE documents ADD COLUMN password_set_by INT NULL"))
            conn.execute(text("ALTER TABLE documents ADD CONSTRAINT fk_documents_password_set_by FOREIGN KEY (password_set_by) REFERENCES users(id)"))
            print("Added password_set_by column")
        else:
            print("password_set_by column already exists")

        # 检查并添加 password_set_at
        result = conn.execute(text("SHOW COLUMNS FROM documents LIKE 'password_set_at'"))
        if not result.fetchone():
            conn.execute(text("ALTER TABLE documents ADD COLUMN password_set_at DATETIME NULL"))
            print("Added password_set_at column")
        else:
            print("password_set_at column already exists")

        # 修改 email 字段为 NOT NULL (带默认值)
        result = conn.execute(text("SHOW COLUMNS FROM users LIKE 'email'"))
        row = result.fetchone()
        if row and row[2] == 'YES':  # Nullabel = YES
            conn.execute(text("UPDATE users SET email = '' WHERE email IS NULL"))
            conn.execute(text("ALTER TABLE users MODIFY COLUMN email VARCHAR(100) NOT NULL DEFAULT ''"))
            print("Modified email column to NOT NULL")
        else:
            print("email column already NOT NULL")

        conn.commit()
        print("\nMigration completed successfully!")

if __name__ == "__main__":
    migrate()