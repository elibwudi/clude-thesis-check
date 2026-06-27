"""用户模型"""
from sqlalchemy import Column, Integer, String, DateTime, Enum, ForeignKey
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from models.base import Base

class User(Base):
    __tablename__ = 'users'

    id = Column(Integer, primary_key=True, autoincrement=True)
    org_id = Column(Integer, ForeignKey('organizations.id'), nullable=False, comment='组织ID')
    username = Column(String(50), nullable=False, comment='用户名')
    password_hash = Column(String(255), nullable=False, comment='密码哈希')
    role = Column(Enum('super_admin', 'admin', 'teacher', 'student'), default='student', comment='角色')
    email = Column(String(100), comment='邮箱')
    status = Column(Enum('active', 'inactive'), default='active', comment='状态')
    credit = Column(Integer, default=0, comment='用户配额余额')
    created_at = Column(DateTime, server_default=func.now(), comment='创建时间')
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.current_timestamp(), comment='更新时间')
    last_login_at = Column(DateTime, comment='最后登录时间')

    # 关系
    organization = relationship("Organization", backref="users")
    # reviews = relationship("HumanReview", backref="reviewer", foreign_keys="HumanReview.reviewer_id")

    def __repr__(self):
        return f"<User {self.username}>"
