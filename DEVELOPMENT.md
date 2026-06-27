# 开发指南

## 开发环境配置

### Python版本
- Python 3.14+

### 方案选择

#### 方案1：传统 venv（推荐新手）
```bash
python -m venv venv
venv\Scripts\activate  # Windows
pip install -r requirements.txt
```

#### 方案2：使用 uv（推荐）
```bash
# 安装 uv
pip install uv

# 创建虚拟环境
uv venv

# 安装依赖（速度快）
uv pip install -r requirements.txt
```

## 项目结构

### 核心模块

| 模块 | 说明 |
|------|------|
| `app.py` | Flask主应用程序，路由注册 |
| `run.py` | 生产服务器启动器（Waitress） |
| `config.py` | 配置管理模块 |
| `models/` | SQLAlchemy数据模型 |
| `routes/` | Flask蓝图路由 |
| `services/` | 业务逻辑服务 |
| `templates/` | Jinja2 HTML模板 |
| `static/` | 静态资源（CSS/JS） |

### 数据模型

| 模型 | 说明 | 关键字段 |
|------|------|----------|
| `User` | 用户模型 | credit（配额余额） |
| `Organization` | 组织/高校模型 | code, name |
| `Quota` | 配额记录模型 | user_id, amount |
| `Report` | 论文报告模型 | task_id, status |
| `AIAnalysisResult` | AI分析结果 | raw_result |
| `HumanReview` | 人工审核结果 | review_data |

### 路由蓝图

| 蓝图 | 前缀 | 说明 |
|------|------|------|
| `auth_bp` | `/api/v1/auth` | 用户认证 |
| `users_bp` | `/api/v1/users` | 用户管理 |
| `quotas_bp` | `/api/v1/quotas` | 配额管理 |
| `analysis_bp` | `/api/v1/analysis` | 论文分析 |
| `human_review_bp` | `/api/v1/human-review` | 人工审核 |
| `org_bp` | `/api/v1/organizations` | 组织管理 |

## 开发规范

### API设计

#### 认证装饰器
```python
from routes.auth import verify_token

def require_auth(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        auth_header = request.headers.get('Authorization')
        if not auth_header or not auth_header.startswith('Bearer '):
            return jsonify({'error': '未提供认证Token'}), 401
        
        token = auth_header.split(' ')[1]
        try:
            payload = verify_token(token)
            request.user = payload
            return f(*args, **kwargs)
        except Exception as e:
            return jsonify({'error': str(e)}), 401
    return decorated_function
```

#### 权限检查
```python
def require_super_admin(f):
    @wraps(f)
    @require_auth
    def decorated_function(*args, **kwargs):
        if request.user.get('role') != 'super_admin':
            return jsonify({'error': '需要超级管理员权限'}), 403
        return f(*args, **kwargs)
    return decorated_function
```

### 前端开发

#### 静态资源结构
```
static/
├── css/
│   ├── style.css       # 通用样式
│   ├── auth.css        # 登录页面样式
│   ├── dashboard.css   # 工作台样式
│   └── review.css      # 审核页面样式
└── js/
    └── (按需添加JavaScript模块)
```

#### API调用
```javascript
const token = localStorage.getItem('token');

fetch('/api/v1/endpoint', {
    headers: {
        'Authorization': `Bearer ${token}`,
        'Content-Type': 'application/json'
    },
    body: JSON.stringify(data)
})
```

## 功能开发

### 最新功能（2026-06）

#### 用户级别配额管理
- 修改对象：`models/user.py`, `models/quota.py`
- 新增API：
  - `GET /api/v1/quotas/users` - 获取用户配额列表
  - `POST /api/v1/quotas/users/<user_id>/credit` - 给用户充值
  - `GET /api/v1/quotas/users/<user_id>/history` - 查看配额历史

#### 系统使用统计
- 新增API：`GET /api/v1/analysis/usage-stats`
- 返回：今日/本周/本月使用量

#### 教师工作台
- 页面：`/dashboard`
- 功能：上传PDF、查看待审核列表、开始审核、下载报告

#### 登录界面优化
- 页面：`/login`
- 移除组织代码输入（用户名全局唯一）
- 显示组织名称欢迎语

## 数据库迁移

### 添加用户配额字段
```bash
python migrations/add_user_credit.py
```

### 迁移内容
1. 在 `users` 表添加 `credit` 字段
2. 在 `quotas` 表添加 `user_id` 字段
3. 将现有组织配额分配给对应管理员

## 启动与调试

### 开发模式
```bash
python app.py
```

### 生产模式
```bash
python run.py
```

### 健康检查
```bash
curl http://localhost:8002/health
```

## 默认账号

| 用户名 | 密码 | 角色 | 组织 |
|--------|------|------|------|
| `superadmin` | `admin123` | 超级管理员 | 无属地 |
| `admin` | `admin` | 管理员 | 上海开放大学 |

## 测试

### API测试
```bash
# 登录获取token
curl -X POST http://localhost:8002/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"superadmin","password":"admin123"}'

# 使用token访问API
curl http://localhost:8002/api/v1/quotas/users \
  -H "Authorization: Bearer <token>"
```

### 前端测试
访问 http://localhost:8002/admin 或 http://localhost:8002/dashboard

## 常见问题

### JWT密钥警告
```
InsecureKeyLengthWarning: The HMAC key is 19 bytes long
```
解决：修改 `config.json` 中的 `jwt.secret_key` 为32字节以上。

### 数据库连接错误
检查 `config.json` 中的数据库配置是否正确。
