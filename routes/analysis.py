"""论文分析路由"""
from flask import Blueprint, request, jsonify, send_file
from functools import wraps
from pathlib import Path
import uuid
from datetime import datetime
from models import get_db
from models.report import Report
from models.ai_analysis import AIAnalysisResult
from models.organization import Organization
from models.quota import Quota

analysis_bp = Blueprint('analysis', __name__)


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


def check_quota(f):
    """检查配额装饰器"""
    @wraps(f)
    @require_auth
    def decorated_function(*args, **kwargs):
        db = next(get_db())
        try:
            org_id = request.user.get('org_id')
            org = db.query(Organization).filter_by(id=org_id).first()

            if not org or org.quota_balance <= 0:
                return jsonify({'error': '配额不足，请联系管理员充值'}), 402

            return f(*args, **kwargs)

        except Exception as e:
            return jsonify({'error': str(e)}), 401

    return decorated_function


@analysis_bp.route('/submit', methods=['POST'])
@require_auth
@check_quota
def submit_analysis():
    """提交分析任务"""
    # 检查文件上传
    if 'file' not in request.files:
        return jsonify({'error': '未上传文件'}), 400

    file = request.files['file']
    if not file.filename or not file.filename.lower().endswith('.pdf'):
        return jsonify({'error': '只支持PDF文件'}), 400

    db = next(get_db())
    try:
        org_id = request.user.get('org_id')
        user_id = request.user.get('user_id')

        # 生成任务ID
        task_id = str(uuid.uuid4())

        # 创建报告记录
        report = Report(
            org_id=org_id,
            user_id=user_id,
            task_id=task_id,
            filename=file.filename,
            status='pending'
        )

        db.add(report)
        db.flush()  # 获取report.id

        # 注意：配额在AI分析成功后才扣减，失败则不扣费
        # 这样避免分析失败时的退款复杂性

        # 检查配额是否充足（不扣费，只检查）
        org = db.query(Organization).filter_by(id=org_id).first()
        if not org or org.quota_balance <= 0:
            return jsonify({'error': '配额不足，请联系管理员充值'}), 402

        # 保存文件到存储
        from config import load_config
        config = load_config()

        if config['storage']['type'] == 'local':
            storage_path = Path(config['storage']['local_path'])
            org_dir = storage_path / f"org-{org_id}" / task_id
            org_dir.mkdir(parents=True, exist_ok=True)

            pdf_path = org_dir / "original.pdf"
            file.save(str(pdf_path))

            report.pdf_path = str(pdf_path)

        db.commit()

        # 异步启动分析（通过消息队列或直接调用）
        # 这里简化处理，实际应该发送到消息队列
        start_analysis_async(report.id, task_id, str(pdf_path), org_id)

        return jsonify({
            'task_id': task_id,
            'report_id': report.id,
            'status': 'pending',
            'message': '分析任务已提交，请稍后查询结果'
        }), 201

    except Exception as e:
        db.rollback()
        return jsonify({'error': str(e)}), 500


def start_analysis_async(report_id, task_id, pdf_path, org_id):
    """异步启动分析任务"""
    # 在实际部署中，这里应该发送消息到RocketMQ
    # 开发环境可以直接调用
    try:
        from services.ai_analyzer import analyze_pdf

        # 更新状态
        db = next(get_db())
        report = db.query(Report).filter_by(id=report_id).first()

        if report:
            report.status = 'analyzing'
            db.commit()

        # 执行分析
        result = analyze_pdf(pdf_path, org_id, task_id)

        # 分析成功，扣减配额
        org = db.query(Organization).filter_by(id=org_id).first()
        old_balance = org.quota_balance
        new_balance = old_balance - 1
        org.quota_balance = new_balance

        quota = Quota(
            org_id=org_id,
            amount=-1,
            balance_after=new_balance,
            type='consume',
            description='论文分析配额消耗',
            related_report_id=report_id
        )

        db.add(quota)

        # 保存分析结果
        if report:
            report.status = 'awaiting_human'
            report.result_json = result
            report.model_used = result.get('model_used')

            # 创建AI分析结果记录
            ai_result = AIAnalysisResult(
                org_id=org_id,
                report_id=report_id,
                model_used=result.get('model_used'),
                raw_result=result.get('issues'),
                page_images=result.get('page_images')
            )

            db.add(ai_result)
            db.commit()

    except Exception as e:
        # 分析失败，不扣费
        db = next(get_db())
        report = db.query(Report).filter_by(id=report_id).first()

        if report:
            report.status = 'failed'
            report.error_message = str(e)
            db.commit()


@analysis_bp.route('/tasks/<task_id>', methods=['GET'])
@require_auth
def get_task_status(task_id):
    """查询任务状态"""
    db = next(get_db())
    try:
        org_id = request.user.get('org_id')

        report = db.query(Report).filter_by(
            task_id=task_id,
            org_id=org_id
        ).first()

        if not report:
            return jsonify({'error': '任务不存在'}), 404

        return jsonify({
            'task_id': report.task_id,
            'report_id': report.id,
            'status': report.status,
            'filename': report.filename,
            'created_at': report.created_at.isoformat(),
            'completed_at': report.completed_at.isoformat() if report.completed_at else None,
            'error_message': report.error_message
        })

    except Exception as e:
        return jsonify({'error': str(e)}), 500


@analysis_bp.route('/tasks/<task_id>/report', methods=['GET'])
@require_auth
def get_analysis_report(task_id):
    """获取AI分析报告"""
    db = next(get_db())
    try:
        org_id = request.user.get('org_id')

        report = db.query(Report).filter_by(
            task_id=task_id,
            org_id=org_id
        ).first()

        if not report:
            return jsonify({'error': '任务不存在'}), 404

        if report.status not in ['awaiting_human', 'human_done', 'finalized']:
            return jsonify({'error': '分析尚未完成'}), 400

        # 获取AI分析结果
        ai_result = db.query(AIAnalysisResult).filter_by(report_id=report.id).first()

        return jsonify({
            'task_id': report.task_id,
            'report_id': report.id,
            'status': report.status,
            'basic_info': report.result_json.get('basic_info') if report.result_json else {},
            'issues': ai_result.raw_result if ai_result else [],
            'overall_evaluation': report.result_json.get('overall_evaluation') if report.result_json else '',
            'model_used': report.model_used
        })

    except Exception as e:
        return jsonify({'error': str(e)}), 500


@analysis_bp.route('/usage-stats', methods=['GET'])
@require_auth
def get_usage_stats():
    """获取系统使用情况统计"""
    db = next(get_db())
    try:
        from datetime import datetime, timedelta

        # 获取当前时间和日期范围
        now = datetime.utcnow()
        today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        week_start = today_start - timedelta(days=today_start.weekday())
        month_start = today_start.replace(day=1)

        # 根据角色过滤
        user_role = request.user.get('role')
        user_org_id = request.user.get('org_id')

        if user_role == 'super_admin':
            # 超级管理员看全部数据
            query = db.query(Report)
        else:
            # 普通管理员只看本组织数据
            query = db.query(Report).filter_by(org_id=user_org_id)

        # 统计各时间段的任务数
        today_count = query.filter(Report.created_at >= today_start).count()
        week_count = query.filter(Report.created_at >= week_start).count()
        month_count = query.filter(Report.created_at >= month_start).count()

        return jsonify({
            'today': today_count,
            'week': week_count,
            'month': month_count
        })

    except Exception as e:
        return jsonify({'error': str(e)}), 500


@analysis_bp.route('/tasks/<task_id>/download/pdf', methods=['GET'])
@require_auth
def download_pdf(task_id):
    """下载PDF报告（仅限已完成人工审核的报告）"""
    db = next(get_db())
    try:
        org_id = request.user.get('org_id')

        report = db.query(Report).filter_by(
            task_id=task_id,
            org_id=org_id
        ).first()

        if not report:
            return jsonify({'error': '任务不存在'}), 404

        if report.status != 'finalized':
            return jsonify({'error': '报告尚未最终生成'}), 400

        if not report.pdf_path or not Path(report.pdf_path).exists():
            return jsonify({'error': 'PDF文件不存在'}), 404

        return send_file(
            report.pdf_path,
            as_attachment=True,
            download_name=f"{task_id}_report.pdf"
        )

    except Exception as e:
        return jsonify({'error': str(e)}), 500


@analysis_bp.route('/tasks/<task_id>/download/excel', methods=['GET'])
@require_auth
def download_excel(task_id):
    """下载Excel报告（仅限已完成人工审核的报告）"""
    db = next(get_db())
    try:
        org_id = request.user.get('org_id')

        report = db.query(Report).filter_by(
            task_id=task_id,
            org_id=org_id
        ).first()

        if not report:
            return jsonify({'error': '任务不存在'}), 404

        if report.status != 'finalized':
            return jsonify({'error': '报告尚未最终生成'}), 400

        if not report.excel_path or not Path(report.excel_path).exists():
            return jsonify({'error': 'Excel文件不存在'}), 404

        return send_file(
            report.excel_path,
            as_attachment=True,
            download_name=f"{task_id}_report.xlsx"
        )

    except Exception as e:
        return jsonify({'error': str(e)}), 500


@analysis_bp.route('/tasks', methods=['GET'])
@require_auth
def list_tasks():
    """获取任务列表"""
    db = next(get_db())
    try:
        org_id = request.user.get('org_id')
        page = request.args.get('page', 1, type=int)
        per_page = request.args.get('per_page', 20, type=int)
        status = request.args.get('status')

        query = db.query(Report).filter_by(org_id=org_id)

        if status:
            query = query.filter_by(status=status)

        total = query.count()
        reports = query.order_by(Report.created_at.desc())\
                       .offset((page - 1) * per_page)\
                       .limit(per_page)\
                       .all()

        return jsonify({
            'tasks': [
                {
                    'task_id': r.task_id,
                    'report_id': r.id,
                    'filename': r.filename,
                    'status': r.status,
                    'created_at': r.created_at.isoformat(),
                    'completed_at': r.completed_at.isoformat() if r.completed_at else None
                }
                for r in reports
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
