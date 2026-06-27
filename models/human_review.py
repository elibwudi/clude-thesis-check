"""人工审核模型"""
from sqlalchemy import Column, Integer, String, DateTime, Enum, ForeignKey, JSON, Text
from sqlalchemy.sql import func
from models.base import Base

class HumanReview(Base):
    __tablename__ = 'human_reviews'

    id = Column(Integer, primary_key=True, autoincrement=True)
    org_id = Column(Integer, ForeignKey('organizations.id'), nullable=False, comment='组织ID')
    report_id = Column(Integer, ForeignKey('reports.id'), nullable=False, comment='报告ID')
    reviewer_id = Column(Integer, ForeignKey('users.id'), nullable=False, comment='审核教师ID')
    reviewer_name = Column(String(50), comment='审核教师姓名')
    review_data = Column(JSON, comment='人工审核详细数据')
    decision_summary = Column(JSON, comment='决策汇总')
    status = Column(Enum('pending', 'incomplete', 'completed'), default='pending', comment='状态')
    reviewed_at = Column(DateTime, comment='审核时间')
    created_at = Column(DateTime, server_default=func.now(), comment='创建时间')

    def __repr__(self):
        return f"<HumanReview {self.report_id}>"
