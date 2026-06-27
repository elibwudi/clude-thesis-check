"""AI模型配置模型"""
from sqlalchemy import Column, Integer, String, Boolean, DateTime, Text, JSON
from sqlalchemy.sql import func
from models.base import Base

class AIModel(Base):
    __tablename__ = 'ai_models'

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(100), nullable=False, comment='模型名称')
    provider = Column(String(50), nullable=False, comment='提供商: openrouter, anthropic, google, openai等')
    model_id = Column(String(100), nullable=False, comment='模型标识符')
    api_key = Column(String(500), comment='API密钥')
    api_endpoint = Column(String(500), comment='API端点URL')
    is_active = Column(Boolean, default=False, comment='是否为当前激活模型')
    supports_vision = Column(Boolean, default=True, comment='是否支持视觉/图片')
    max_tokens = Column(Integer, default=4000, comment='最大输出token数')
    config = Column(JSON, comment='额外配置参数')
    description = Column(Text, comment='模型描述')
    last_tested_at = Column(DateTime, comment='最后联通性测试时间')
    test_result = Column(JSON, comment='联通性测试结果')
    created_at = Column(DateTime, server_default=func.now(), comment='创建时间')
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.current_timestamp(), comment='更新时间')

    def __repr__(self):
        return f"<AIModel {self.name} ({self.provider})>"
