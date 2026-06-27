"""AI模型管理路由"""
from flask import Blueprint, request, jsonify
from functools import wraps
import requests
import time
from datetime import datetime
from models import get_db
from models.ai_model import AIModel
from models.user import User

ai_models_bp = Blueprint('ai_models', __name__)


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


@ai_models_bp.route('', methods=['GET'])
@require_super_admin
def list_models():
    """获取所有AI模型列表"""
    db = next(get_db())
    try:
        models = db.query(AIModel).order_by(AIModel.created_at.desc()).all()

        return jsonify({
            'models': [
                {
                    'id': m.id,
                    'name': m.name,
                    'provider': m.provider,
                    'model_id': m.model_id,
                    'is_active': m.is_active,
                    'supports_vision': m.supports_vision,
                    'max_tokens': m.max_tokens,
                    'description': m.description,
                    'last_tested_at': m.last_tested_at.isoformat() if m.last_tested_at else None,
                    'test_result': m.test_result
                }
                for m in models
            ]
        })

    except Exception as e:
        return jsonify({'error': str(e)}), 500


@ai_models_bp.route('', methods=['POST'])
@require_super_admin
def create_model():
    """创建新的AI模型配置"""
    data = request.get_json()

    required_fields = ['name', 'provider', 'model_id']
    for field in required_fields:
        if field not in data or not data[field]:
            return jsonify({'error': f'{field}不能为空'}), 400

    db = next(get_db())
    try:
        # 如果设置为激活，先取消其他激活状态
        if data.get('is_active'):
            db.query(AIModel).filter_by(is_active=True).update({'is_active': False})

        model = AIModel(
            name=data['name'],
            provider=data['provider'],
            model_id=data['model_id'],
            api_key=data.get('api_key', ''),
            api_endpoint=data.get('api_endpoint', ''),
            is_active=data.get('is_active', False),
            supports_vision=data.get('supports_vision', True),
            max_tokens=data.get('max_tokens', 4000),
            config=data.get('config', {}),
            description=data.get('description', '')
        )

        db.add(model)
        db.commit()

        return jsonify({
            'id': model.id,
            'name': model.name,
            'is_active': model.is_active
        }), 201

    except Exception as e:
        db.rollback()
        return jsonify({'error': str(e)}), 500


@ai_models_bp.route('/<int:model_id>', methods=['PUT'])
@require_super_admin
def update_model(model_id):
    """更新AI模型配置"""
    data = request.get_json()

    db = next(get_db())
    try:
        model = db.query(AIModel).filter_by(id=model_id).first()

        if not model:
            return jsonify({'error': '模型不存在'}), 404

        # 如果设置为激活，先取消其他激活状态
        if data.get('is_active') and not model.is_active:
            db.query(AIModel).filter_by(is_active=True).update({'is_active': False})

        # 更新字段
        if 'name' in data:
            model.name = data['name']
        if 'provider' in data:
            model.provider = data['provider']
        if 'model_id' in data:
            model.model_id = data['model_id']
        if 'api_key' in data:
            model.api_key = data['api_key']
        if 'api_endpoint' in data:
            model.api_endpoint = data['api_endpoint']
        if 'is_active' in data:
            model.is_active = data['is_active']
        if 'supports_vision' in data:
            model.supports_vision = data['supports_vision']
        if 'max_tokens' in data:
            model.max_tokens = data['max_tokens']
        if 'config' in data:
            model.config = data['config']
        if 'description' in data:
            model.description = data['description']

        db.commit()

        return jsonify({
            'id': model.id,
            'name': model.name,
            'is_active': model.is_active
        })

    except Exception as e:
        db.rollback()
        return jsonify({'error': str(e)}), 500


@ai_models_bp.route('/<int:model_id>', methods=['DELETE'])
@require_super_admin
def delete_model(model_id):
    """删除AI模型配置"""
    db = next(get_db())
    try:
        model = db.query(AIModel).filter_by(id=model_id).first()

        if not model:
            return jsonify({'error': '模型不存在'}), 404

        # 不允许删除当前激活的模型
        if model.is_active:
            return jsonify({'error': '不能删除当前激活的模型'}), 400

        db.delete(model)
        db.commit()

        return jsonify({'message': '模型已删除'})

    except Exception as e:
        db.rollback()
        return jsonify({'error': str(e)}), 500


@ai_models_bp.route('/<int:model_id>/activate', methods=['POST'])
@require_super_admin
def activate_model(model_id):
    """激活指定的AI模型"""
    db = next(get_db())
    try:
        # 先取消所有激活状态
        db.query(AIModel).filter_by(is_active=True).update({'is_active': False})

        # 激活指定模型
        model = db.query(AIModel).filter_by(id=model_id).first()
        if not model:
            return jsonify({'error': '模型不存在'}), 404

        model.is_active = True
        db.commit()

        return jsonify({
            'id': model.id,
            'name': model.name,
            'message': f'模型 {model.name} 已激活'
        })

    except Exception as e:
        db.rollback()
        return jsonify({'error': str(e)}), 500


@ai_models_bp.route('/<int:model_id>/test', methods=['POST'])
@require_super_admin
def test_model(model_id):
    """测试AI模型联通性"""
    db = next(get_db())
    try:
        model = db.query(AIModel).filter_by(id=model_id).first()

        if not model:
            return jsonify({'error': '模型不存在'}), 404

        # 根据provider进行不同的测试
        test_result = test_model_connection(model)

        # 更新测试结果
        model.last_tested_at = datetime.utcnow()
        model.test_result = test_result
        db.commit()

        if test_result.get('success'):
            return jsonify({
                'success': True,
                'message': '联通性测试成功',
                'response_time': test_result.get('response_time'),
                'details': test_result
            })
        else:
            return jsonify({
                'success': False,
                'message': '联通性测试失败',
                'error': test_result.get('error'),
                'details': test_result
            }), 400

    except Exception as e:
        return jsonify({'error': str(e)}), 500


@ai_models_bp.route('/active', methods=['GET'])
@require_auth
def get_active_model():
    """获取当前激活的AI模型配置"""
    db = next(get_db())
    try:
        model = db.query(AIModel).filter_by(is_active=True).first()

        if not model:
            return jsonify({'error': '没有激活的AI模型'}), 404

        return jsonify({
            'id': model.id,
            'name': model.name,
            'provider': model.provider,
            'model_id': model.model_id,
            'api_key': model.api_key,
            'api_endpoint': model.api_endpoint,
            'supports_vision': model.supports_vision,
            'max_tokens': model.max_tokens,
            'config': model.config
        })

    except Exception as e:
        return jsonify({'error': str(e)}), 500


def test_model_connection(model):
    """测试模型连接"""
    import time

    start_time = time.time()

    try:
        if model.provider == 'openrouter':
            return test_openrouter(model)
        elif model.provider == 'anthropic':
            return test_anthropic(model)
        elif model.provider == 'google':
            return test_google(model)
        elif model.provider == 'openai':
            return test_openai(model)
        else:
            return {
                'success': False,
                'error': f'未知的提供商: {model.provider}'
            }
    except Exception as e:
        return {
            'success': False,
            'error': str(e)
        }


def test_openrouter(model):
    """测试OpenRouter连接"""
    import openai

    client = openai.OpenAI(
        base_url=model.api_endpoint or "https://openrouter.ai/api/v1",
        api_key=model.api_key
    )

    start_time = time.time()
    response = client.chat.completions.create(
        model=model.model_id,
        messages=[{"role": "user", "content": "Hi"}],
        max_tokens=10
    )
    response_time = time.time() - start_time

    return {
        'success': True,
        'response_time': round(response_time * 1000, 2),
        'provider': 'openrouter',
        'model_response': response.choices[0].message.content if response.choices else None
    }


def test_anthropic(model):
    """测试Anthropic直接连接"""
    try:
        from anthropic import Anthropic

        client = Anthropic(api_key=model.api_key)

        start_time = time.time()
        response = client.messages.create(
            model=model.model_id,
            max_tokens=10,
            messages=[{"role": "user", "content": "Hi"}]
        )
        response_time = time.time() - start_time

        return {
            'success': True,
            'response_time': round(response_time * 1000, 2),
            'provider': 'anthropic',
            'model_response': response.content[0].text if response.content else None
        }
    except ImportError:
        return {
            'success': False,
            'error': '需要安装 anthropic 库: pip install anthropic'
        }
    except Exception as e:
        return {
            'success': False,
            'error': str(e)
        }


def test_google(model):
    """测试Google Gemini连接"""
    try:
        import google.generativeai as genai

        genai.configure(api_key=model.api_key)
        genai_model = genai.GenerativeModel(model.model_id)

        start_time = time.time()
        response = genai_model.generate_content("Hi")
        response_time = time.time() - start_time

        return {
            'success': True,
            'response_time': round(response_time * 1000, 2),
            'provider': 'google',
            'model_response': response.text[:100] if response else None
        }
    except ImportError:
        return {
            'success': False,
            'error': '需要安装 google-generativeai 库: pip install google-generativeai'
        }
    except Exception as e:
        return {
            'success': False,
            'error': str(e)
        }


def test_openai(model):
    """测试OpenAI连接"""
    import openai

    client = openai.OpenAI(
        api_key=model.api_key,
        base_url=model.api_endpoint or "https://api.openai.com/v1"
    )

    start_time = time.time()
    response = client.chat.completions.create(
        model=model.model_id,
        messages=[{"role": "user", "content": "Hi"}],
        max_tokens=10
    )
    response_time = time.time() - start_time

    return {
        'success': True,
        'response_time': round(response_time * 1000, 2),
        'provider': 'openai',
        'model_response': response.choices[0].message.content if response.choices else None
    }
