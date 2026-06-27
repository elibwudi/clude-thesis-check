"""配额模型"""
from sqlalchemy import Column, Integer, String, DateTime, Enum, ForeignKey, Text
from sqlalchemy.sql import func
from models.base import Base

class Quota(Base):
    __tablename__ = 'quotas'

    id = Column(Integer, primary_key=True, autoincrement=True)
    org_id = Column(Integer, ForeignKey('organizations.id'), nullable=False, comment='组织ID')
    user_id = Column(Integer, ForeignKey('users.id'), comment='用户ID')
    amount = Column(Integer, nullable=False, comment='变化数量（正为增加，负为减少）')
    balance_after = Column(Integer, nullable=False, comment='变化后余额')
    type = Column(Enum('recharge', 'consume', 'refund', 'system'), nullable=False, comment='类型')
    description = Column(String(255), comment='描述')
    related_report_id = Column(Integer, ForeignKey('reports.id'), comment='关联报告ID')
    created_at = Column(DateTime, server_default=func.now(), comment='创建时间')

    def __repr__(self):
        return f"<Quota {self.type}: {self.amount}>"
