"""
Clude Thesis Check - 多租户SaaS论文审核系统
主应用程序
"""
from flask import Flask, render_template, jsonify, request
from flask_cors import CORS
from config import load_config
import os

# 加载配置
config = load_config()

# 创建Flask应用
app = Flask(__name__)
app.config['SECRET_KEY'] = config['app']['secret_key']
app.config['MAX_CONTENT_LENGTH'] = config['app']['max_content_length']
CORS(app)

# 导入路由
from routes.auth import auth_bp
from routes.organizations import org_bp
from routes.users import users_bp
from routes.quotas import quotas_bp
from routes.analysis import analysis_bp
from routes.human_review import human_review_bp
from routes.ai_models import ai_models_bp

# 注册蓝图
app.register_blueprint(auth_bp, url_prefix='/api/v1/auth')
app.register_blueprint(org_bp, url_prefix='/api/v1/organizations')
app.register_blueprint(users_bp, url_prefix='/api/v1/users')
app.register_blueprint(quotas_bp, url_prefix='/api/v1/quotas')
app.register_blueprint(analysis_bp, url_prefix='/api/v1/analysis')
app.register_blueprint(human_review_bp, url_prefix='/api/v1/human-review')
app.register_blueprint(ai_models_bp, url_prefix='/api/v1/ai-models')


@app.route('/')
def index():
    """主页"""
    return render_template('index.html')


@app.route('/login')
def login():
    """登录页面"""
    return render_template('login.html')


@app.route('/dashboard')
def dashboard():
    """教师工作台"""
    return render_template('teacher_dashboard.html')


@app.route('/student')
def student():
    """学生页面"""
    return render_template('index.html')


@app.route('/admin')
def admin():
    """管理界面"""
    return render_template('admin.html')


@app.route('/admin-test')
def admin_test():
    """管理界面测试"""
    return render_template('admin_test.html')


@app.route('/health')
def health():
    """健康检查"""
    return jsonify({'status': 'healthy', 'service': 'Thesis Check'})


@app.errorhandler(404)
def not_found(error):
    """404错误处理"""
    return jsonify({'error': 'Not found'}), 404


@app.errorhandler(500)
def internal_error(error):
    """500错误处理"""
    return jsonify({'error': 'Internal server error'}), 500


if __name__ == '__main__':
    debug = config['app'].get('debug', False)
    app.run(host='0.0.0.0', port=8002, debug=debug)
