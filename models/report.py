"""报告模型"""
from sqlalchemy import Column, Integer, String, DateTime, Enum, ForeignKey, Text, JSON
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from models.base import Base

class Report(Base):
    __tablename__ = 'reports'

    id = Column(Integer, primary_key=True, autoincrement=True)
    org_id = Column(Integer, ForeignKey('organizations.id'), nullable=False, comment='组织ID')
    user_id = Column(Integer, ForeignKey('users.id'), nullable=False, comment='用户ID')
    task_id = Column(String(50), unique=True, comment='异步任务ID')
    filename = Column(String(255), comment='原始文件名')
    status = Column(Enum('pending', 'analyzing', 'awaiting_human', 'human_incomplete', 'human_done', 'finalized', 'failed'),
                    default='pending', comment='状态')
    error_message = Column(Text, comment='错误信息')
    result_json = Column(JSON, comment='分析结果')
    pdf_path = Column(String(255), comment='PDF文件路径')
    excel_path = Column(String(255), comment='Excel文件路径')
    model_used = Column(String(50), comment='使用的AI模型')
    created_at = Column(DateTime, server_default=func.now(), comment='创建时间')
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.current_timestamp(), comment='更新时间')
    completed_at = Column(DateTime, comment='完成时间')

    # 关系
    organization = relationship("Organization", backref="reports")
    user = relationship("User", backref="reports")
    ai_analysis = relationship("AIAnalysisResult", backref="report", uselist=False)
    human_review = relationship("HumanReview", backref="report", uselist=False)

    def __repr__(self):
        return f"<Report {self.task_id}>"
