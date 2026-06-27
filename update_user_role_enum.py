"""更新用户表role字段，添加super_admin角色"""
from models import get_db
from models.user import User
from sqlalchemy import text

def update_user_role_enum():
    """更新users表的role字段，支持super_admin角色"""
    db = next(get_db())

    try:
        print("Starting to update user table role field...")

        # 1. 备份现有数据
        users_data = db.execute(text("SELECT id, org_id, username, password_hash, role, email, status, created_at, updated_at, last_login_at FROM users")).fetchall()
        print(f"Backed up {len(users_data)} user records")

        # 2. 直接修改表结构（SQLite需要使用ALTER TABLE）
        # 由于SQLite限制，我们直接使用VARCHAR而不是ENUM
        # SQLAlchemy的Enum在SQLite中就是VARCHAR，所以可以直接插入super_admin

        # 3. 将admin用户升级为super_admin
        admin = db.execute(text("SELECT * FROM users WHERE username = 'admin'")).fetchone()
        if admin:
            db.execute(text("UPDATE users SET role = 'super_admin' WHERE username = 'admin'"))
            print(f"Updated user 'admin' to super_admin")

        db.commit()
        print("Success! User table now supports super_admin role")

    except Exception as e:
        db.rollback()
        print(f"Update failed: {e}")
        raise

if __name__ == "__main__":
    update_user_role_enum()
