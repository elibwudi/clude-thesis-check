"""配额管理路由"""
from flask import Blueprint, request, jsonify
from functools import wraps
from models import get_db
from models.quota import Quota
from models.recharge_request import RechargeRequest
from models.organization import Organization
from models.user import User

quotas_bp = Blueprint('quotas', __name__)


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


@quotas_bp.route('/balance', methods=['GET'])
@require_auth
def get_balance():
    """查询当前用户剩余配额"""
    db = next(get_db())
    try:
        user_id = request.user.get('user_id')

        user = db.query(User).filter_by(id=user_id).first()
        if not user:
            return jsonify({'error': '用户不存在'}), 404

        return jsonify({
            'user_id': user_id,
            'username': user.username,
            'credit': user.credit or 0
        })

    except Exception as e:
        return jsonify({'error': str(e)}), 500


@quotas_bp.route('/users', methods=['GET'])
@require_org_admin
def list_users_with_credit():
    """获取用户及其配额列表（管理员权限）"""
    db = next(get_db())
    try:
        user_role = request.user.get('role')
        user_org_id = request.user.get('org_id')
        page = request.args.get('page', 1, type=int)
        per_page = request.args.get('per_page', 50, type=int)

        # 超级管理员可以看到所有用户，普通管理员只看到本组织用户
        if user_role == 'super_admin':
            query = db.query(User)
        else:
            query = db.query(User).filter_by(org_id=user_org_id)

        total = query.count()
        users = query.order_by(User.username)\
                     .offset((page - 1) * per_page)\
                     .limit(per_page)\
                     .all()

        return jsonify({
            'users': [
                {
                    'id': u.id,
                    'username': u.username,
                    'role': u.role,
                    'org_id': u.org_id,
                    'credit': u.credit or 0,
                    'status': u.status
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


@quotas_bp.route('/users/<int:user_id>/credit', methods=['POST'])
@require_org_admin
def add_user_credit(user_id):
    """给用户增加配额"""
    data = request.get_json()
    amount = data.get('amount')
    description = data.get('description', '管理员充值')

    if not amount or amount <= 0:
        return jsonify({'error': '充值金额必须大于0'}), 400

    db = next(get_db())
    try:
        admin_role = request.user.get('role')
        admin_org_id = request.user.get('org_id')

        # 权限检查
        user = db.query(User).filter_by(id=user_id).first()
        if not user:
            return jsonify({'error': '用户不存在'}), 404

        if admin_role != 'super_admin' and user.org_id != admin_org_id:
            return jsonify({'error': '无权给其他组织的用户充值'}), 403

        # 增加用户配额
        old_credit = user.credit or 0
        new_credit = old_credit + amount
        user.credit = new_credit

        # 创建配额记录
        quota = Quota(
            org_id=user.org_id,
            user_id=user_id,
            amount=amount,
            balance_after=new_credit,
            type='recharge',
            description=description
        )

        db.add(quota)
        db.commit()

        return jsonify({
            'user_id': user_id,
            'username': user.username,
            'old_credit': old_credit,
            'new_credit': new_credit,
            'amount': amount
        })

    except Exception as e:
        db.rollback()
        return jsonify({'error': str(e)}), 500


@quotas_bp.route('/users/<int:user_id>/history', methods=['GET'])
@require_org_admin
def get_user_credit_history(user_id):
    """获取用户配额变更历史"""
    db = next(get_db())
    try:
        admin_role = request.user.get('role')
        admin_org_id = request.user.get('org_id')

        # 权限检查
        user = db.query(User).filter_by(id=user_id).first()
        if not user:
            return jsonify({'error': '用户不存在'}), 404

        if admin_role != 'super_admin' and user.org_id != admin_org_id:
            return jsonify({'error': '无权查看其他组织的用户'}), 403

        page = request.args.get('page', 1, type=int)
        per_page = request.args.get('per_page', 20, type=int)

        query = db.query(Quota).filter_by(user_id=user_id)

        total = query.count()
        records = query.order_by(Quota.created_at.desc())\
                      .offset((page - 1) * per_page)\
                      .limit(per_page)\
                      .all()

        return jsonify({
            'user_id': user_id,
            'username': user.username,
            'records': [
                {
                    'id': r.id,
                    'amount': r.amount,
                    'balance_after': r.balance_after,
                    'type': r.type,
                    'description': r.description,
                    'created_at': r.created_at.isoformat()
                }
                for r in records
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


@quotas_bp.route('/history', methods=['GET'])
@require_org_admin
def get_quota_history():
    """获取配额变更历史"""
    db = next(get_db())
    try:
        org_id = request.user.get('org_id')
        page = request.args.get('page', 1, type=int)
        per_page = request.args.get('per_page', 20, type=int)

        query = db.query(Quota).filter_by(org_id=org_id)

        total = query.count()
        records = query.order_by(Quota.created_at.desc())\
                      .offset((page - 1) * per_page)\
                      .limit(per_page)\
                      .all()

        return jsonify({
            'records': [
                {
                    'id': r.id,
                    'amount': r.amount,
                    'balance_after': r.balance_after,
                    'type': r.type,
                    'description': r.description,
                    'created_at': r.created_at.isoformat()
                }
                for r in records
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


@quotas_bp.route('/recharge', methods=['POST'])
@require_org_admin
def submit_recharge():
    """提交充值申请"""
    data = request.get_json()
    amount = data.get('amount')
    proof_url = data.get('proof_url', '')

    if not amount or amount <= 0:
        return jsonify({'error': '充值金额必须大于0'}), 400

    db = next(get_db())
    try:
        org_id = request.user.get('org_id')
        user_id = request.user.get('user_id')

        # 创建充值申请
        recharge = RechargeRequest(
            org_id=org_id,
            amount=amount,
            status='pending',
            proof_url=proof_url,
            submitted_by=user_id
        )

        db.add(recharge)
        db.commit()

        return jsonify({
            'id': recharge.id,
            'amount': recharge.amount,
            'status': recharge.status,
            'created_at': recharge.created_at.isoformat()
        }), 201

    except Exception as e:
        db.rollback()
        return jsonify({'error': str(e)}), 500


@quotas_bp.route('/recharge-requests', methods=['GET'])
@require_org_admin
def get_recharge_requests():
    """获取充值申请列表"""
    db = next(get_db())
    try:
        org_id = request.user.get('org_id')
        page = request.args.get('page', 1, type=int)
        per_page = request.args.get('per_page', 20, type=int)
        status = request.args.get('status')

        query = db.query(RechargeRequest).filter_by(org_id=org_id)

        if status:
            query = query.filter_by(status=status)

        total = query.count()
        requests = query.order_by(RechargeRequest.created_at.desc())\
                        .offset((page - 1) * per_page)\
                        .limit(per_page)\
                        .all()

        return jsonify({
            'requests': [
                {
                    'id': r.id,
                    'amount': r.amount,
                    'status': r.status,
                    'proof_url': r.proof_url,
                    'created_at': r.created_at.isoformat(),
                    'reviewed_at': r.reviewed_at.isoformat() if r.reviewed_at else None
                }
                for r in requests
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


@quotas_bp.route('/recharge-requests/<int:request_id>/approve', methods=['POST'])
@require_org_admin
def approve_recharge(request_id):
    """审核通过充值申请"""
    data = request.get_json()
    note = data.get('note', '')

    db = next(get_db())
    try:
        org_id = request.user.get('org_id')
        reviewer_id = request.user.get('user_id')

        recharge = db.query(RechargeRequest).filter_by(
            id=request_id,
            org_id=org_id
        ).first()

        if not recharge:
            return jsonify({'error': '充值申请不存在'}), 404

        if recharge.status != 'pending':
            return jsonify({'error': '该申请已被处理'}), 400

        # 更新组织配额
        org = db.query(Organization).filter_by(id=org_id).first()
        old_balance = org.quota_balance
        new_balance = old_balance + recharge.amount
        org.quota_balance = new_balance

        # 创建配额记录
        quota = Quota(
            org_id=org_id,
            amount=recharge.amount,
            balance_after=new_balance,
            type='recharge',
            description=f'充值审核通过：{note}',
            related_report_id=None
        )

        db.add(quota)

        # 更新充值申请状态
        recharge.status = 'approved'
        recharge.reviewed_by = reviewer_id
        recharge.review_note = note
        from datetime import datetime
        recharge.reviewed_at = datetime.utcnow()

        db.commit()

        return jsonify({
            'old_balance': old_balance,
            'new_balance': new_balance,
            'amount': recharge.amount
        })

    except Exception as e:
        db.rollback()
        return jsonify({'error': str(e)}), 500


@quotas_bp.route('/recharge-requests/<int:request_id>/reject', methods=['POST'])
@require_org_admin
def reject_recharge(request_id):
    """拒绝充值申请"""
    data = request.get_json()
    note = data.get('note', '')

    if not note:
        return jsonify({'error': '请填写拒绝原因'}), 400

    db = next(get_db())
    try:
        org_id = request.user.get('org_id')
        reviewer_id = request.user.get('user_id')

        recharge = db.query(RechargeRequest).filter_by(
            id=request_id,
            org_id=org_id
        ).first()

        if not recharge:
            return jsonify({'error': '充值申请不存在'}), 404

        if recharge.status != 'pending':
            return jsonify({'error': '该申请已被处理'}), 400

        # 更新充值申请状态
        recharge.status = 'rejected'
        recharge.reviewed_by = reviewer_id
        recharge.review_note = note
        from datetime import datetime
        recharge.reviewed_at = datetime.utcnow()

        db.commit()

        return jsonify({'message': '充值申请已拒绝'})

    except Exception as e:
        db.rollback()
        return jsonify({'error': str(e)}), 500
