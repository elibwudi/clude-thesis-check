# 论文检测系统 - Cloudflare/Vercel 部署优化方案

## 背景

**业务场景**：
- 用户上传论文 → LLM 分析处理 → 导师确认 → 生成报告下载
- **负载特征**：学期末前 2 个月峰值，平时几乎无使用量（季节性负载）

**优化目标**：针对季节性负载设计云计算部署方式，降低整体成本

**技术栈选择**：Cloudflare + Vercel（极致性价比）

---

## 推荐架构

```
┌──────────────────────────────────────────────────────────────────────────────┐
│                         论文检测系统架构图                                    │
├──────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  ┌─────────────────────────────────────────────────────────────────────┐    │
│  │                        前端层 (Vercel)                               │    │
│  │  ┌────────────────┐    ┌────────────────┐    ┌────────────────┐    │    │
│  │  │  React/Next.js │    │  静态资源      │    │  报告下载      │    │    │
│  │  │  (SSG + ISR)   │    │  (CDN 缓存)    │    │  (R2 公开访问) │    │    │
│  │  └────────────────┘    └────────────────┘    └────────────────┘    │    │
│  │       成本: $0 (Hobby 免费额度)                                     │    │
│  └─────────────────────────────────────────────────────────────────────┘    │
│                                    ↓                                        │
│  ┌─────────────────────────────────────────────────────────────────────┐    │
│  │                      API 层 (Cloudflare Workers)                     │    │
│  │  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐              │    │
│  │  │ 上传处理      │  │ 分析任务      │  │ 报告生成      │              │    │
│  │  │ - 验证        │  │ - 队列管理    │  │ - PDF 渲染    │              │    │
│  │  │ - R2 存储    │  │ - LLM 调用    │  │ - 签名 URL    │              │    │
│  │  │ - 创建任务    │  │ - 进度推送    │  │               │              │    │
│  │  └──────────────┘  └──────────────┘  └──────────────┘              │    │
│  │       成本: $5/月 (100k 请求/天)                                  │    │
│  └─────────────────────────────────────────────────────────────────────┘    │
│                                    ↓                                        │
│  ┌─────────────────────────────────────────────────────────────────────┐    │
│  │                        数据层                                       │    │
│  │  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐              │    │
│  │  │ D1 数据库    │  │ KV 存储      │  │ R2 对象存储  │              │    │
│  │  │ - 用户/任务  │  │ - 缓存       │  │ - 论文文件   │              │    │
│  │  │ - 分析结果   │  │ - 会话       │  │ - 生成的报告 │              │    │
│  │  │ - 审核记录   │  │ - 限流       │  │ - 生命周期   │              │    │
│  │  └──────────────┘  └──────────────┘  └──────────────┘              │    │
│  │       成本: D1($5) + KV($0.5) + R2($0.015/GB) = ~$10/月            │    │
│  └─────────────────────────────────────────────────────────────────────┘    │
│                                    ↓                                        │
│  ┌─────────────────────────────────────────────────────────────────────┐    │
│  │                      AI 处理层                                       │    │
│  │  ┌────────────────────────────────────────────────────────────────┐  │    │
│  │  │  LLM 提供商 (按需调用)                                        │  │    │
│  │  │  - 淡季: 极少调用，几乎 $0                                   │  │    │
│  │  │  - 高峰: 批量处理，使用最优惠模型                           │  │    │
│  │  └────────────────────────────────────────────────────────────────┘  │    │
│  └─────────────────────────────────────────────────────────────────────┘    │
│                                                                              │
└──────────────────────────────────────────────────────────────────────────────┘
```

---

## 成本分析（年度估算）

### 淡季（10 个月）

| 项目 | 使用量 | 单价 | 月成本 |
|------|--------|------|--------|
| Vercel Hobby | < 100GB 带宽 | $0 | $0 |
| Cloudflare Workers | < 10k 请求/天 | Free | $0 |
| D1 数据库 | < 5GB 读写 | Free | $0 |
| KV 存储 | < 100k 读取/天 | Free | $0 |
| R2 存储 | < 10GB | $0.015/GB | $0.15 |
| **淡季月成本** | | | **~$0.15** |
| **淡季总成本** | 10 个月 | | **~$1.50** |

### 高峰期（2 个月）

| 项目 | 使用量 | 单价 | 月成本 |
|------|--------|------|--------|
| Vercel Pro | 超出 Hobby 额度 | $20 | $20 |
| Cloudflare Workers | ~500k 请求/天 | $5/百万 | $75 |
| D1 数据库 | ~50GB 读写 | $5/5GB | $50 |
| KV 存储 | ~500k 读取/天 | $0.50/百万 | $7.5 |
| R2 存储 | ~100GB + 高下载 | $0.015/GB | $1.5 |
| LLM API | ~1000 篇论文 | 变动 | $100-300* |
| **高峰月成本** | | | **~$250-450** |
| **高峰总成本** | 2 个月 | | **~$500-900** |

*LLM 成本取决于模型选择和优化策略

### 年度总成本对比

```
方案成本：$500 - $900 / 年

对比传统方案：
  ├─ 全年运行中配服务器：$1200 - $2400 / 年
  ├─ AWS 全年 Serverless：$800 - $1500 / 年
  └─ Cloudflare/Vercel 智能方案：$500 - $900 / 年

节省：60% - 75%
```

---

## 核心优化策略

### 1. 自动休眠/激活机制

```javascript
// 实现逻辑（Cloudflare Workers）
async function handleRequest(request) {
  const season = getCurrentSeason(); // 'peak' | 'off-peak'

  if (season === 'off-peak' && isMinimalUsage()) {
    // 淡季：使用最小化配置
    return await handleWithMinimalResources(request);
  } else {
    // 高峰期：使用完整配置
    return await handleWithFullResources(request);
  }
}

function getCurrentSeason() {
  // 自动检测当前是否在学期末前 2 个月
  const month = new Date().getMonth() + 1;
  // 假设学期末是 6月和12月
  return (month >= 4 && month <= 6) || (month >= 10 && month <= 12)
    ? 'peak'
    : 'off-peak';
}
```

### 2. LLM 成本优化

```javascript
// 多层降级策略
async function analyzePaper(paper, options = {}) {
  // 1. 检查缓存
  const cached = await KV.get(`paper:${paper.hash}:analysis`);
  if (cached && isCacheValid(cached)) {
    return JSON.parse(cached); // 0 成本
  }

  // 2. 检查相似论文
  const similar = await findSimilar(paper);
  if (similar.similarity > 0.9) {
    return await updateAnalysis(similar, paper); // 10-20% 成本
  }

  // 3. 根据质量要求选择模型
  const model = options.highQuality
    ? 'gpt-4'        // 高质量，高成本
    : 'gpt-3.5-turbo'; // 标准质量，低成本

  // 4. 批量处理（高峰期）
  if (isPeakSeason() && hasPendingPapers()) {
    return await batchProcess([paper]); // 批处理折扣
  }

  return await fullAnalysis(paper, model);
}
```

### 3. 存储生命周期管理

```javascript
// wrangler.toml 配置
[[r2_buckets]]
binding = "PAPERS"
bucket_name = "thesis-papers"

# 生命周期规则
[[r2_buckets.lifecycle]]
id = "archive-old-papers"
status = "enabled"

[[r2_buckets.lifecycle.rule]]
id = "transition-to-cool"
filter = {prefix = "processed/"}
expiration = {days = 90}
transitions = [
  {days = 30, storage_class = "COOL"},
  {days = 90, storage_class = "ARCHIVE"}
]
```

### 4. 预热期自动扩容

```javascript
// 定时任务（Cloudflare Cron Triggers）
export default {
  async scheduled(event, env, ctx) {
    const season = getCurrentSeason();
    const weeksUntilPeak = getWeeksUntilPeakSeason();

    if (season === 'off-peak' && weeksUntilPeak <= 2) {
      // 高峰前 2 周：预热系统
      await warmupCache();
      await scaleResources();
      await notifyAdmin('Peak season approaching, resources scaled up');
    }

    if (season === 'peak' && weeksUntilPeak <= -1) {
      // 高峰结束：降级
      await cooldownSystem();
      await scaleDownResources();
      await notifyAdmin('Peak season ended, resources scaled down');
    }
  }
}
```

---

## 实施步骤

### 阶段 1：基础架构搭建（1-2 天）

1. **Vercel 项目初始化**
   - 创建 Next.js 项目
   - 连接 GitHub 仓库
   - 配置环境变量

2. **Cloudflare Workers 配置**
   - 注册 Cloudflare 账户
   - 创建 Workers 项目
   - 配置 wrangler.toml

3. **R2 存储桶创建**
   - 创建 thesis-papers 存储桶
   - 创建 reports 存储桶
   - 配置生命周期规则

4. **D1 数据库初始化**
   - 创建数据库实例
   - 运行迁移脚本
   - 配置绑定

### 阶段 2：核心功能开发（5-7 天）

1. **文件上传功能**
   - 前端上传组件
   - Workers 验证逻辑
   - R2 存储集成

2. **分析任务管理**
   - 任务队列系统
   - 进度推送（Durable Objects）
   - 结果缓存策略

3. **LLM 集成**
   - 多模型支持
   - 降级策略实现
   - 批处理优化

4. **报告生成**
   - PDF 生成服务
   - R2 存储与签名 URL
   - 下载限速控制

### 阶段 3：成本优化实现（2-3 天）

1. **季节性自动切换**
   - 季节检测逻辑
   - 资源动态配置
   - 监控告警

2. **缓存策略完善**
   - 多级缓存实现
   - 相似论文检测
   - 缓存失效策略

3. **存储生命周期**
   - 自动归档规则
   - 冷热数据分离
   - 成本监控

### 阶段 4：测试与部署（2-3 天）

1. **功能测试**
   - 完整流程测试
   - 边界情况测试
   - 性能测试

2. **成本测试**
   - 淡季模式验证
   - 高峰模拟测试
   - 成本报告生成

3. **生产部署**
   - DNS 配置
   - SSL 证书
   - 监控设置

---

## 关键文件清单

### 前端文件

```
src/
├── app/
│   ├── page.tsx              # 落地页
│   ├── upload/page.tsx       # 上传页面
│   ├── analysis/[id]/page.tsx # 分析进度/结果页
│   └── review/[id]/page.tsx  # 导师审核页
├── components/
│   ├── FileUploader.tsx      # 文件上传组件
│   ├── AnalysisProgress.tsx  # 进度显示
│   └── ReportDownloader.tsx  # 报告下载
└── lib/
    ├── api.ts                # API 客户端
    └── websocket.ts          # WebSocket 连接
```

### Cloudflare Workers 文件

```
workers/
├── src/
│   ├── index.ts              # 主入口
│   ├── handlers/
│   │   ├── upload.ts         # 上传处理
│   │   ├── analyze.ts        # 分析任务
│   │   └── report.ts         # 报告生成
│   ├── services/
│   │   ├── llm.ts            # LLM 服务
│   │   ├── cache.ts          # 缓存服务
│   │   └── queue.ts          # 队列服务
│   ├── utils/
│   │   ├── season.ts         # 季节检测
│   │   └── cost.ts           # 成本计算
│   └── db/
│       └── schema.sql        # D1 数据库 schema
├── wrangler.toml             # Workers 配置
└── package.json
```

---

## 验证计划

### 成本验证

1. **淡季成本验证**
   - 部署后监控 1 周
   - 确认月成本 < $5
   - 验证免费额度未超额

2. **高峰成本验证**
   - 模拟高峰负载
   - 验证自动扩容
   - 确认月成本在预算内

### 功能验证

1. **完整流程测试**
   - 上传 → 分析 → 审核 → 下载
   - 验证各阶段数据正确传递

2. **季节切换测试**
   - 手动触发季节切换
   - 验证资源自动调整
   - 确认告警正常工作

### 性能验证

1. **冷启动测试**
   - 淡季休眠后首次请求
   - 验证响应时间 < 2s

2. **并发测试**
   - 模拟 100 并发上传
   - 验证系统稳定性

---

## 风险与缓解

| 风险 | 影响 | 缓解措施 |
|------|------|---------|
| 高峰期成本超支 | 中 | 设置成本告警，实现自动降级 |
| LLM API 限流 | 高 | 多供应商支持，队列缓冲 |
| 数据丢失 | 高 | R2 自动备份，D1 定期导出 |
| 冷启动延迟 | 中 | 预热期主动触发，保持最小热度 |

---

## 下一步

1. 确认技术栈选择（Cloudflare + Vercel）
2. 创建项目结构
3. 实施阶段 1：基础架构搭建
4. 逐步实现核心功能和优化策略
