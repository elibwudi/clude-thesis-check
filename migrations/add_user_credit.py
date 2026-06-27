"""
迁移脚本：添加用户级别的配额管理
1. 在 users 表添加 credit 字段
2. 在 quotas 表添加 user_id 字段
3. 将现有组织的配额分配给该组织的第一个管理员
"""
import sqlite3
import hashlib

def migrate():
    conn = sqlite3.connect('thesis_check.db')
    cursor = conn.cursor()

    print("开始迁移...")

    # 1. 添加 users.credit 字段
    try:
        cursor.execute('ALTER TABLE users ADD COLUMN credit INTEGER DEFAULT 0')
        print("✓ 添加 users.credit 字段")
    except sqlite3.OperationalError as e:
        if "duplicate column" in str(e).lower():
            print("- users.credit 字段已存在")
        else:
            raise

    # 2. 添加 quotas.user_id 字段
    try:
        cursor.execute('ALTER TABLE quotas ADD COLUMN user_id INTEGER')
        print("✓ 添加 quotas.user_id 字段")
    except sqlite3.OperationalError as e:
        if "duplicate column" in str(e).lower():
            print("- quotas.user_id 字段已存在")
        else:
            raise

    # 3. 将现有组织配额分配给该组织的第一个管理员
    print("\n分配现有组织配额给用户...")

    cursor.execute('''
        SELECT DISTINCT org_id
        FROM quotas
        WHERE org_id IS NOT NULL
    ''')
    org_ids = [row[0] for row in cursor.fetchall()]

    for org_id in org_ids:
        # 找到该组织的第一个管理员
        cursor.execute('''
            SELECT id
            FROM users
            WHERE org_id = ? AND role IN ('admin', 'super_admin')
            ORDER BY id ASC
            LIMIT 1
        ''', (org_id,))
        user = cursor.fetchone()

        if user:
            user_id = user[0]

            # 获取该组织的总配额
            cursor.execute('''
                SELECT SUM(amount)
                FROM quotas
                WHERE org_id = ? AND user_id IS NULL
            ''', (org_id,))
            total_quota = cursor.fetchone()[0] or 0

            if total_quota > 0:
                # 更新用户的 credit
                cursor.execute('UPDATE users SET credit = ? WHERE id = ?', (total_quota, user_id))
                print(f"  组织 {org_id}: 分配 {total_quota} 配额给用户 {user_id}")

                # 更新现有 quotas 记录的 user_id
                cursor.execute('''
                    UPDATE quotas
                    SET user_id = ?
                    WHERE org_id = ? AND user_id IS NULL
                ''', (user_id, org_id))

    conn.commit()
    print("\n✓ 迁移完成")

    # 验证结果
    print("\n=== 验证结果 ===")
    cursor.execute('SELECT username, credit FROM users WHERE credit > 0')
    users_with_credit = cursor.fetchall()
    print(f"有配额的用户数: {len(users_with_credit)}")
    for username, credit in users_with_credit:
        print(f"  {username}: {credit}")

    conn.close()

if __name__ == '__main__':
    migrate()
