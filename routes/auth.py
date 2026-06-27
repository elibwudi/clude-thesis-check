"""认证路由"""
from flask import Blueprint, request, jsonify
import jwt
import hashlib
from datetime import datetime, timedelta
from config import load_config
from models import get_db
from models.user import User
from models.organization import Organization

auth_bp = Blueprint('auth', __name__)

config = load_config()
JWT_SECRET = config['jwt']['secret_key']
JWT_ALGORITHM = config['jwt']['algorithm']
JWT_EXPIRATION_HOURS = config['jwt']['expiration_hours']


def hash_password(password: str) -> str:
    """密码哈希"""
    return hashlib.sha256(password.encode()).hexdigest()


def generate_token(user_id: int, org_id: int, role: str) -> str:
    """生成JWT Token"""
    payload = {
        'user_id': user_id,
        'org_id': org_id,
        'role': role,
        'exp': datetime.utcnow() + timedelta(hours=JWT_EXPIRATION_HOURS),
        'iat': datetime.utcnow()
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def verify_token(token: str) -> dict:
    """验证JWT Token"""
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        return payload
    except jwt.ExpiredSignatureError:
        raise Exception('Token已过期')
    except jwt.InvalidTokenError:
        raise Exception('Token无效')


@auth_bp.route('/login', methods=['POST'])
def login():
    """用户登录"""
    data = request.get_json()
    username = data.get('username')
    password = data.get('password')
    org_code = data.get('org_code')  # 可选的组织代码

    if not username or not password:
        return jsonify({'error': '用户名和密码不能为空'}), 400

    db = next(get_db())
    try:
        # 查找用户（支持带组织代码和不带组织代码）
        if org_code:
            # 查找指定组织的用户
            org = db.query(Organization).filter_by(code=org_code, status='active').first()
            if not org:
                return jsonify({'error': '组织不存在或已禁用'}), 404

            user = db.query(User).filter_by(
                org_id=org.id,
                username=username,
                password_hash=hash_password(password),
                status='active'
            ).first()
        else:
            # 不指定组织，全局查找
            user = db.query(User).filter_by(
                username=username,
                password_hash=hash_password(password),
                status='active'
            ).first()

        if not user:
            return jsonify({'error': '用户名或密码错误'}), 401

        # 更新最后登录时间
        user.last_login_at = datetime.utcnow()
        db.commit()

        # 生成Token
        token = generate_token(user.id, user.org_id, user.role)

        return jsonify({
            'token': token,
            'user': {
                'id': user.id,
                'username': user.username,
                'role': user.role,
                'org_id': user.org_id
            }
        })

    except Exception as e:
        return jsonify({'error': str(e)}), 500


@auth_bp.route('/me', methods=['GET'])
def get_current_user():
    """获取当前用户信息"""
    auth_header = request.headers.get('Authorization')
    if not auth_header or not auth_header.startswith('Bearer '):
        return jsonify({'error': '未提供认证Token'}), 401

    token = auth_header.split(' ')[1]

    try:
        payload = verify_token(token)

        db = next(get_db())
        user = db.query(User).filter_by(id=payload['user_id']).first()

        if not user:
            return jsonify({'error': '用户不存在'}), 404

        return jsonify({
            'user': {
                'id': user.id,
                'username': user.username,
                'role': user.role,
                'org_id': user.org_id,
                'email': user.email
            }
        })

    except Exception as e:
        return jsonify({'error': str(e)}), 401


@auth_bp.route('/logout', methods=['POST'])
def logout():
    """用户登出（客户端删除Token）"""
    return jsonify({'message': '登出成功'})
