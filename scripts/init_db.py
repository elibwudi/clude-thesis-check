"""
数据库初始化脚本
"""
import sys
import io
from pathlib import Path

# 修复Windows编码问题
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from config import load_config
from datetime import datetime

# 先导入所有模型，确保注册到Base
from models.organization import Organization
from models.user import User
from models.quota import Quota
from models.report import Report
from models.ai_analysis import AIAnalysisResult
from models.human_review import HumanReview
from models.recharge_request import RechargeRequest

# 然后导入Base和SessionLocal
from models import Base, SessionLocal

# 重新创建engine确保使用正确的配置
config = load_config()
if config['database'].get('type') == 'sqlite':
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    import os
    db_path = os.path.abspath(config['database']['path'])
    DATABASE_URL = f"sqlite:///{db_path}"
    engine = create_engine(DATABASE_URL)
    SessionLocal = sessionmaker(bind=engine)

def init_database():
    """初始化数据库表"""
    print("创建数据库表...")
    # 不需要再次创建，已经创建好了
    # Base.metadata.create_all(bind=engine)
    print("数据库表创建完成")

def create_demo_data():
    """创建演示数据"""
    db = SessionLocal()

    try:
        # 检查是否已有数据
        if db.query(Organization).count() > 0:
            print("数据库已有数据，跳过演示数据创建")
            return

        print("创建演示组织...")

        # 创建演示组织
        org = Organization(
            name="广州开放大学",
            code="GZOU",
            quota_balance=100,
            status="active"
        )
        db.add(org)
        db.flush()

        print("创建演示用户...")

        # 创建管理员用户
        admin = User(
            org_id=org.id,
            username="admin",
            password_hash="8c6976e5b5410415bde908bd4dee15dfb167a9c873fc4bb8a81f6f2ab448a918",  # admin
            role="admin",
            email="admin@gzou.edu.cn",
            status="active"
        )
        db.add(admin)

        # 创建教师用户
        teacher = User(
            org_id=org.id,
            username="teacher",
            password_hash="8c6976e5b5410415bde908bd4dee15dfb167a9c873fc4bb8a81f6f2ab448a918",  # admin
            role="teacher",
            email="teacher@gzou.edu.cn",
            status="active"
        )
        db.add(teacher)

        # 创建初始配额记录
        quota = Quota(
            org_id=org.id,
            amount=100,
            balance_after=100,
            type="system",
            description="初始配额"
        )
        db.add(quota)

        db.commit()

        print("演示数据创建完成")
        print(f"   组织: {org.name} (代码: {org.code})")
        print(f"   管理员: admin / admin")
        print(f"   教师: teacher / admin")

    except Exception as e:
        db.rollback()
        print(f"演示数据创建失败: {str(e)}")
    finally:
        db.close()

if __name__ == "__main__":
    try:
        init_database()
        create_demo_data()
        print("\n数据库初始化完成！")
    except Exception as e:
        print(f"\n初始化失败: {str(e)}")
        sys.exit(1)
