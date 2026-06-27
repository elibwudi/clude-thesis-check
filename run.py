"""
Clude Thesis Check - 生产服务器启动器
"""
import sys
import os

# 修复Windows编码问题
if sys.platform == 'win32':
    import io
    import ctypes

    # 设置UTF-8编码
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    sys.stderr.reconfigure(encoding='utf-8', errors='replace')

    # 禁用快速编辑模式
    kernel32 = ctypes.windll.kernel32
    kernel32.SetConsoleMode(kernel32.GetStdHandle(-10), 7)

# 导入应用
from app import app
from config import load_config

config = load_config()

if __name__ == '__main__':
    # 使用Waitress生产服务器
    from waitress import serve

    port = int(os.environ.get('PORT', 8002))
    host = os.environ.get('HOST', '0.0.0.0')

    print(f"🚀 Starting Thesis Check System on {host}:{port}")

    serve(
        app,
        host=host,
        port=port,
        threads=8,
        channel_timeout=600,
        expose_tracebacks=False
    )
