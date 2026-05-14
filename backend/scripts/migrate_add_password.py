"""Add view_password and edit_password columns to documents table"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from sqlalchemy import create_engine, text
from app.config import settings

engine = create_engine(settings.DATABASE_URL)

with engine.connect() as conn:
    # Check if columns already exist
    result = conn.execute(text("SHOW COLUMNS FROM documents LIKE 'view_password'"))
    if result.fetchone():
        print("view_password column already exists, skipping")
    else:
        conn.execute(text("ALTER TABLE documents ADD COLUMN view_password VARCHAR(200) NULL"))
        print("Added view_password column")

    result = conn.execute(text("SHOW COLUMNS FROM documents LIKE 'edit_password'"))
    if result.fetchone():
        print("edit_password column already exists, skipping")
    else:
        conn.execute(text("ALTER TABLE documents ADD COLUMN edit_password VARCHAR(200) NULL"))
        print("Added edit_password column")

    conn.commit()
    print("Migration completed successfully!")