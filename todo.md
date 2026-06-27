  
公有云部署方案 - 阿里云Serverless + 代理访问OpenRouter

 背景

 当前系统需要部署到阿里云Serverless平台，面临以下挑战：
 1. 直接访问OpenRouter被拒绝 - Serverless环境网络限制
 2. 某些关键模型访问受限 - 需要通过代理中转
 3. 需要确保生产环境稳定性 - 添加重试、超时等机制

 阿里云解决方案概览

 推荐方案：SAE + API网关/AI网关

 ┌─────────────────────────────────────────────────────────────────┐
 │                        阿里云 VPC                               │
 │                                                                  │
 │  ┌─────────────────────────────────────────────────────────┐   │
 │  │              SAE (Serverless App Engine)                │   │
 │  │                                                          │   │
 │  │  ┌──────────────────────────────────────────────────┐  │   │
 │  │  │        Flask应用 (论文审核系统)                     │  │   │
 │  │  │  - 多租户管理                                       │  │   │
 │  │  │  - PDF处理                                        │  │   │
 │  │  │  - AI模型调用                                     │  │   │
 │  │  └───────────────────┬──────────────────────────────┘  │   │
 │  │                      │                                  │   │
 │  └──────────────────────┼──────────────────────────────────┘   │
 │                          │                                       │
 │                          │ VPC内网调用                            │
 │                          ↓                                       │
 │  ┌─────────────────────────────────────────────────────────┐   │
 │  │        阿里云 API网关 / AI网关 (可选代理)               │   │
 │  │                                                          │   │
 │  │  - 统一AI流量入口                                        │   │
 │  │  - 多模型代理                                           │   │
 │  │  - 安全防护                                             │   │
 │  │  - Token计量                                            │   │
 │  └──────────────────────┬──────────────────────────────────┘   │
 │                          │                                       │
 │                          │ HTTPS代理/外网访问                    │
 │                          ↓                                       │
 │  ┌─────────────────────────────────────────────────────────┐   │
 │  │                     Internet                            │   │
 │  │                                                          │   │
 │  │  ┌────────────────────────────────────────────────┐   │   │
 │  │  │           OpenRouter API                          │   │   │
 │  │  │  - Claude 4.8 Opus                               │   │   │
 │  │  │  - Gemini Flash                                   │   │   │
 │  │  │  - 其他模型                                       │   │   │
 │  │  └────────────────────────────────────────────────┘   │   │
 │  │                                                          │   │
 │  └──────────────────────────────────────────────────────┘   │
 │                                                                  │
 └─────────────────────────────────────────────────────────────────┘

 阿里云产品选型

 ┌────────────────┬────────────────────┬──────────────────────────────────┐
 │      产品      │        用途        │               优势               │
 ├────────────────┼────────────────────┼──────────────────────────────────┤
 │ SAE            │ Serverless应用托管 │ 无需修改代码、秒级部署、自动弹性 │
 ├────────────────┼────────────────────┼──────────────────────────────────┤
 │ API网关/AI网关 │ AI流量代理         │ 统一管理、安全防护、Token计量    │
 ├────────────────┼────────────────────┼──────────────────────────────────┤
 │ VPC            │ 网络隔离           │ 安全、可控的网络环境             │
 ├────────────────┼────────────────────┼──────────────────────────────────┤
 │ NAT网关        │ 外网访问           │ 提供稳定的公网访问能力           │
 ├────────────────┼────────────────────┼──────────────────────────────────┤
 │ RDS MySQL      │ 生产数据库         │ 高可用、自动备份                 │
 ├────────────────┼────────────────────┼──────────────────────────────────┤
 │ OSS            │ 文件存储           │ 海量存储、CDN加速                │
 └────────────────┴────────────────────┴──────────────────────────────────┘

 当前系统架构分析

 AI调用流程

 用户上传PDF → routes/analysis.py
     ↓
 services/ai_analyzer.py → analyze_pdf()
     ↓
 get_active_model() → 从数据库获取激活模型
     ↓
 call_ai_analysis() → 分发到具体provider
     ↓
 call_openrouter/call_anthropic/call_google/call_openai()
     ↓
 解析JSON响应 → 返回结果

 当前缺失的关键功能

 - ❌  无HTTP代理支持
 - ❌  无重试机制
 - ❌  无超时控制
 - ❌  无连接池管理
 - ❌  无错误分类处理

 解决方案设计

 方案一：SAE部署 + NAT网关代理（推荐）

 架构设计

 ┌─────────────────────────────────────────────────────────────┐
 │                    阿里云 Serverless 环境                      │
 │                                                              │
 │  ┌──────────────────────────────────────────────────────┐   │
 │  │            SAE 应用 (Flask论文审核系统)                │   │
 │  │                                                        │   │
 │  │  - 自动弹性伸缩 (0-10实例)                              │   │
 │  │  - 按量付费                                            │   │
 │  │  - 无需运维                                            │   │
 │  │  - 支持环境变量配置                                     │   │
 │  └────────────────────┬───────────────────────────────────┘   │
 │                          │                                    │
 │                          │ HTTP代理配置                        │
 │                          ↓                                    │
 │  ┌──────────────────────────────────────────────────────┐   │
 │  │              NAT网关 (SNAT规则)                       │   │
 │  │                                                        │   │
 │  │  - 绑定EIP提供公网访问                                │   │
 │  │  - 通过SNAT规则访问外网                               │   │
 │  │  - 带宽按使用量计费                                    │   │
 │  └────────────────────┬───────────────────────────────────┘   │
 │                          │                                    │
 │                          │ 通过NAT访问                         │
 │                          ↓                                    │
 │  ┌──────────────────────────────────────────────────────┐   │
 │  │                 Internet                               │   │
 │  │                                                        │   │
 │  │  ┌────────────────────────────────────────────────┐  │   │
 │  │  │          OpenRouter API                          │  │   │
 │  │  │  https://openrouter.ai/api/v1                    │  │   │
 │  │  └────────────────────────────────────────────────┘  │   │
 │  └────────────────────────────────────────────────────┘   │
 │                                                              │
 └─────────────────────────────────────────────────────────────┘

 代理配置方式

 方式1: NAT网关 + 代理服务器（推荐）
 # 在SAE应用中配置环境变量
 HTTP_PROXY=http://proxy-server-ip:8080
 HTTPS_PROXY=http://proxy-server-ip:8080
 NO_PROXY=localhost,127.0.0.1,*.aliyuncs.com

 方式2: 阿里云AI网关
 # 使用阿里云AI网关作为代理
 AI_GATEWAY_ENDPOINT=https://ai-gateway.cn-hangzhou.aliyuncs.com
 # AI网关内部配置OpenRouter作为后端服务

 方式3: 函数计算 + 专用代理
 # 部署一个代理函数到FC
 PROXY_FUNCTION_ENDPOINT=https://xxx.cn-hangzhou.fc.aliyuncs.com
 # FC函数配置有固定公网IP或EIP

 实现要点

 1. 代理配置优先级
 环境变量 (最高) → 模型配置中的代理 → 系统默认配置

 2. 支持的代理方式
 - HTTP/HTTPS 代理（Squid、Nginx等）
 - SOCKS5 代理
 - 云厂商内网代理（如阿里云VPC内网代理）

 3. 修改的核心文件
 - services/ai_analyzer.py - 添加代理支持
 - config.py - 添加代理配置项
 - requirements.txt - 添加代理相关依赖

 方案二：SAE + 阿里云AI网关（企业级）

 架构设计

 ┌───────────────────────────────────────────────────────────────┐
 │                    阿里云 VPC 环境                             │
 │                                                                │
 │  ┌────────────────────────────────────────────────────────┐   │
 │  │            SAE 应用 (论文审核系统)                        │   │
 │  │                                                          │   │
 │  │  ┌──────────────────────────────────────────────────┐  │   │
 │  │  │           Flask应用实例                             │  │   │
 │  │  │                                                    │  │   │
 │  │  │  - 接收PDF上传                                      │  │   │
 │  │  │  - 调用AI分析                                      │  │   │
 │  │  │  - 返回审核报告                                    │  │   │
 │  │  └─────────────┬──────────────────────────────────────┘  │   │
 │  │                │                                          │   │
 │  └────────────────┼──────────────────────────────────────────┘   │
 │                   │                                              │
 │                   │ VPC内网调用                                   │
 │                   ↓                                              │
 │  ┌────────────────────────────────────────────────────────────┐ │
 │  │              阿里云 AI网关                                   │ │
 │  │                                                            │ │
 │  │  ┌────────────────────────────────────────────────────┐  │ │
 │  │  │         Model API 管理                               │  │ │
 │  │  │                                                     │  │ │
 │  │  │  - 配置OpenRouter模型                              │  │ │
 │  │  │  - 配置备用模型                                     │  │ │
 │  │  │  - 设置认证密钥                                     │  │ │
 │  │  │  - 配置Fallback策略                                 │  │ │
 │  │  └────────────────────────────────────────────────────┘  │ │
 │  │                                                            │ │
 │  │  ┌────────────────────────────────────────────────────┐  │ │
 │  │  │         AI流量管理                                   │  │ │
 │  │  │                                                     │  │ │
 │  │  │  - 限流控制                                         │  │ │
 │  │  │  - 负载均衡                                         │  │ │
 │  │  │  - 重试机制                                         │  │ │
 │  │  │  - 安全防护                                         │  │ │
 │  │  └────────────────────────────────────────────────────┘  │ │
 │  └──────────────────────────────┬─────────────────────────────┘
 │                                │                                │
 │                                │ 通过网关统一出口                  │
 │                                ↓                                │
 │  ┌────────────────────────────────────────────────────────────┐ │
 │  │                       Internet                            │ │
 │  │                                                            │ │
 │  │  ┌──────────────────────┐  ┌──────────────────────┐       │ │
 │  │  │   OpenRouter         │  │   备用模型            │       │ │
 │  │  │   (主AI服务)          │  │   (本地/其他)         │       │ │
 │  │  └──────────────────────┘  └──────────────────────┘       │ │
 │  └────────────────────────────────────────────────────────────┘ │
 │                                                                  │
 └──────────────────────────────────────────────────────────────────┘

 AI网关配置优势

 1. 统一流量管理
 - 所有AI请求通过AI网关
 - 可以监控和统计每个模型的调用情况
 - Token级别的精确计量

 2. 多模型Fallback
 {
   "models": [
     {
       "name": "claude-opus",
       "provider": "openrouter",
       "endpoint": "https://openrouter.ai/api/v1",
       "weight": 70
     },
     {
       "name": "gemini-flash",
       "provider": "openrouter",
       "endpoint": "https://openrouter.ai/api/v1",
       "weight": 30
     }
   ],
   "fallback": {
     "enabled": true,
     "max_retries": 3
   }
 }

 3. 安全防护
 - API密钥在网关层管理，应用层不暴露
 - 支持IP白名单、签名验证
 - 防止API滥用和攻击

 详细实现计划

 第一阶段：核心代理支持（必须）

 1.1 修改 services/ai_analyzer.py

 添加代理配置获取函数
 def get_proxy_config(model: AIModel) -> dict:
     """获取代理配置，优先级：环境变量 > 模型配置 > 系统配置"""
     import os
     import config

     # 优先使用环境变量（SAE部署方式）
     http_proxy = os.environ.get('HTTP_PROXY') or os.environ.get('http_proxy')
     https_proxy = os.environ.get('HTTPS_PROXY') or os.environ.get('https_proxy')

     # 其次使用模型配置（从数据库读取）
     if not http_proxy and model.config:
         proxy_cfg = model.config.get('proxy', {})
         http_proxy = proxy_cfg.get('http')
         https_proxy = proxy_cfg.get('https')

     # 最后使用系统配置
     if not http_proxy:
         cfg = config.load_config()
         proxy_cfg = cfg.get('proxy', {})
         http_proxy = proxy_cfg.get('http')
         https_proxy = proxy_cfg.get('https')

     if http_proxy or https_proxy:
         return {'http': http_proxy, 'https': https_proxy}
     return None

 修改OpenRouter调用函数，添加代理支持
 def call_openrouter(model: AIModel, text_content: str, page_images: List[Dict]) -> Dict:
     import openai
     import httpx

     proxy = get_proxy_config(model)

     client = openai.OpenAI(
         base_url=model.api_endpoint or "https://openrouter.ai/api/v1",
         api_key=model.api_key,
         http_client=httpx.Client(
             proxies=proxy if proxy else None,
             timeout=httpx.Timeout(60.0, connect=10.0)
         )
     )

     return call_openai_format(client, model.model_id, text_content, page_images, model.max_tokens)

 同样的修改应用到其他provider函数：
 - call_anthropic()
 - call_google()
 - call_openai()

 1.2 修改 config.py

 添加默认代理和重试配置
 def get_default_config():
     return {
         # ... 现有配置 ...

         # 新增代理配置
         "proxy": {
             "enabled": False,
             "http": None,
             "https": None,
             "no_proxy": ["localhost", "127.0.0.1", "*.aliyuncs.com"]
         },

         # 新增重试配置
         "retry": {
             "enabled": True,
             "max_attempts": 3,
             "backoff_factor": 2,
             "retry_on_status": [429, 500, 502, 503, 504]
         },

         # 新增超时配置
         "timeout": {
             "connect": 10,
             "read": 120,
             "total": 300
         }
     }

 1.3 更新 requirements.txt

 添加HTTP代理和重试支持依赖
 httpx>=0.27.0          # 支持代理的HTTP客户端
 tenacity>=8.2.0         # 重试机制库

 第二阶段：SAE部署准备

 2.1 创建 sae.yaml 配置文件

 # SAE部署配置
 Metadata:
   Name: thesis-check-system
   Description: 学位论文AI初核系统
   Namespace: default

   # 应用配置
   Applications:
     - Name: thesis-check
       CPU: 2
       Memory: 4Gi
       Instances: 1

       # 环境变量
       Env:
         - Name: HTTP_PROXY
           Value: "{{ .Values.proxy.http }}"
         - Name: HTTPS_PROXY
           Value: "{{ .Values.proxy.https }}"
         - Name: NO_PROXY
           Value: "localhost,127.0.0.1,*.aliyuncs.com"

       # 存储挂载
       Volumes:
         - Name: storage
           Type: NFS
           MountPath: /app/storage

       # 健康检查
       HealthCheck:
         HTTP:
           Port: 8002
           Path: /health
           InitialDelay: 10
           Period: 30

 2.2 创建 .env.example 文件

 # 数据库配置（SAE推荐使用RDS）
 DATABASE_TYPE=mysql
 DATABASE_HOST=rds-mysql-address.aliyuncs.com
 DATABASE_PORT=3306
 DATABASE_NAME=thesis_check
 DATABASE_USER=thesis_check
 DATABASE_PASSWORD=your_password

 # 存储配置（SAE推荐使用OSS）
 STORAGE_TYPE=oss
 OSS_ACCESS_KEY=your_access_key
 OSS_SECRET_KEY=your_secret_key
 OSS_BUCKET=thesis-check-storage
 OSS_ENDPOINT=oss-cn-hangzhou.aliyuncs.com

 # 代理配置（通过NAT网关或代理服务器）
 HTTP_PROXY=http://proxy-server-ip:8080
 HTTPS_PROXY=http://proxy-server-ip:8080
 NO_PROXY=localhost,127.0.0.1,*.aliyuncs.com

 # JWT密钥
 JWT_SECRET_KEY=your_jwt_secret_key

 # AI模型配置（可选，也可以通过管理界面配置）
 OPENROUTER_API_KEY=your_openrouter_key

 2.3 修改 run.py 支持SAE环境

 import os
 from waitress import serve
 from app import app

 if __name__ == '__main__':
     # SAE环境从环境变量读取端口
     port = int(os.environ.get('PORT', 8002))
     host = os.environ.get('HOST', '0.0.0.0')

     # 生产模式关闭debug
     debug = os.environ.get('DEBUG', 'False').lower() == 'true'

     serve(app, host=host, port=port, threads=8)

 第三阶段：SAE部署步骤

 3.1 创建SAE应用

 1. 登录阿里云SAE控制台
   - 访问：https://sae.console.aliyun.com
   - 选择区域：华东1（杭州）或根据业务选择
 2. 创建应用
   - 应用类型：选择"从代码包部署"或"从镜像部署"
   - 运行环境：选择"Python 3.11"
   - 实例规格：建议2核4GB（根据实际调优）
 3. 配置环境变量
 # 在SAE应用设置 -> 环境变量中添加
 HTTP_PROXY=http://your-proxy-server:8080
 HTTPS_PROXY=http://your-proxy-server:8080
 NO_PROXY=localhost,127.0.0.1,*.aliyuncs.com
 4. 配置VPC和安全组
   - 创建或选择VPC
   - 配置安全组规则：入站开放8002端口
   - 配置SNAT规则访问外网（通过NAT网关）

 3.2 部署代码到SAE

 方式1: 通过控制台上传代码包
 # 打包代码
 zip -r thesis-check.zip . -x "*.pyc" "__pycache__/*" ".git/*"

 # 在SAE控制台上传代码包

 方式2: 通过阿里云CLI部署
 # 安装阿里云CLI
 wget https://aliyuncli.alicdn.com/aliyun-cli-linux-latest-amd64.tgz
 tar -xzf aliyun-cli-linux-latest-amd64.tgz
 sudo mv aliyun /usr/local/bin/

 # 配置认证
 aliyun configure

 # 部署到SAE
 aliyun sae UpdateApplication \
   --ApplicationId your-app-id \
   --PackageName thesis-check.zip

 方式3: 通过Serverless Devs部署
 # 安装Serverless Devs
 npm install -g @serverless-devs/s

 # 配置s.yaml
 s config add

 # 部署
 s deploy

 第四阶段：阿里云AI网关集成（可选）

 4.1 创建AI网关

 1. 在API网关控制台创建AI网关
   - 选择"云原生API网关"或"AI网关"
   - 配置后端服务地址（如果使用函数计算作为代理）
 2. 配置模型API
 {
   "apiName": "claude-opus",
   "provider": "openrouter",
   "endpoint": "https://openrouter.ai/api/v1/chat/completions",
   "auth": {
     "type": "custom",
     "apiKey": "your-openrouter-key"
   },
   "model": "anthropic/claude-4.8-opus"
 }
 3. 在应用中调用AI网关
 # services/ai_analyzer.py
 def call_openrouter_via_gateway(model, text_content, page_images):
     gateway_endpoint = os.environ.get('AI_GATEWAY_ENDPOINT')
     if gateway_endpoint:
         # 通过阿里云AI网关调用
         return call_via_gateway(gateway_endpoint, model, text_content, page_images)
     else:
         # 直连OpenRouter（需要代理）
         return call_openrouter(model, text_content, page_images)

 推荐配置方案：

 1. 使用阿里云内网代理
 # 环境变量配置
 export HTTP_PROXY=http://proxy.aliyun.com:8080
 export HTTPS_PROXY=http://proxy.aliyun.com:8080
 export NO_PROXY=localhost,127.0.0.1,oss-cn-hangzhou.aliyuncs.com

 2. 安全组配置
 - 入站：开放8002端口（仅允许访问来源IP）
 - 出站：允许访问HTTPS（443端口）

 3. 使用NAT网关
 - 配置EIP绑定到NAT网关
 - 通过SNAT规则访问OpenRouter

 4.2 腾讯云CVM部署

 推荐配置方案：

 1. 使用腾讯云代理服务
 # 如果有代理服务器
 export HTTP_PROXY=http://proxy.tencentcloud.com:8080

 2. 或使用内网访问
 - 通过VPC对等连接到有外网访问能力的子网

 4.3 AWS EC2部署

 推荐配置方案：

 1. 使用NAT实例或NAT网关
 # 如果在私有子网，通过NAT访问
 export HTTP_PROXY=http://nat-gateway-ip:3128

 2. 或使用VPC endpoint（如果有私有链接）

 第五阶段：监控和日志

 5.1 添加代理调用日志

 在 services/ai_analyzer.py 中添加
 import logging

 logger = logging.getLogger(__name__)

 def call_openrouter(model: AIModel, text_content: str, page_images: List[Dict]) -> Dict:
     proxy = get_proxy_config(model)
     if proxy:
         logger.info(f"使用代理访问AI模型: {proxy.get('https')}")

     start_time = time.time()
     try:
         result = call_openai_format(client, model.model_id, text_content, page_images, model.max_tokens)
         elapsed = time.time() - start_time
         logger.info(f"AI调用成功，耗时: {elapsed:.2f}秒")
         return result
     except Exception as e:
         logger.error(f"AI调用失败: {str(e)}")
         raise

 5.2 添加性能监控

 添加Metrics收集
 from prometheus_client import Counter, Histogram

 ai_request_counter = Counter('ai_requests_total', 'Total AI requests', ['provider', 'status'])
 ai_request_duration = Histogram('ai_request_duration_seconds', 'AI request duration', ['provider'])

 def call_openrouter(...):
     with ai_request_duration.labels('openrouter').time():
         try:
             result = ...
             ai_request_counter.labels('openrouter', 'success').inc()
             return result
         except Exception as e:
             ai_request_counter.labels('openrouter', 'error').inc()
             raise

 部署步骤清单

 准备阶段

 - [ ] 准备云服务器（推荐配置：2核4GB，按量付费）
 - [ ] 准备代理服务器或云厂商内网代理
 - [ ] 准备数据库（生产环境推荐MySQL/RDS）
 - [ ] 准备对象存储（可选：阿里云OSS）

 实现阶段

 - [ ] 修改 services/ai_analyzer.py 添加代理支持
 - [ ] 修改 config.py 添加代理、重试、超时配置
 - [ ] 更新 requirements.txt
 - [ ] 创建 .env.example 文件
 - [ ] 测试代理连接性

 部署阶段

 - [ ] 上传代码到服务器
 - [ ] 安装依赖
 - [ ] 配置环境变量（代理、数据库等）
 - [ ] 初始化数据库
 - [ ] 启动服务

 验证阶段

 - [ ] 测试AI模型调用（通过代理）
 - [ ] 测试论文上传和分析
 - [ ] 验证重试机制
 - [ ] 检查日志正常输出

 关键文件修改清单

 必须修改的文件（P0）

 ┌─────────────────────────┬────────────────────────────────────────────────────────────┬──────────────┐
 │          文件           │                          修改内容                          │ 代码行数估算 │
 ├─────────────────────────┼────────────────────────────────────────────────────────────┼──────────────┤
 │ services/ai_analyzer.py │ 添加get_proxy_config()函数，修改所有AI调用函数添加代理支持 │ +50行        │
 ├─────────────────────────┼────────────────────────────────────────────────────────────┼──────────────┤
 │ config.py               │ 添加proxy、retry、timeout配置项                            │ +30行        │
 ├─────────────────────────┼────────────────────────────────────────────────────────────┼──────────────┤
 │ requirements.txt        │ 添加httpx、tenacity依赖                                    │ +2行         │
 ├─────────────────────────┼────────────────────────────────────────────────────────────┼──────────────┤
 │ .env.example            │ 新建环境变量示例文件                                       │ 新建         │
 ├─────────────────────────┼────────────────────────────────────────────────────────────┼──────────────┤
 │ run.py                  │ 支持从环境变量读取PORT和HOST                               │ +5行         │
 └─────────────────────────┴────────────────────────────────────────────────────────────┴──────────────┘

 推荐修改的文件（P1）

 ┌─────────────────────┬────────────────────────────────────────────────┬──────────────┐
 │        文件         │                    修改内容                    │ 代码行数估算 │
 ├─────────────────────┼────────────────────────────────────────────────┼──────────────┤
 │ routes/ai_models.py │ 测试函数添加代理支持                           │ +10行        │
 ├─────────────────────┼────────────────────────────────────────────────┼──────────────┤
 │ models/ai_model.py  │ config字段支持代理配置（或保持现状用环境变量） │ 可选         │
 ├─────────────────────┼────────────────────────────────────────────────┼──────────────┤
 │ sae.yaml            │ 新建SAE部署配置文件                            │ 新建         │
 ├─────────────────────┼────────────────────────────────────────────────┼──────────────┤
 │ deploy_sae.sh       │ 新建SAE部署脚本                                │ 新建         │
 └─────────────────────┴────────────────────────────────────────────────┴──────────────┘

 可选修改的文件（P2）

 ┌─────────────────────┬─────────────────────────┬──────────────┐
 │        文件         │        修改内容         │ 代码行数估算 │
 ├─────────────────────┼─────────────────────────┼──────────────┤
 │ s.yaml              │ 新建Serverless Devs配置 │ 新建         │
 ├─────────────────────┼─────────────────────────┼──────────────┤
 │ services/monitor.py │ 添加Prometheus监控指标  │ 新建         │
 ├─────────────────────┼─────────────────────────┼──────────────┤
 │ services/cache.py   │ 添加Redis缓存支持       │ 新建         │
 └─────────────────────┴─────────────────────────┴──────────────┘

 代码修改详情

 修改1: services/ai_analyzer.py

 在文件开头添加导入
 import os
 import httpx
 from httpx import Timeout
 import tenacity
 from tenacity import retry, stop_after_attempt, wait_exponential

 添加代理配置函数（插入到get_active_model()函数之后）
 def get_proxy_config(model: AIModel = None) -> dict:
     """获取代理配置，优先级：环境变量 > 模型配置 > 系统配置"""
     # 优先使用环境变量（SAE部署推荐方式）
     http_proxy = os.environ.get('HTTP_PROXY') or os.environ.get('http_proxy')
     https_proxy = os.environ.get('HTTPS_PROXY') or os.environ.get('https_proxy')

     # 其次使用模型配置（从数据库读取）
     if not http_proxy and model and model.config:
         proxy_cfg = model.config.get('proxy', {})
         http_proxy = proxy_cfg.get('http')
         https_proxy = proxy_cfg.get('https')

     # 最后使用系统配置
     if not http_proxy:
         cfg = config.load_config()
         proxy_cfg = cfg.get('proxy', {})
         http_proxy = proxy_cfg.get('http')
         https_proxy = proxy_cfg.get('https')

     if http_proxy or https_proxy:
         return {'http': http_proxy, 'https': https_proxy}
     return None

 修改call_openrouter函数
 def call_openrouter(model: AIModel, text_content: str, page_images: List[Dict]) -> Dict:
     """通过OpenRouter调用AI"""
     import openai

     proxy = get_proxy_config(model)

     client = openai.OpenAI(
         base_url=model.api_endpoint or "https://openrouter.ai/api/v1",
         api_key=model.api_key,
         http_client=httpx.Client(
             proxies=proxy if proxy else None,
             timeout=Timeout(60.0, connect=10.0)
         )
     )

     return call_openai_format(client, model.model_id, text_content, page_images, model.max_tokens)

 同样修改call_anthropic、call_google、call_openai函数

 修改2: config.py

 在get_default_config()函数中添加
 def get_default_config():
     return {
         # ... 现有配置保持不变 ...

         # 新增代理配置
         "proxy": {
             "enabled": False,
             "http": None,
             "https": None,
             "no_proxy": ["localhost", "127.0.0.1", "*.aliyuncs.com"]
         },

         # 新增重试配置
         "retry": {
             "enabled": True,
             "max_attempts": 3,
             "backoff_factor": 2,
             "retry_on_status": [429, 500, 502, 503, 504]
         },

         # 新增超时配置
         "timeout": {
             "connect": 10,
             "read": 120,
             "total": 300
         }
     }

 修改3: requirements.txt

 在文件末尾添加
 httpx>=0.27.0
 tenacity>=8.2.0

 新建文件1: .env.example

 # 数据库配置
 DATABASE_TYPE=sqlite
 # DATABASE_TYPE=mysql
 # DATABASE_HOST=localhost
 # DATABASE_PORT=3306
 # DATABASE_NAME=thesis_check
 # DATABASE_USER=root
 # DATABASE_PASSWORD=

 # 存储配置
 STORAGE_TYPE=local
 # STORAGE_TYPE=oss
 # OSS_ACCESS_KEY=
 # OSS_SECRET_KEY=
 # OSS_BUCKET=
 # OSS_ENDPOINT=

 # 代理配置（重要！SAE部署必须配置）
 HTTP_PROXY=
 HTTPS_PROXY=
 NO_PROXY=localhost,127.0.0.1,*.aliyuncs.com

 # JWT配置
 JWT_SECRET_KEY=your-secret-key-change-in-production

 # AI模型API密钥（可选，也可通过管理界面配置）
 # OPENROUTER_API_KEY=
 # ANTHROPIC_API_KEY=
 # GOOGLE_API_KEY=
 # OPENAI_API_KEY=

 # 应用配置
 PORT=8002
 HOST=0.0.0.0
 DEBUG=False

 新建文件2: sae.yaml

 ROASTUsage: V1
 Resources:
   SAE:
     Application:
       Name: thesis-check
       Description: 学位论文AI初核系统
       Region: cn-hangzhou
       VpcConfig:
         VpcId: vpc-xxx
         VSwitchId: vsw-xxx
       Env:
         - Name: HTTP_PROXY
           Value: "{{ .Values.proxy.http }}"
         - Name: HTTPS_PROXY
           Value: "{{ .Values.proxy.https }}"
         - Name: NO_PROXY
           Value: "localhost,127.0.0.1,*.aliyuncs.com"

 部署验证清单

 代理连接测试

 - [ ] 在SAE应用中配置代理环境变量
 - [ ] 部署应用
 - [ ] 查看应用日志，确认代理配置生效
 - [ ] 测试AI模型调用（在管理界面进行连通性测试）

 功能测试

 - [ ] 测试用户登录功能
 - [ ] 测试PDF上传功能
 - [ ] 测试论文分析功能（验证AI调用成功）
 - [ ] 测试管理控制台功能
 - [ ] 验证配额扣减正确

 性能测试

 - [ ] 测试并发上传（3-5个PDF同时处理）
 - [ ] 监控应用实例自动扩容
 - [ ] 检查响应时间是否符合预期
 - [ ] 验证弹性伸缩是否正常

 监控配置

 - [ ] 配置SAE应用监控
 - [ ] 设置告警规则（CPU、内存、响应时间）
 - [ ] 配置日志收集（SLS日志服务）
 - [ ] 配置调用链追踪（可选）

 常见问题解决

 Q1: 代理连接超时

 解决方案：
 - 检查代理服务器是否正常运行
 - 确认安全组允许访问代理端口
 - 增加 timeout.connect 配置值

 Q2: 代理认证失败

 解决方案：
 # 支持用户名密码认证
 proxy = {
     'http': 'http://username:password@proxy-server:port',
     'https': 'https://username:password@proxy-server:port'
 }

 Q3: 某些模型通过代理仍无法访问

 解决方案：
 - 尝试更换代理服务器
 - 使用多个代理轮换
 - 考虑使用云厂商提供的内网代理

 成本估算

 云服务器成本（按月）

 - 阿里云ECS：2核4GB ≈ ¥150-300/月
 - 腾讯云CVM：2核4GB ≈ ¥150-300/月
 - AWS EC2：t3.medium ≈ $30-50/月

 代理服务器成本（可选）

 - 自建代理：包含在ECS费用中
 - 商用代理：$50-200/月

 AI API成本

 - Claude 4.8 Opus: ~$15/百万tokens
 - Gemini Flash: ~$0.15/百万tokens
 - GPT-4 Vision: ~$10-30/百万tokens

 后续优化建议

 1. 添加本地缓存 - 对相似问题进行缓存，减少API调用
 2. 实现请求队列 - 避免并发过高被限流
 3. 添加降级策略 - 主模型不可用时自动切换备用模型
 4. 实施监控告警 - Prometheus + Grafana监控AI调用状态
 5. 负载均衡 - 多实例部署，Nginx负载均衡

 总结

 本方案通过多层代理架构设计，确保系统能够在公有云环境中稳定访问OpenRouter等AI服务。核心改进包括：

 1. 代理支持 - 环境变量优先，支持多种代理类型
 2. 重试机制 - 智能重试，提高成功率
 3. 超时控制 - 防止请求hang住
 4. Docker化 - 便于部署和扩展
 5. 云平台适配 - 针对主流云平台的配置建议

 实施后，系统将具备：
 - ✅  公有云部署能力
 - ✅  代理访问AI服务能力
 - ✅  生产级稳定性保障
 - ✅  容器化部署支持

 ---
 阿里云SAE完整部署流程（补充）

 步骤1: 准备阿里云资源

 1. 创建VPC和交换机
   - 登录阿里云VPC控制台
   - 创建VPC（推荐172.16.0.0/16）
   - 创建交换机（选择与SAE相同的区域）
 2. 创建安全组
 入站规则:
 - TCP:8002 (允许访问来源IP，限制访问范围)

 出站规则:
 - ALL (允许访问外网，用于调用OpenRouter)
 3. 创建NAT网关（用于代理访问外网）
   - 选择VPC和交换机
   - 绑定EIP（按需使用）
   - 配置SNAT规则条目

 步骤2: SAE应用配置

 1. 创建SAE应用
   - 登录SAE控制台
   - 技术栈：Python 3.11
   - 规格：2核4GB
 2. 配置环境变量
 HTTP_PROXY=http://proxy-server:8080
 HTTPS_PROXY=http://proxy-server:8080
 NO_PROXY=localhost,127.0.0.1,*.aliyuncs.com
 DATABASE_TYPE=mysql
 DATABASE_HOST=your-rds-endpoint
 JWT_SECRET_KEY=production-secret
 3. 部署应用
   - 打包代码为zip
   - 通过控制台上传部署

 SAE成本估算

 ┌───────────┬────────┬─────────────┬────────────┐
 │   资源    │  规格  │    单价     │ 月费用估算 │
 ├───────────┼────────┼─────────────┼────────────┤
 │ SAE计算   │ 2核4GB │ 按量计费    │ ¥100-200   │
 ├───────────┼────────┼─────────────┼────────────┤
 │ RDS MySQL │ 2核4GB │ ¥1.2/小时   │ ¥864       │
 ├───────────┼────────┼─────────────┼────────────┤
 │ NAT网关   │ 小型   │ 按流量      │ ¥20-50     │
 ├───────────┼────────┼─────────────┼────────────┤
 │ OSS存储   │ 10GB   │ ¥0.12/GB/月 │ ¥1.2       │
 └───────────┴────────┴─────────────┴────────────┘

 合计：约 ¥1000-1500/月

 代理服务器解决方案

 方案A: 使用阿里云NAT网关 + 自建代理

 SAE应用 → NAT网关 → 代理服务器 → OpenRouter

 方案B: 使用阿里云AI网关（推荐）

 SAE应用 → 阿里云AI网关 → OpenRouter

 方案C: 使用商用代理服务

 SAE应用 → 商用代理API → OpenRouter

 代理配置示例

 在SAE应用中设置环境变量：
 # 方案A: 自建代理
 HTTP_PROXY=http://your-proxy-server-ip:8080
 HTTPS_PROXY=http://your-proxy-server-ip:8080

 # 方案B: 阿里云AI网关（使用网关内部代理）
 # 无需配置，AI网关内部处理

 # 方案C: 商用代理
 HTTP_PROXY=http://username:password@proxy-service.com:port
 HTTPS_PROXY=http://username:password@proxy-service.com:port

 验证代理配置

 # 在SAE应用日志中查看
 # 应该能看到代理配置被正确读取
 # 测试AI模型连通性，确认代理工作正常

 部署检查清单

 准备阶段

 - [ ] 创建阿里云账号并完成认证
 - [ ] 创建VPC和交换机
 - [ ] 创建安全组
 - [ ] 创建NAT网关（如需要）
 - [ ] 创建RDS MySQL实例
 - [ ] 创建OSS存储（可选）

 代码修改

 - [ ] 修改 services/ai_analyzer.py 添加代理支持
 - [ ] 修改 config.py 添加代理、重试、超时配置
 - [ ] 修改 services/ai_analyzer.py 添加代理支持
 - [ ] 修改 config.py 添加代理、重试、超时配置
     │                                                                                                          │
     │ SAE应用 → NAT网关 → 代理服务器 → OpenRouter                                                              │
     │                                                                                                          │
     │ 方案B: 使用阿里云AI网关（推荐）                                                                          │
     │                                                                                                          │
     │ SAE应用 → 阿里云AI网关 → OpenRouter                                                                      │
     │                                                                                                          │
     │ 方案C: 使用商用代理服务                                                                                  │
     │                                                                                                          │
     │ SAE应用 → 商用代理API → OpenRouter                                                                       │
     │                                                                                                          │
     │ 代理配置示例                                                                                             │
     │                                                                                                          │
     │ 在SAE应用中设置环境变量：                                                                                │
     │ # 方案A: 自建代理                                                                                        │
     │ HTTP_PROXY=http://your-proxy-server-ip:8080                                                              │
     │ HTTPS_PROXY=http://your-proxy-server-ip:8080                                                             │
     │                                                                                                          │
     │ # 方案B: 阿里云AI网关（使用网关内部代理）                                                                │
     │ # 无需配置，AI网关内部处理                                                                               │
     │                                                                                                          │
     │ # 方案C: 商用代理                                                                                        │
     │ HTTP_PROXY=http://username:password@proxy-service.com:port                                               │
     │ HTTPS_PROXY=http://username:password@proxy-service.com:port                                              │
     │                                                                                                          │
     │ 验证代理配置                                                                                             │
     │                                                                                                          │
     │ # 在SAE应用日志中查看                                                                                    │
     │ # 应该能看到代理配置被正确读取                                                                           │
     │ # 测试AI模型连通性，确认代理工作正常                                                                     │
     │                                                                                                          │
     │ 部署检查清单                                                                                             │
     │                                                                                                          │
     │ 准备阶段                                                                                                 │
     │                                                                                                          │
     │ - [ ] 创建阿里云账号并完成认证                                                                           │
     │ - [ ] 创建VPC和交换机                                                                                    │
     │ - [ ] 创建安全组                                                                                         │
     │ - [ ] 创建NAT网关（如需要）                                                                              │
     │ - [ ] 创建RDS MySQL实例                                                                                  │
     │ - [ ] 创建OSS存储（可选）                                                                                │
     │                                                                                                          │
     │ 代码修改                                                                                                 │
     │                                                                                                          │
     │ - [ ] 修改 services/ai_analyzer.py 添加代理支持                                                          │
     │ - [ ] 修改 config.py 添加代理、重试、超时配置                                                            │
     │ - [ ] 更新 requirements.txt 添加依赖                                                                     │
     │ - [ ] 创建 .env.example 文件                                                                             │
     │                                                                                                          │
     │ 部署阶段                                                                                                 │
     │                                                                                                          │
     │ - [ ] 打包代码为zip文件                                                                                  │
     │ - [ ] 在SAE控制台创建应用                                                                                │
     │ - [ ] 配置环境变量（代理、数据库等）                                                                     │
     │ - [ ] 上传代码包并部署                                                                                   │
     │ - [ ] 初始化数据库                                                                                       │
     │                                                                                                          │
     │ 验证阶段                                                                                                 │
     │                                                                                                          │
     │ - [ ] 测试健康检查端点                                                                                   │
     │ - [ ] 测试用户登录                                                                                       │
     │ - [ ] 测试AI模型连通性（通过代理）                                                                       │
     │ - [ ] 测试PDF上传和分析                                                                                  │
     │ - [ ] 验证弹性伸缩正常                                                                                   │
     ╰──────────────────────────────────────────────────────────────────────────────────────────────────────────╯
1. AWS美国部署 vs 阿里云国内部署

  ✅ AWS美国部署的优势（推荐）

  访问OpenRouter更稳定
  AWS US-East (弗吉尼亚) ──────────────→ OpenRouter API
              ↓
        直连，无需代理
        低延迟
        稳定连接

  对比阿里云国内部署：
  阿里云华东 ─────────────────────────→ OpenRouter API
              ↓
        可能被限制/限速
        需要代理中转
        延迟较高

  推荐架构：AWS US + 全球加速

  ┌─────────────────────────────────────────────────────────────┐
  │                     AWS US-East-1                          │
  │                                                              │
  │  ┌────────────────────────────────────────────────────┐   │
  │  │        API Gateway + CloudFront (CDN)               │   │
  │  │                                                       │   │
  │  │  ┌──────────────────────────────────────────────┐  │   │
  │  │  │   Elastic Beanstalk / Lambda (Serverless)    │  │   │
  │  │  │                                               │  │   │
  │  │  │  - Flask应用                                │  │   │
  │  │  │  - 自动伸缩                                  │  │   │
  │  │  │  - 按需付费                                  │  │   │
  │  │  └───────────────┬──────────────────────────────┘  │   │
  │  └──────────────────┼──────────────────────────────────┘   │
  │                         │                                   │
  │                         │ 直连（无需代理）                 │
  │                         ↓                                   │
  │  ┌──────────────────────────────────────────────────────┐   │
  │  │              OpenRouter API (美国)                   │   │
  │  │                                                       │   │
  │  │  ✅  Claude 4.8 Opus                                │   │
  │  │  ✅  Gemini Flash                                   │   │
  │  │  ✅  所有模型无限制访问                              │   │
  │  └──────────────────────────────────────────────────────┘   │
  │                                                              │
  │                         ↑                                   │
  │                    ┌─────┴─────┐                             │
  │                    │ 中国用户    │                             │
  │                    │ CloudFront CDN 加速                    │
  └────────────────────┴──────────────────────────────────────┘

  AWS vs 阿里云对比

  ┌────────────────┬───────────────────┬─────────────────┐
  │      维度      │      AWS美国      │   阿里云国内    │
  ├────────────────┼───────────────────┼─────────────────┤
  │ OpenRouter访问 │ ✅  直连，无需代理 │ ⚠️ 可能需要代理 │
  ├────────────────┼───────────────────┼─────────────────┤
  │ 网络延迟       │ 中等（跨国）      │ 较低（国内）    │
  ├────────────────┼───────────────────┼─────────────────┤
  │ 部署复杂度     │ 简单              │ 中等            │
  ├────────────────┼───────────────────┼─────────────────┤
  │ 成本           │ 按量付费，透明    │ 按量付费        │
  ├────────────────┼───────────────────┼─────────────────┤
  │ 合规性         │ 需考虑数据出境    │ 国内合规        │
  └────────────────┴───────────────────┴─────────────────┘

  ---
  2. 季节性业务特点的Serverless优化

  您的业务特点分析

  业务量曲线：
          ▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓ 期末高峰 (2个月)
         ▒
        ▒
       ▒  平时需求
      ▒
     ▒
    ▒
   ▒
  ▒__________________________________________
    1月 3月 5月 7月 9月 11月 1月
             ↑           ↑
          第一学期末   第二学期末

  Serverless优化方案

  方案A: 按需扩容 + 预留实例（推荐）

  # AWS Lambda/Elastic Beanstalk 配置
  AutoScaling:
    最小实例数: 0（寒暑假完全关闭）
    最大实例数: 50（期末高峰）
    目标CPU: 70%
    冷却时间: 300秒

  # 预留实例（期末前2周购买）
  ReservedInstances:
    数量: 5-10台（基础负载）
    类型:Convertible Reserved Instances
    期限:3个月或1年（可转换）

  方案B: 定时调度 + 智能预测

  # 基于学期的自动扩缩容
  import schedule
  from datetime import datetime

  def is_peak_season():
      """判断是否是高峰期"""
      now = datetime.now()
      # 第一学期末：12月-1月
      # 第二学期末：6月-7月
      if now.month in [12, 1, 6, 7]:
          return True
      return False

  def auto_scale():
      """自动调整配置"""
      if is_peak_season():
          # 高峰期：增加资源
          set_min_instances(5)
          set_max_instances(50)
      else:
          # 平时：降低配置
          set_min_instances(0)
          set_max_instances(10)

  方案C: 分层资源策略

  资源金字塔：

                ▓▓▓▓▓▓▓   On-Demand (按需)
               ▓▓▓▓▓▓    Spot Instances (竞价)
              ▓▓▓▓▓     Reserved (预留)
             ▓▓▓▓       Savings Plans (节省计划)
            ▓▓▓
  平时：    0      2      0        0
  高峰前：  5      10     10       0
  高峰期：  10     20     20       5

  成本优化计算

  平时（10个月，低负载）

  AWS Lambda:
  - 请求数：10,000次/月
  - 平均执行时间：30秒
  - 内存：2048MB
  - 月成本：约 $5-10

  Elastic Beanstalk (按需):
  - 最小实例：0
  - 最大实例：2
  - 月成本：约 $20-50（仅在偶尔请求时运行）

  高峰期（2个月，高负载）

  AWS Lambda:
  - 请求数：100,000次/月
  - 月成本：约 $100-200

  Elastic Beanstalk (混合):
  - 最小实例：5 (Reserved)
  - 最大实例：50 (On-Demand)
  - 月成本：约 $800-1500

  年度总成本估算：
  - AWS Serverless方案：约 $1,500-3,000/年
  - 传统固定服务器方案：约 $6,000-10,000/年

  节省约60-70%！

  具体实施建议

  1. AWS部署架构
    - 使用Elastic Beanstalk或App Runner
    - 配置Application Load Balancer
    - 使用RDS PostgreSQL（按需付费）
    - S3存储PDF文件
  2. 自动化伸缩
  AWS AutoScaling:
    TargetTracking:
      TargetValue: 70.0  # CPU目标
      DisableScaleIn: False  # 允许缩容到0

    ScheduledActions:
      - name: "Peak-Season-On"
        start_time: "2024-11-25T00:00:00Z"
        min_size: 5
        max_size: 50

      - name: "Peak-Season-Off"
        start_time: "2025-02-01T00:00:00Z"
        min_size: 0
        max_size: 10
  3. 成本优化技巧
    - 使用Spot Instances处理批处理任务
    - 启用Dedicated Hosts（如果长期运行）
    - 使用S3 Intelligent Tiering自动分层存储
    - 配置Lifecycle Policy自动删除旧文件

  您希望我更新部署计划，专注于AWS美国部署 + 季节性优化的方案吗？

✻ Crunched for 24s

❯ 期末的业务量在5000份论文左右，请按aws规划

  Thought for 10s (ctrl+o to expand)

● 明白了，5000份论文的高峰期需要做精确的容量规划。让我更新部署方案：

● Updated plan
  ⎿  Error editing file

  Thought for 4s, read 1 file (ctrl+o to expand)

● 让我重新创建一个专门针对AWS美国部署+5000份论文高峰的方案：

● Updated plan
  ⎿  /plan to preview
  ⎿  Allowed by auto mode classifier

  Thought for 3s (ctrl+o to expand)

● 我已经创建了针对AWS美国部署+5000份论文高峰期的详细方案。让我为您呈现关键要点：

  📊 AWS部署方案总结

  核心架构：Elastic Beanstalk + 自动伸缩

  高峰期期末（2个月）：
    最小实例：5台（预留实例）
    最大实例：50台（应对峰值）
    支持50份论文并发处理

  平时（10个月）：
    最小实例：0台（完全关闭）
    最大实例：2台（测试用）

  💰 成本优化

  ┌─────────────────┬─────────┬─────────────────────────┐
  │      时段       │ 月成本  │          说明           │
  ├─────────────────┼─────────┼─────────────────────────┤
  │ 高峰期（2个月） │ ~$657   │ 5台预留 + 25台按需/竞价 │
  ├─────────────────┼─────────┼─────────────────────────┤
  │ 平时（10个月）  │ ~$14    │ 按需启动，0-2实例       │
  ├─────────────────┼─────────┼─────────────────────────┤
  │ 年度总计        │ ~$1,450 │ 约¥10,000/年            │
  └─────────────────┴─────────┴─────────────────────────┘

  ✅  AWS优势

  1. OpenRouter直连
    - 无需代理，稳定访问
    - 低延迟连接
    - 所有模型无限制
  2. 季节性弹性伸缩
    - 寒暑假自动关闭（0实例）
    - 期末自动扩容（50实例）
    - 成本随业务量变化
  3. 分层资源策略
    - Reserved Instances：基础负载
    - On-Demand：弹性负载
    - Spot Instances：批处理任务

  📅 定时调度建议

  学期日历自动调整：
  11月25日 → 扩容到最小5台
  12月15日 → 扩容到最小10台
  1月20日 → 缩容到最小0台
  5月25日 → 扩容到最小5台
  7月15日 → 缩容到最小0台

  🔧 实施优先级

  ┌────────┬──────────────────────────────┬────────────┐
  │ 优先级 │             任务             │ 预计工作量 │
  ├────────┼──────────────────────────────┼────────────┤
  │ P0     │ 代码修改（重试、超时、队列） │ 2天        │
  ├────────┼──────────────────────────────┼────────────┤
  │ P1     │ AWS基础设施创建              │ 1天        │
  ├────────┼──────────────────────────────┼────────────┤
  │ P2     │ 部署配置和测试               │ 1天        │
  ├────────┼──────────────────────────────┼────────────┤
  │ P3     │ 监控告警配置                 │ 0.5天      │
  ├────────┼──────────────────────────────┼────────────┤
  │ P4     │ 定时调度自动化               │ 1天        │
  └────────┴──────────────────────────────┴────────────┘
