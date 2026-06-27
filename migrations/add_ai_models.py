"""
迁移脚本：创建AI模型配置表
"""
import sqlite3

def migrate():
    conn = sqlite3.connect('thesis_check.db')
    cursor = conn.cursor()

    print("Starting AI models migration...")

    # 创建 ai_models 表
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS ai_models (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name VARCHAR(100) NOT NULL,
            provider VARCHAR(50) NOT NULL,
            model_id VARCHAR(100) NOT NULL,
            api_key VARCHAR(500),
            api_endpoint VARCHAR(500),
            is_active BOOLEAN DEFAULT 0,
            supports_vision BOOLEAN DEFAULT 1,
            max_tokens INTEGER DEFAULT 4000,
            config JSON,
            description TEXT,
            last_tested_at DATETIME,
            test_result JSON,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    print("OK: Created ai_models table")

    # 检查是否已有数据
    cursor.execute('SELECT COUNT(*) FROM ai_models')
    count = cursor.fetchone()[0]

    if count == 0:
        # 插入默认模型配置
        default_models = [
            {
                'name': 'Claude 4.8 Opus (OpenRouter)',
                'provider': 'openrouter',
                'model_id': 'anthropic/claude-4.8-opus',
                'api_endpoint': 'https://openrouter.ai/api/v1',
                'supports_vision': True,
                'max_tokens': 4000,
                'is_active': True,
                'description': 'Claude 4.8 Opus 通过 OpenRouter'
            },
            {
                'name': 'Gemini Pro',
                'provider': 'google',
                'model_id': 'gemini-pro',
                'supports_vision': True,
                'max_tokens': 2048,
                'is_active': False,
                'description': 'Google Gemini Pro'
            },
            {
                'name': 'GPT-4 Vision',
                'provider': 'openai',
                'model_id': 'gpt-4-vision-preview',
                'supports_vision': True,
                'max_tokens': 4000,
                'is_active': False,
                'description': 'OpenAI GPT-4 with Vision'
            }
        ]

        for model in default_models:
            cursor.execute('''
                INSERT INTO ai_models (name, provider, model_id, api_endpoint, is_active, supports_vision, max_tokens, description)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                model['name'],
                model['provider'],
                model['model_id'],
                model.get('api_endpoint', ''),
                model['is_active'],
                model['supports_vision'],
                model['max_tokens'],
                model['description']
            ))

        print(f"OK: Inserted {len(default_models)} default models")

    conn.commit()
    print("Migration completed")

    # 验证结果
    print()
    print("=== Verification ===")
    cursor.execute('SELECT name, provider, model_id, is_active FROM ai_models')
    for row in cursor.fetchall():
        status = "[ACTIVE]" if row[3] else "[        ]"
        print(f"{status} {row[0]} ({row[1]}): {row[2]}")

    conn.close()

if __name__ == '__main__':
    migrate()
