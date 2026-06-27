"""充值申请模型"""
from sqlalchemy import Column, Integer, String, DateTime, Enum, ForeignKey, Text
from sqlalchemy.sql import func
from models.base import Base

class RechargeRequest(Base):
    __tablename__ = 'recharge_requests'

    id = Column(Integer, primary_key=True, autoincrement=True)
    org_id = Column(Integer, ForeignKey('organizations.id'), nullable=False, comment='组织ID')
    amount = Column(Integer, nullable=False, comment='充值金额')
    status = Column(Enum('pending', 'approved', 'rejected'), default='pending', comment='状态')
    proof_url = Column(String(255), comment='转账凭证URL')
    submitted_by = Column(Integer, ForeignKey('users.id'), nullable=False, comment='提交人ID')
    reviewed_by = Column(Integer, ForeignKey('users.id'), comment='审核人ID')
    review_note = Column(Text, comment='审核备注')
    reviewed_at = Column(DateTime, comment='审核时间')
    created_at = Column(DateTime, server_default=func.now(), comment='创建时间')

    def __repr__(self):
        return f"<RechargeRequest {self.amount}>"
