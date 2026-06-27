"""配置管理"""
import json
import os
from pathlib import Path

def load_config():
    """加载配置文件"""
    config_path = Path(__file__).parent / 'config.json'
    if not config_path.exists():
        # 使用默认配置
        return get_default_config()

    with open(config_path, 'r', encoding='utf-8') as f:
        return json.load(f)

def get_default_config():
    """获取默认配置"""
    return {
        "app": {
            "secret_key": "your-secret-key-change-in-production",
            "debug": True,
            "max_content_length": 80 * 1024 * 1024  # 80MB
        },
        "database": {
            "host": "localhost",
            "port": 3306,
            "name": "thesis_check",
            "user": "root",
            "password": "password"
        },
        "ai_provider": "openrouter",
        "openrouter": {
            "api_key": "sk-or-v1-your-key",
            "model": "anthropic/claude-4.8-opus",
            "site_url": "https://your-domain.com",
            "app_name": "Clude Thesis Check"
        },
        "jwt": {
            "secret_key": "your-jwt-secret-key",
            "algorithm": "HS256",
            "expiration_hours": 24
        },
        "storage": {
            "type": "local",  # local 或 oss
            "local_path": "./storage",
            "oss": {
                "access_key": "",
                "secret_key": "",
                "bucket": "",
                "endpoint": ""
            }
        }
    }

def save_config(config):
    """保存配置文件"""
    config_path = Path(__file__).parent / 'config.json'
    with open(config_path, 'w', encoding='utf-8') as f:
        json.dump(config, f, indent=2, ensure_ascii=False)
