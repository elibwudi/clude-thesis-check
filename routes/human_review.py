"""人工审核路由"""
from flask import Blueprint, request, jsonify, render_template, send_file
from functools import wraps
from pathlib import Path
from datetime import datetime
from models import get_db
from models.report import Report
from models.ai_analysis import AIAnalysisResult
from models.human_review import HumanReview

human_review_bp = Blueprint('human_review', __name__)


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


def require_teacher(f):
    """教师权限装饰器"""
    @wraps(f)
    @require_auth
    def decorated_function(*args, **kwargs):
        if request.user.get('role') not in ['admin', 'teacher', 'super_admin']:
            return jsonify({'error': '需要教师或管理员权限'}), 403
        return f(*args, **kwargs)

    return decorated_function


@human_review_bp.route('/<task_id>', methods=['GET'])
@require_teacher
def get_human_review(task_id):
    """获取人工审核界面数据"""
    db = next(get_db())
    try:
        org_id = request.user.get('org_id')

        report = db.query(Report).filter_by(
            task_id=task_id,
            org_id=org_id
        ).first()

        if not report:
            return jsonify({'error': '任务不存在'}), 404

        if report.status != 'awaiting_human':
            return jsonify({'error': '该任务不等待人工审核'}), 400

        # 获取AI分析结果
        ai_result = db.query(AIAnalysisResult).filter_by(report_id=report.id).first()

        # 获取已有的人工审核
        human = db.query(HumanReview).filter_by(report_id=report.id).first()

        # 构建问题列表
        issues = []
        if ai_result and ai_result.raw_result:
            for idx, issue in enumerate(ai_result.raw_result, 1):
                issue_id = issue.get('issue_id', f'ISSUE_{idx:03d}')

                # 如果已有审核，使用审核后的值
                final_issue = issue.copy()
                if human and human.review_data:
                    for decision in human.review_data.get('decisions', []):
                        if decision.get('item_id') == issue_id:
                            final_issue.update({
                                'category': decision.get('category', issue.get('category')),
                                'severity': decision.get('severity', issue.get('severity')),
                                'location': decision.get('location', issue.get('location')),
                                'description': decision.get('description', issue.get('description')),
                                'suggestion': decision.get('suggestion', issue.get('suggestion')),
                                'decision': decision.get('decision', 'pending'),
                                'note': decision.get('note', '')
                            })
                            break

                # 添加截图信息
                if ai_result.page_images:
                    page_num = extract_page_number(final_issue.get('location', ''))
                    if page_num:
                        final_issue['image_filename'] = f"page_{page_num:03d}.png"
                        final_issue['page_number'] = page_num

                issues.append(final_issue)

        return jsonify({
            'task_id': task_id,
            'report_id': report.id,
            'filename': report.filename,
            'reviewer': human.reviewer_name if human else '',
            'issues': issues,
            'basic_info': report.result_json.get('basic_info') if report.result_json else {}
        })

    except Exception as e:
        return jsonify({'error': str(e)}), 500


def extract_page_number(location_text: str) -> int:
    """从位置文本中提取页码"""
    import re
    if not location_text:
        return 0

    patterns = [
        r"第\s*(\d+)\s*页",
        r"page\s*(\d+)",
        r"(\d+)页"
    ]

    for pattern in patterns:
        match = re.search(pattern, str(location_text), flags=re.IGNORECASE)
        if match:
            try:
                return int(match.group(1))
            except ValueError:
                continue

    return 0


@human_review_bp.route('/<task_id>', methods=['POST'])
@require_teacher
def submit_human_review(task_id):
    """提交人工审核"""
    data = request.get_json()

    reviewer = data.get('reviewer', '').strip()
    if not reviewer or reviewer.lower() == 'admin':
        return jsonify({'error': '请填写真实姓名，不能留空或使用admin'}), 400

    decisions = data.get('decisions', [])

    db = next(get_db())
    try:
        org_id = request.user.get('org_id')
        user_id = request.user.get('user_id')

        report = db.query(Report).filter_by(
            task_id=task_id,
            org_id=org_id
        ).first()

        if not report:
            return jsonify({'error': '任务不存在'}), 404

        if report.status != 'awaiting_human' and report.status != 'human_incomplete':
            return jsonify({'error': '该任务状态不允许审核'}), 400

        # 检查是否有未完成的问题
        incomplete = [d for d in decisions if d.get('decision') in ['pending', 'offline']]

        # 获取或创建人工审核记录
        human = db.query(HumanReview).filter_by(report_id=report.id).first()

        review_data = {
            'decisions': decisions
        }

        if human:
            # 更新现有记录
            human.reviewer_name = reviewer
            human.reviewer_id = user_id
            human.review_data = review_data
            human.status = 'incomplete' if incomplete else 'completed'

            if not incomplete:
                human.reviewed_at = datetime.utcnow()

                # 更新报告状态
                report.status = 'human_done'
            else:
                report.status = 'human_incomplete'

        else:
            # 创建新记录
            human = HumanReview(
                org_id=org_id,
                report_id=report.id,
                reviewer_id=user_id,
                reviewer_name=reviewer,
                review_data=review_data,
                status='incomplete' if incomplete else 'completed'
            )

            if not incomplete:
                human.reviewed_at = datetime.utcnow()
                report.status = 'human_done'
            else:
                report.status = 'human_incomplete'

            db.add(human)

        db.commit()

        if incomplete:
            return jsonify({
                'message': f'仍有 {len(incomplete)} 个问题未完成最终处理',
                'incomplete_count': len(incomplete),
                'status': 'incomplete'
            })

        return jsonify({
            'message': '人工审核已完成',
            'status': 'completed',
            'next_step': '生成最终报告'
        })

    except Exception as e:
        db.rollback()
        return jsonify({'error': str(e)}), 500


@human_review_bp.route('/<task_id>/final', methods=['GET'])
@require_teacher
def get_final_report(task_id):
    """获取最终报告"""
    db = next(get_db())
    try:
        org_id = request.user.get('org_id')

        report = db.query(Report).filter_by(
            task_id=task_id,
            org_id=org_id
        ).first()

        if not report:
            return jsonify({'error': '任务不存在'}), 404

        if report.status != 'human_done' and report.status != 'finalized':
            return jsonify({'error': '请先完成人工审核'}), 400

        # 获取人工审核
        human = db.query(HumanReview).filter_by(report_id=report.id).first()

        if not human:
            return jsonify({'error': '人工审核不存在'}), 404

        # 检查是否有未完成的问题
        incomplete = [d for d in human.review_data.get('decisions', [])
                      if d.get('decision') in ['pending', 'offline']]

        if incomplete:
            return jsonify({'error': f'仍有 {len(incomplete)} 个问题未完成最终处理'}), 400

        # 构建最终报告
        from services.final_report import build_final_report

        case_dir = Path(report.pdf_path).parent
        final_report = build_final_report(case_dir, task_id)

        # 更新报告状态
        report.status = 'finalized'
        db.commit()

        return jsonify(final_report)

    except Exception as e:
        return jsonify({'error': str(e)}), 500


@human_review_bp.route('/<task_id>/page-image/<filename>', methods=['GET'])
@require_teacher
def get_page_image(task_id, filename):
    """获取页面截图"""
    db = next(get_db())
    try:
        org_id = request.user.get('org_id')

        report = db.query(Report).filter_by(
            task_id=task_id,
            org_id=org_id
        ).first()

        if not report:
            return jsonify({'error': '任务不存在'}), 404

        # 构建图片路径
        case_dir = Path(report.pdf_path).parent
        image_path = case_dir / "page_images" / filename

        if not image_path.exists():
            return jsonify({'error': '图片不存在'}), 404

        return send_file(image_path, mimetype='image/png')

    except Exception as e:
        return jsonify({'error': str(e)}), 500
