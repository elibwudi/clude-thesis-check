"""组织管理路由"""
from flask import Blueprint, request, jsonify
from functools import wraps
from models import get_db
from models.organization import Organization
from models.user import User

org_bp = Blueprint('organizations', __name__)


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


def require_super_admin(f):
    """超级管理员权限装饰器"""
    @wraps(f)
    @require_auth
    def decorated_function(*args, **kwargs):
        if request.user.get('role') != 'super_admin':
            return jsonify({'error': '需要超级管理员权限'}), 403
        return f(*args, **kwargs)

    return decorated_function


@org_bp.route('', methods=['POST'])
@require_super_admin
def create_organization():
    """创建组织"""
    data = request.get_json()

    # 验证必填字段
    required_fields = ['name', 'code']
    for field in required_fields:
        if field not in data or not data[field]:
            return jsonify({'error': f'{field}不能为空'}), 400

    db = next(get_db())
    try:
        # 检查代码是否已存在
        existing = db.query(Organization).filter_by(code=data['code']).first()
        if existing:
            return jsonify({'error': '组织代码已存在'}), 400

        # 创建组织
        org = Organization(
            name=data['name'],
            code=data['code'],
            quota_balance=data.get('quota_balance', 0),
            status='active'
        )

        db.add(org)
        db.commit()

        return jsonify({
            'id': org.id,
            'name': org.name,
            'code': org.code,
            'quota_balance': org.quota_balance,
            'status': org.status,
            'created_at': org.created_at.isoformat()
        }), 201

    except Exception as e:
        db.rollback()
        return jsonify({'error': str(e)}), 500


@org_bp.route('/list', methods=['GET'])
def list_organizations_simple():
    """获取组织列表（用于下拉选择，无需认证）"""
    db = next(get_db())
    try:
        orgs = db.query(Organization).filter_by(status='active').order_by(Organization.name).all()

        return jsonify({
            'organizations': [
                {
                    'id': org.id,
                    'name': org.name,
                    'code': org.code
                }
                for org in orgs
            ]
        })

    except Exception as e:
        return jsonify({'error': str(e)}), 500


@org_bp.route('', methods=['GET'])
@require_super_admin
def list_organizations():
    """获取组织列表"""
    db = next(get_db())
    try:
        page = request.args.get('page', 1, type=int)
        per_page = request.args.get('per_page', 20, type=int)
        status = request.args.get('status')

        query = db.query(Organization)

        if status:
            query = query.filter_by(status=status)

        total = query.count()
        orgs = query.offset((page - 1) * per_page).limit(per_page).all()

        return jsonify({
            'organizations': [
                {
                    'id': org.id,
                    'name': org.name,
                    'code': org.code,
                    'quota_balance': org.quota_balance,
                    'status': org.status,
                    'created_at': org.created_at.isoformat()
                }
                for org in orgs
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


@org_bp.route('/<int:org_id>', methods=['GET'])
@require_auth
def get_organization(org_id):
    """获取组织详情"""
    db = next(get_db())
    try:
        # 检查权限：超级管理员可以看到所有组织，普通用户只能看到自己的组织
        user_role = request.user.get('role')
        user_org_id = request.user.get('org_id')

        if user_role != 'super_admin' and user_org_id != org_id:
            return jsonify({'error': '无权访问其他组织信息'}), 403

        org = db.query(Organization).filter_by(id=org_id).first()

        if not org:
            return jsonify({'error': '组织不存在'}), 404

        # 获取用户数量
        user_count = db.query(User).filter_by(org_id=org_id).count()

        return jsonify({
            'id': org.id,
            'name': org.name,
            'code': org.code,
            'quota_balance': org.quota_balance,
            'status': org.status,
            'user_count': user_count,
            'created_at': org.created_at.isoformat(),
            'updated_at': org.updated_at.isoformat()
        })

    except Exception as e:
        return jsonify({'error': str(e)}), 500


@org_bp.route('/<int:org_id>', methods=['PUT'])
@require_super_admin
def update_organization(org_id):
    """更新组织"""
    data = request.get_json()

    db = next(get_db())
    try:
        org = db.query(Organization).filter_by(id=org_id).first()

        if not org:
            return jsonify({'error': '组织不存在'}), 404

        # 更新字段
        if 'name' in data:
            org.name = data['name']
        if 'code' in data:
            # 检查代码是否与其他组织冲突
            existing = db.query(Organization).filter_by(code=data['code']).first()
            if existing and existing.id != org_id:
                return jsonify({'error': '组织代码已被其他组织使用'}), 400
            org.code = data['code']
        if 'status' in data:
            org.status = data['status']
        if 'quota_balance' in data:
            org.quota_balance = data['quota_balance']

        db.commit()

        return jsonify({
            'id': org.id,
            'name': org.name,
            'code': org.code,
            'quota_balance': org.quota_balance,
            'status': org.status,
            'updated_at': org.updated_at.isoformat()
        })

    except Exception as e:
        db.rollback()
        return jsonify({'error': str(e)}), 500


@org_bp.route('/<int:org_id>', methods=['DELETE'])
@require_super_admin
def delete_organization(org_id):
    """删除组织"""
    db = next(get_db())
    try:
        org = db.query(Organization).filter_by(id=org_id).first()

        if not org:
            return jsonify({'error': '组织不存在'}), 404

        # 软删除
        org.status = 'deleted'
        db.commit()

        return jsonify({'message': '组织已删除'})

    except Exception as e:
        db.rollback()
        return jsonify({'error': str(e)}), 500


@org_bp.route('/<int:org_id>/quota', methods=['POST'])
@require_super_admin
def adjust_quota(org_id):
    """调整组织配额（管理员直接操作）"""
    data = request.get_json()
    amount = data.get('amount', 0)

    if not amount:
        return jsonify({'error': '调整数量不能为0'}), 400

    db = next(get_db())
    try:
        org = db.query(Organization).filter_by(id=org_id).first()

        if not org:
            return jsonify({'error': '组织不存在'}), 404

        # 调整配额
        old_balance = org.quota_balance
        new_balance = old_balance + amount

        if new_balance < 0:
            return jsonify({'error': '配额不足，无法扣减'}), 400

        org.quota_balance = new_balance

        # 创建配额记录
        from models.quota import Quota
        quota = Quota(
            org_id=org_id,
            amount=amount,
            balance_after=new_balance,
            type='system',
            description=f'管理员调整：{"增加" if amount > 0 else "扣减"}{abs(amount)}'
        )

        db.add(quota)
        db.commit()

        return jsonify({
            'old_balance': old_balance,
            'new_balance': new_balance,
            'adjustment': amount
        })

    except Exception as e:
        db.rollback()
        return jsonify({'error': str(e)}), 500
