"""用户管理路由"""
from flask import Blueprint, request, jsonify
from functools import wraps
from models import get_db
from models.user import User
from models.organization import Organization
import hashlib

users_bp = Blueprint('users', __name__)


def require_auth(f):
    """认证装饰器"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        auth_header = request.headers.get('Authorization')
        if not auth_header or not auth_header.startswith('Bearer '):
            return jsonify({'error': '未提供认证Token'}), 401

        token = auth_header.split(' ')[1]

        try:
            from routes.auth import verify_token
            payload = verify_token(token)
            request.user = payload
            return f(*args, **kwargs)
        except Exception as e:
            return jsonify({'error': str(e)}), 401

    return decorated_function


def require_org_admin(f):
    """组织管理员权限装饰器"""
    @wraps(f)
    @require_auth
    def decorated_function(*args, **kwargs):
        if request.user.get('role') not in ['admin', 'super_admin']:
            return jsonify({'error': '需要管理员权限'}), 403
        return f(*args, **kwargs)

    return decorated_function


def hash_password(password):
    """简单的密码哈希（生产环境应使用bcrypt）"""
    return hashlib.sha256(password.encode()).hexdigest()


@users_bp.route('', methods=['GET'])
@require_org_admin
def list_users():
    """获取用户列表"""
    db = next(get_db())
    try:
        user_role = request.user.get('role')
        org_id = request.user.get('org_id')
        page = request.args.get('page', 1, type=int)
        per_page = request.args.get('per_page', 20, type=int)
        status = request.args.get('status')

        # 超级管理员可以看到所有组织的用户，普通管理员只能看到本组织的用户
        if user_role == 'super_admin':
            query = db.query(User)
        else:
            query = db.query(User).filter_by(org_id=org_id)

        if status:
            query = query.filter_by(status=status)

        total = query.count()
        users = query.order_by(User.created_at.desc())\
                     .offset((page - 1) * per_page)\
                     .limit(per_page)\
                     .all()

        return jsonify({
            'users': [
                {
                    'id': u.id,
                    'org_id': u.org_id,
                    'username': u.username,
                    'role': u.role,
                    'email': u.email,
                    'status': u.status,
                    'created_at': u.created_at.isoformat(),
                    'last_login_at': u.last_login_at.isoformat() if u.last_login_at else None
                }
                for u in users
            ],
            'pagination': {
                'page': page,
                'per_page': per_page,
                'total': total,
                'pages': (total + per_page - 1) // per_page
            }
        })

    except Exception as e:
        return jsonify({'error': str(e)}), 500


@users_bp.route('', methods=['POST'])
@require_org_admin
def create_user():
    """创建用户"""
    data = request.get_json()
    username = data.get('username')
    password = data.get('password')
    role = data.get('role', 'student')
    email = data.get('email')
    requested_org_id = data.get('org_id')  # 前端传递的组织ID

    if not username or not password:
        return jsonify({'error': '用户名和密码不能为空'}), 400

    if role not in ['super_admin', 'admin', 'teacher', 'student']:
        return jsonify({'error': '角色必须是super_admin、admin、teacher或student'}), 400

    db = next(get_db())
    try:
        # 确定组织ID：超级管理员可指定，普通管理员只能用自己的
        user_role = request.user.get('role')
        user_org_id = request.user.get('org_id')

        if user_role == 'super_admin' and requested_org_id:
            org_id = requested_org_id
        else:
            org_id = user_org_id

        # 验证组织存在
        org = db.query(Organization).filter_by(id=org_id).first()
        if not org:
            return jsonify({'error': '指定的组织不存在'}), 404

        # 检查用户名是否已存在
        existing = db.query(User).filter_by(org_id=org_id, username=username).first()
        if existing:
            return jsonify({'error': '用户名已存在'}), 400

        # 创建用户
        user = User(
            org_id=org_id,
            username=username,
            password_hash=hash_password(password),
            role=role,
            email=email,
            status='active'
        )

        db.add(user)
        db.commit()

        return jsonify({
            'id': user.id,
            'username': user.username,
            'role': user.role,
            'status': user.status
        }), 201

    except Exception as e:
        db.rollback()
        return jsonify({'error': str(e)}), 500


@users_bp.route('/<int:user_id>', methods=['GET'])
@require_org_admin
def get_user(user_id):
    """获取用户详情"""
    db = next(get_db())
    try:
        org_id = request.user.get('org_id')

        user = db.query(User).filter_by(id=user_id, org_id=org_id).first()
        if not user:
            return jsonify({'error': '用户不存在'}), 404

        return jsonify({
            'id': user.id,
            'username': user.username,
            'role': user.role,
            'email': user.email,
            'status': user.status,
            'created_at': user.created_at.isoformat(),
            'updated_at': user.updated_at.isoformat(),
            'last_login_at': user.last_login_at.isoformat() if user.last_login_at else None
        })

    except Exception as e:
        return jsonify({'error': str(e)}), 500


@users_bp.route('/<int:user_id>', methods=['PUT'])
@require_org_admin
def update_user(user_id):
    """更新用户信息"""
    data = request.get_json()
    role = data.get('role')
    email = data.get('email')
    status = data.get('status')
    new_org_id = data.get('org_id')  # 允许修改组织

    if role and role not in ['admin', 'teacher', 'student']:
        return jsonify({'error': '角色必须是admin、teacher或student'}), 400

    if status and status not in ['active', 'inactive']:
        return jsonify({'error': '状态必须是active或inactive'}), 400

    db = next(get_db())
    try:
        user_role = request.user.get('role')
        user_org_id = request.user.get('org_id')

        # 超级管理员可以修改所有用户，普通管理员只能修改本组织用户
        if user_role == 'super_admin':
            user = db.query(User).filter_by(id=user_id).first()
        else:
            # 普通管理员不能修改用户所属组织
            if new_org_id and new_org_id != user_org_id:
                return jsonify({'error': '只有超级管理员可以修改用户所属组织'}), 403
            user = db.query(User).filter_by(id=user_id, org_id=user_org_id).first()

        if not user:
            return jsonify({'error': '用户不存在'}), 404

        # 如果要修改组织，验证新组织存在
        if new_org_id:
            new_org = db.query(Organization).filter_by(id=new_org_id).first()
            if not new_org:
                return jsonify({'error': '指定的组织不存在'}), 404

        if role is not None:
            user.role = role
        if email is not None:
            user.email = email
        if status is not None:
            user.status = status
        if new_org_id is not None:
            user.org_id = new_org_id

        db.commit()

        return jsonify({
            'id': user.id,
            'org_id': user.org_id,
            'username': user.username,
            'role': user.role,
            'email': user.email,
            'status': user.status
        })

    except Exception as e:
        db.rollback()
        return jsonify({'error': str(e)}), 500


@users_bp.route('/<int:user_id>/password', methods=['PUT'])
@require_org_admin
def reset_password(user_id):
    """重置用户密码"""
    data = request.get_json()
    new_password = data.get('new_password')

    if not new_password:
        return jsonify({'error': '新密码不能为空'}), 400

    db = next(get_db())
    try:
        org_id = request.user.get('org_id')

        user = db.query(User).filter_by(id=user_id, org_id=org_id).first()
        if not user:
            return jsonify({'error': '用户不存在'}), 404

        user.password_hash = hash_password(new_password)
        db.commit()

        return jsonify({'message': '密码已重置'})

    except Exception as e:
        db.rollback()
        return jsonify({'error': str(e)}), 500


@users_bp.route('/<int:user_id>', methods=['DELETE'])
@require_org_admin
def delete_user(user_id):
    """删除用户"""
    db = next(get_db())
    try:
        org_id = request.user.get('org_id')
        current_user_id = request.user.get('user_id')

        if user_id == current_user_id:
            return jsonify({'error': '不能删除自己'}), 400

        user = db.query(User).filter_by(id=user_id, org_id=org_id).first()
        if not user:
            return jsonify({'error': '用户不存在'}), 404

        db.delete(user)
        db.commit()

        return jsonify({'message': '用户已删除'})

    except Exception as e:
        db.rollback()
        return jsonify({'error': str(e)}), 500
