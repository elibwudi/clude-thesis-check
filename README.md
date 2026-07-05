# Cloud Thesis Check - 多租户SaaS论文审核系统

基于大语言模型的智能论文审核与质量评估平台，专为教育机构提供高效、准确的论文初核服务。

## 🎯 项目概述

**核心定位**: 学术论文AI辅助审核SaaS平台
**主要功能**: PDF论文上传 → AI智能分析（Claude 4.8 Opus）→ 教师手工确认 → 最终报告生成
**部署模式**: 阿里云Serverless架构 / 本地部署
**计费模式**: 按用户配额计费，管理员充值

## 🏗️ 技术架构

### 技术栈
```
前端层: HTML5 + CSS3 + JavaScript
Web框架: Flask 3.0+
生产服务器: Waitress (WSGI服务器)
AI模型: Claude 4.8 Opus (通过OpenRouter)
PDF处理: PyMuPDF + WeasyPrint
数据分析: pandas + openpyxl
数据库: SQLite (开发) / PostgreSQL (生产)
```

### 系统架构
```
Web前端 (登录/工作台/管理控制台)
     ↓
Flask API 网关
     ↓
业务服务层 (AI分析/报告生成/配额管理)
     ↓
数据库 + 文件存储
```

## 📋 工作流程

```
1. 用户登录
   - 超级管理员：全系统管理
   - 管理员：本组织用户和配额管理
   - 教师：上传论文、人工审核

2. 论文分析流程
   - 教师上传PDF → AI分析（Claude 4.8 Opus）
   - 生成分析报告 + 论文页面截图
   - 教师人工确认：采纳/修订后采纳/驳回/线下确认
   - 生成最终报告（PDF/Excel）

3. 配额管理
   - 管理员给用户充值配额
   - 每次分析消耗1个配额
```

## 🚀 快速开始

### 环境要求
- Python 3.14+

### 安装依赖
```bash
pip install -r requirements.txt
```

### 配置文件
复制 `config.example.json` 为 `config.json` 并配置。

### 初始化数据库
```bash
python scripts/init_db.py
```

### 启动服务器
```bash
python run.py
```

访问 http://localhost:8002

## 👥 系统用户

### 默认账号

| 用户名 | 密码 | 角色 | 说明 |
|--------|------|------|------|
| `superadmin` | `admin123` | 超级管理员 | 全系统管理，无属地限制 |
| `admin` | `admin` | 管理员 | 上海开放大学管理员 |

### 角色权限

| 角色 | 权限范围 |
|------|----------|
| **super_admin** | 全系统用户管理、配额管理、使用统计查看 |
| **admin** | 本组织用户管理、配额管理 |
| **teacher** | 上传论文、人工审核、报告生成 |
| **student** | （预留） |

## 📚 核心功能模块

### 1. 用户认证
- 登录页面：`/login`
- 用户名+密码认证
- JWT Token会话管理
- 角色权限控制

### 2. 教师工作台
- 访问地址：`/dashboard`
- 功能：
  - 上传PDF论文进行AI分析
  - 查看待审核论文列表
  - 逐项确认AI分析结果
  - 生成并下载最终报告
- 欢迎语：显示"欢迎，来自 XX高校 的导师"

### 3. 系统管理控制台
- 访问地址：`/admin`
- 统计卡片：用户总数、今日使用、本周使用、本月使用
- 功能菜单：
  - **用户管理**：创建/编辑/删除用户
  - **配额管理**：给用户充值配额、查看配额历史
  - **任务列表**：查看所有分析任务

### 4. 配额管理（用户级别）
- 管理员可给具体用户充值 credit
- 每次AI分析消耗1个配额
- 支持查看配额变更历史
- API：`/api/v1/quotas/users/<user_id>/credit`

### 5. AI分析
- Claude 4.8 Opus多模态分析
- 支持文本+图像双重分析
- 自动提取问题页面截图
- 按GB/T 7713.1-2025标准审核

### 6. 人工审核
- 查看AI分析结果
- 5种决策：采纳/修订后采纳/驳回/线下确认/待处理
- 可编辑AI结果（分类、严重程度、位置、描述、建议）
- 论文截图展示

### 7. 报告生成
- 最终报告包含论文截图
- 只包含确认后采纳的内容
- PDF/Excel多格式导出

## 🔐 多租户数据隔离

### 隔离机制

1. **数据库层**: 所有表包含 `org_id` 字段，查询自动过滤
2. **应用层**: JWT Token包含用户角色和组织信息
3. **权限层**: 超级管理员可访问全部数据，普通用户只能访问本组织数据

## 🌐 访问地址

| 页面 | URL | 说明 |
|------|-----|------|
| 首页 | `/` | 自动检测登录状态并跳转 |
| 登录 | `/login` | 用户登录界面 |
| 教师工作台 | `/dashboard` | 教师论文审核工作台 |
| 管理控制台 | `/admin` | 系统管理界面 |

## 📊 API端点

### 认证
- `POST /api/v1/auth/login` - 用户登录
- `GET /api/v1/auth/me` - 获取当前用户信息

### 配额管理
- `GET /api/v1/quotas/balance` - 查询当前用户配额
- `GET /api/v1/quotas/users` - 获取用户列表及配额
- `POST /api/v1/quotas/users/<user_id>/credit` - 给用户增加配额
- `GET /api/v1/quotas/users/<user_id>/history` - 查看用户配额历史

### 论文分析
- `POST /api/v1/analysis/submit` - 提交分析任务
- `GET /api/v1/analysis/tasks` - 获取任务列表
- `GET /api/v1/analysis/usage-stats` - 获取系统使用情况统计
- `GET /api/v1/analysis/tasks/<task_id>` - 查询任务状态
- `GET /api/v1/analysis/tasks/<task_id>/download/pdf` - 下载PDF报告
- `GET /api/v1/analysis/tasks/<task_id>/download/excel` - 下载Excel报告

### 人工审核
- `GET /api/v1/human-review/<task_id>` - 获取人工审核界面数据
- `POST /api/v1/human-review/<task_id>` - 提交人工审核
- `GET /api/v1/human-review/<task_id>/final` - 获取最终报告

## 🛠️ 项目结构

```
clude-thesis-check/
├── app.py                  # Flask主应用程序
├── run.py                  # 生产服务器启动器
├── config.py               # 配置管理
├── config.json             # 配置文件
├── requirements.txt        # 依赖清单
│
├── models/                 # 数据模型
│   ├── base.py             # 基础模型
│   ├── organization.py     # 组织模型
│   ├── user.py             # 用户模型（含credit字段）
│   ├── quota.py            # 配额模型（含user_id字段）
│   ├── report.py           # 报告模型
│   ├── ai_analysis.py      # AI分析结果模型
│   └── human_review.py     # 人工审核模型
│
├── routes/                 # 路由模块
│   ├── auth.py             # 认证路由
│   ├── organizations.py    # 组织管理路由
│   ├── users.py            # 用户管理路由
│   ├── quotas.py           # 配额管理路由
│   ├── analysis.py         # 论文分析路由
│   └── human_review.py     # 人工审核路由
│
├── services/               # 业务服务
│   ├── ai_analyzer.py      # AI分析服务
│   ├── final_report.py     # 最终报告生成
│   └── page_image.py       # PDF页面截图
│
├── templates/              # HTML模板
│   ├── base.html           # 基础模板
│   ├── index.html          # 首页
│   ├── login.html          # 登录页面
│   ├── teacher_dashboard.html  # 教师工作台
│   ├── admin.html          # 管理控制台
│   └── human_review.html   # 人工审核页面
│
├── static/                 # 静态资源
│   ├── css/
│   │   ├── style.css       # 通用样式
│   │   ├── auth.css        # 认证页面样式
│   │   ├── dashboard.css   # 工作台样式
│   │   └── review.css      # 审核页面样式
│   └── js/                 # JavaScript文件
│
├── scripts/                # 工具脚本
├── storage/                # 文件存储目录
├── logs/                   # 日志目录
├── migrations/             # 数据库迁移
│   └── add_user_credit.py # 用户配额迁移脚本
│
└── thesis_check.db         # SQLite数据库（开发）
```

## 📄 许可证

MIT License

## 🚀 部署方案

针对系统的季节性负载特征（学期末前 2 个月峰值，平时几乎无使用量），设计了基于 Cloudflare + Vercel 的低成本部署方案。

详细部署方案请参阅：[deployment-plan.md](deployment-plan.md)

### 成本优化亮点

- **淡季成本**：~$0.15/月（几乎为 0）
- **高峰自动扩容**：季节检测 + 自动切换
- **年度总成本**：$500-900（比传统方案节省 60-75%）

### 架构概览

```
┌──────────────────────────────────────────────────────────────────────┐
│                        前端层 (Vercel)                                │
│  React/Next.js (SSG + ISR) → 静态资源 CDN → 报告下载 (R2)            │
└──────────────────────────────────────────────────────────────────────┘
                                    ↓
┌──────────────────────────────────────────────────────────────────────┐
│                      API 层 (Cloudflare Workers)                     │
│  上传处理 → 分析任务 → 报告生成                                       │
└──────────────────────────────────────────────────────────────────────┘
                                    ↓
┌──────────────────────────────────────────────────────────────────────┐
│                        数据层                                         │
│  D1 数据库 + KV 存储 + R2 对象存储                                   │
└──────────────────────────────────────────────────────────────────────┘
                                    ↓
┌──────────────────────────────────────────────────────────────────────┐
│                      AI 处理层                                        │
│  LLM 提供商（淡季极少调用，高峰批量处理）                             │
└──────────────────────────────────────────────────────────────────────┘
```
