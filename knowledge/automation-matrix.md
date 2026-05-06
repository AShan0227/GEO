# 浏览器自动化安全矩阵

> 哪些平台/任务 KK V2 可以用 browser MCP 操作，哪些不能。
> 安全原则：AI 是"在用户授权 session 里的手脚"，不是"模拟真人"。

---

## 矩阵总览

| 平台 | 全自动 | 半自动（AI 起草+人发布） | 不要自动化 | 原因 |
|---|---|---|---|---|
| 自有站（WP/Ghost/Hugo） | ✅ | - | - | 用户资产 |
| Shopify | ✅ | - | - | 用户资产 + 自动接入 ChatGPT |
| Etsy | ✅ | - | - | 同上 |
| GitHub（仓库管理） | ✅ | - | - | 透明 + 可回滚 |
| Bing Webmaster | ✅ | - | - | 工具型 |
| Google Search Console | ✅ | - | - | 工具型 |
| Perplexity Merchant | ✅ | - | - | 工具型 |
| Twitter / X（起草） | - | ✅ | - | 反 AI spam 检测中 |
| LinkedIn | - | ✅ | - | 同上 |
| Medium | - | ✅ | - | 内容质量管控 |
| Hacker News | - | ✅ | - | HN 反作弊严，AI 内容易被识破 |
| Reddit（评论） | - | ✅ | - | 反 AI 检测 |
| Reddit（主帖） | - | - | ❌ | 单次失败 = 全域名封禁 |
| Wikipedia | - | - | ❌ | COI revert 风险 |
| 知乎 | - | - | ❌ | 反 AI 严 |
| 小红书 | - | - | ❌ | 2026.2 新规 + 反 AI |
| 微信公众号 | - | - | ❌ | 编辑审核 + 合规 |
| 抖音 / B 站 | - | - | ❌ | 视频内容性质 |

---

## 全自动详细规范

### 自有站（WordPress / Ghost / Hugo）

**KK V2 能做**：
- 创建草稿 + 发布
- 嵌入 schema JSON-LD 到 head
- 上传 llms.txt / robots.txt / ai.txt 到根目录
- 添加 FAQ 块
- 修改 meta tags

**API 优先级**：
1. WordPress REST API（如有）
2. Ghost Admin API
3. Browser MCP 操作后台（fallback）

**安全要求**：
- 修改前 diff 给用户看
- 重大改动（修改 robots.txt）要明确确认
- 备份原文件

### Shopify

**KK V2 能做**：
- 商品 schema 自动嵌入
- 商品 metadata 更新
- 上架优化版商品描述

**优势**：
- Shopify 商家**自动接入** ChatGPT Commerce + Perplexity
- 不需要单独申请 OpenAI Commerce Feed

**API**：Shopify Admin API（用户提供 API key）

### Bing Webmaster + Google Search Console

**KK V2 能做**：
- 提交 sitemap
- URL 检查 / 重新抓取请求
- 抓取数据下载（爬虫日志）

**API 优先级**：
1. Google Search Console API（官方有）
2. Bing Webmaster API（官方有）
3. Browser MCP（fallback）

---

## 半自动详细规范

### Twitter / X

**流程**：
```
1. KK 用 templates/content/x-thread.md 生成长帖
2. 调用 browser MCP:
   - 打开 x.com
   - 确认用户已登录
   - 填到 compose 框
   - 不点发布
3. 给用户:
   - "已起草。预览：[内容]"
   - "请检查后手动点发布"
4. 用户发了 → 告诉 KK URL
5. KK 记录到 case-studies/{brand}/published/
```

**为什么不全自动**：
- X 2026.3 大规模封 AI spam
- 需要人确保语气自然、时机合适
- 一次失败可能影响账号信誉

### LinkedIn

**流程**：同 X，起草 + 人审核 + 人发布

**特殊提示**：
- LinkedIn 算法对"模板化内容"降权
- KK 应在 prompt 里加"个性化变体"

### Reddit（评论）

**流程**：
```
1. KK 起草评论（基于 reddit-discussion.md 模板）
2. 调用 browser MCP:
   - 打开特定 thread
   - 把草稿粘贴到 reply box
   - 不点提交
3. 提示用户:
   - "草稿已填。**强烈建议你改写至少 30%** 让它有个人风格"
   - "确认满意后点提交"
4. 用户检查 + 改写 + 提交
5. KK 记录
```

**为什么必须人改写**：
- Reddit 反 AI 检测会识别"AI 风格句式"
- 改写 30%+ 后通过率显著提升

---

## 不要自动化的详细原因

### Reddit 主帖
- 主帖比评论更受关注
- 一旦被识破"自我推广"，**整个域名可能被封**（影响 KK 仓库链接）
- 风险/收益比太低

### Wikipedia
- 任何疑似 AI 编辑的修改会被 revert
- COI（利益冲突）规则严格
- 需要走 Articles for Creation 流程，由人审核

### 知乎 / 小红书 / 公众号 / 抖音
- 反 AI 检测算法持续升级
- 检测到 = 限流 / 封号
- **国内平台 KK 永远不应该自动化发布**

---

## 安全开关 / 紧急停止

KK V2 启动 browser MCP 操作前必须显示：

```
┌─────────────────────────────────────┐
│  KK 即将自动化以下动作：               │
│                                       │
│  1. [具体动作 1]                       │
│  2. [具体动作 2]                       │
│  3. [具体动作 3]                       │
│                                       │
│  目标平台：[platform]                  │
│  使用账号：[account hint, 如 user@x]   │
│                                       │
│  [✅ 全部确认]  [🟡 逐步确认]  [❌ 取消] │
└─────────────────────────────────────┘
```

任何步骤出错 → 立即停止 → 给用户报错 + 截图。

---

## V1.1 临时方案（没装 browser MCP 也能用）

虽然全套自动化在 V2，但 KK V1.1 已经能输出"copy-paste-ready"内容包：

```
output/
└── publishing-batch-{date}/
    ├── 01-twitter-thread.txt          # 直接复制粘贴
    ├── 02-linkedin-post.txt
    ├── 03-medium-article.md
    ├── 04-blog-pillar.md (含 schema)
    ├── 05-hn-show-post.txt
    ├── 06-jike-post.txt
    ├── 07-zhihu-column.md
    ├── publishing-order.md             # 推荐发布顺序
    ├── timing-recommendations.md       # 各平台最佳发布时间
    └── compliance-final-check.md       # 发前最后合规过一遍
```

用户拿到这一包，10-20 分钟手动铺完。

---

## 给项目维护者的 V2 开发优先级

```
P0（V2.0 必做）:
  - Shopify API 集成
  - GitHub API 集成
  - Bing/Google Webmaster API 集成
  - Browser MCP 基础调用框架

P1（V2.1）:
  - Twitter/X 半自动
  - LinkedIn 半自动
  - 周度自动诊断（重跑 Phase 2）

P2（V2.2 可选）:
  - 跨平台 KPI dashboard
  - 失败重试逻辑
  - 多品牌并行管理（电商服务的核心需求）

P3（不做）:
  - 国内反 AI 平台的自动化
  - 注册账号自动化
  - 任何替代真人身份的功能
```
