"""租户组织模型"""
from sqlalchemy import Column, Integer, String, DateTime, Enum
from sqlalchemy.sql import func
from models.base import Base

class Organization(Base):
    __tablename__ = 'organizations'

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(100), nullable=False, unique=True, comment='组织名称')
    code = Column(String(50), unique=True, comment='学校代码')
    quota_balance = Column(Integer, default=0, comment='剩余配额')
    status = Column(Enum('active', 'suspended', 'deleted'), default='active', comment='状态')
    created_at = Column(DateTime, server_default=func.now(), comment='创建时间')
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.current_timestamp(), comment='更新时间')

    def __repr__(self):
        return f"<Organization {self.name}>"
