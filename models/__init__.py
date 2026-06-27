# 数据模型初始化
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from config import load_config
from models.base import Base

config = load_config()

# 根据配置选择数据库类型
if config['database'].get('type') == 'sqlite':
    # 使用绝对路径
    import os
    db_path = os.path.abspath(config['database']['path'])
    DATABASE_URL = f"sqlite:///{db_path}"
    # SQLite连接池配置
    engine = create_engine(
        DATABASE_URL,
        connect_args={'check_same_thread': False},
        poolclass=StaticPool,  # SQLite使用静态池
        echo=False  # 关闭SQL日志以提高性能
    )
else:
    # MySQL配置
    DATABASE_URL = f"mysql+pymysql://{config['database']['user']}:{config['database']['password']}@{config['database']['host']}:{config['database']['port']}/{config['database']['name']}"
    engine = create_engine(
        DATABASE_URL,
        pool_size=5,
        max_overflow=10,
        pool_recycle=3600,
        pool_pre_ping=True,  # 自动检测并修复无效连接
        echo=False
    )

SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)

def init_db():
    """初始化数据库"""
    # 导入所有模型以确保注册到Base
    from models.organization import Organization
    from models.user import User
    from models.report import Report
    from models.ai_analysis import AIAnalysisResult
    from models.human_review import HumanReview
    from models.quota import Quota
    from models.recharge_request import RechargeRequest

    Base.metadata.create_all(bind=engine)

def get_db():
    """获取数据库会话"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
