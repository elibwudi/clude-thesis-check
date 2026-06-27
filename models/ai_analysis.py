"""AI分析结果模型"""
from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, JSON
from sqlalchemy.sql import func
from models.base import Base

class AIAnalysisResult(Base):
    __tablename__ = 'ai_analysis_results'

    id = Column(Integer, primary_key=True, autoincrement=True)
    org_id = Column(Integer, ForeignKey('organizations.id'), nullable=False, comment='组织ID')
    report_id = Column(Integer, ForeignKey('reports.id'), nullable=False, comment='报告ID')
    model_used = Column(String(50), comment='使用的AI模型')
    raw_result = Column(JSON, comment='AI原始分析结果')
    page_images = Column(JSON, comment='页面截图文件列表')
    created_at = Column(DateTime, server_default=func.now(), comment='创建时间')

    def __repr__(self):
        return f"<AIAnalysisResult {self.report_id}>"
