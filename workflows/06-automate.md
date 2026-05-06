# Phase 6: Automate · 浏览器自动化执行（V2 预览）

> **状态**：V1.1 文档化 + 部分可用 / V2 全量集成
> **前提**：用户安装 Claude in Chrome MCP（或 Codex / 其他 browser MCP）

---

## 设计哲学

**核心原则**：AI 不创建账号、不模拟真人 —— **只在用户已授权的浏览器 session 里操作**。

| 角色 | 谁来做 |
|---|---|
| 账号注册 / 验证 | ❌ AI 做不了（需要人 + 手机号 + 实名） |
| 已登录浏览器里操作 | ✅ AI 通过 browser MCP 操作 |
| 决策 / 审核 / 发布 | 🟡 关键节点必须人确认 |
| 数据收集 / 监测 | ✅ AI 自动 |

---

## 自动化分级矩阵

### 🟢 全自动安全（AI 直接操作）

| 平台 | 任务 | 安全原因 |
|---|---|---|
| 自有站（WordPress/Ghost） | 发文章、嵌入 schema | 用户自己的资产 |
| Shopify | 商品页更新、schema 嵌入 | 同上 |
| Bing Webmaster Tools | 提交 sitemap、URL inspection | 工具型，无社交 |
| Google Search Console | 同上 | 同上 |
| GitHub | commit、PR、提 issue | 透明，可回滚 |
| 自有 GitHub Pages 落地页 | 全套部署 | 同上 |
| Perplexity Merchant Program | 商品 feed 提交 | 工具型 |

### 🟡 半自动（AI 起草 + 人审核 + 人点发布）

| 平台 | 任务 | 风险 |
|---|---|---|
| Twitter/X | 起草长帖 / 回复 | 反 AI spam 检测 |
| LinkedIn | 起草帖子 / 文章 | 同上 |
| Medium | 起草文章 | 内容质量管控 |
| 自有博客评论回复 | 起草回复 | 维护品牌口径 |
| Hacker News（评论） | 起草评论 | HN 反作弊严格 |
| Reddit（评论） | 起草评论 | 反 AI 检测 + sub 规则 |

### 🔴 不建议自动化（即使是已登录账号）

| 平台 | 原因 |
|---|---|
| 知乎（发回答） | 反 AI 检测严格 + 机构号需要资质 |
| 小红书（发笔记） | 2026.2 新规 + 反 AI 检测 |
| 公众号（发文章） | 编辑审核流程 + 内容合规 |
| 抖音 / B 站（发视频） | 视频生成另说 |
| Wikipedia（发编辑） | COI revert 风险 + 社区规则 |
| Reddit（发主帖） | 单次主帖被识破 = 域名封禁 |

---

## V1.1 当前可用的"半自动"工作流

即使没装 browser MCP，KK 现在能这样帮你：

### 工作流 A: 内容批量生产 + 待发布清单

```
1. KK 跑完 Phase 4，生成投放地图
2. KK 用对应内容模板批量生成 N 篇内容
   → output/content-batch/{platform}-{date}-{topic}.md
3. KK 生成"发布清单"
   → output/publishing-checklist.md
   - 每篇内容标好"发到哪个平台"
   - "什么时间发"
   - "标题、正文、标签都准备好"
   - "合规自检结果"
4. 你打开清单，复制粘贴到对应平台手动发
5. 发布后填回"已发布 URL"到清单
6. KK 用清单里的 URL 后续追踪
```

这个工作流在 **V1.1 立刻可用** —— 不需要任何新工具。

### 工作流 B: 跨平台数据收集

```
1. KK 给你一个"weekly check-in" prompt
2. 你打开各平台后台
3. 每个平台 1-2 分钟看一眼数据，告诉 KK
4. KK 汇总成进度报告
```

这是"人类做眼睛，AI 做脑子"。

---

## V2: 装上 browser MCP 后能做什么

如果用户在 Claude Code 里装了 [Claude in Chrome](https://claude.ai/chrome) 或类似 browser MCP：

### 能力升级 1: 自有站全自动部署

```python
# Pseudo-code: KK V2 流程
1. 跑完 Phase 3 生成所有 deploy 文件
2. 调用 browser MCP:
   - 登录用户的 Shopify/WordPress 后台（已有 session）
   - 自动嵌入 schema 到对应页面
   - 上传 llms.txt / robots.txt 到根目录
   - 提交 sitemap 到 Bing Webmaster + Google Search Console
3. 跑 schema validator 验证
4. 报告"部署完成"
```

**预计节省时间**：30-60 分钟手动操作 → 5 分钟自动。

### 能力升级 2: 半自动内容发布

```python
# Twitter/X 长帖自动起草 + 人确认
1. KK 生成 X 长帖（10-15 推）
2. 调用 browser MCP:
   - 打开 X 登录态
   - 填进起草框（不点发布）
3. 暂停等用户:
   - "已起草。请你检查后点发布。"
4. 用户检查 → 点发布 → 告诉 KK 结果
5. KK 记录"发布 URL + 时间"到 case-studies/
```

**这是关键设计**：AI 起草，人审核+发布。**不模拟真人，不绕检测**。

### 能力升级 3: 跨平台数据自动采集

```python
# 周度 KPI 收集
1. KK 调用 browser MCP:
   - 打开 Bing Webmaster Tools → 抓爬虫数据
   - 打开 Google Search Console → 抓索引数据
   - 打开 Twitter Analytics → 抓帖子数据
   - 打开 GitHub stars → 抓项目数据
2. 汇总到 case-studies/{brand}/week-N/metrics.json
3. 对比上周，生成 delta 报告
4. 告诉用户"这周新增 X、Y、Z"
```

### 能力升级 4: AI 引用监测

```python
# 每周一次 KK 重诊断（自动）
1. KK 调用 browser MCP 打开 ChatGPT / Perplexity / Claude / 豆包 / 元宝 / Kimi
2. 用户的 target_queries 一个个问
3. 截图 + 抓引用源
4. 自动生成本周诊断报告
5. 对比上周，找出变化
```

**这是真闭环验证的核心** —— 之前需要用户手动测试，V2 后自动化。

---

## V2 集成 browser MCP 的安全协议

### 必须的安全检查（AI 不能跳过）

KK V2 在调用 browser 之前必须确认：

```yaml
checks:
  - 用户授权了这次操作（有"go ahead"指令）
  - 浏览器 session 是用户当前活跃的
  - 没有跨网站操作（一次只操作一个平台）
  - 关键节点（点发布按钮）必须用户最终确认
  - 错误时立即停止（不"硬跑"绕过 captcha）
```

### 必须的人工 checkpoint

哪怕是"全自动"也要人确认的节点：

```
✅ "这是 KK 即将做的 5 个动作。逐项确认 [Y/n/skip]"
✅ "执行成功 / 失败：[详情]"
✅ "下一步：[X]。继续？"
```

### 绝对禁止 KK 做的事

即使技术上能做：

```
❌ 注册新账号
❌ 输入手机号 / 邮箱进行验证
❌ 点击"我同意 TOS / 隐私政策"
❌ 发送付款 / 支付动作
❌ 修改账户设置（密码、手机绑定等）
❌ 在多账号间切换（防止操作错号）
```

---

## V2 实现路线图

### Phase 6.1（最快可做）
- 自有站部署自动化（Shopify API / WordPress API）
- Bing/Google Webmaster Tools 自动提交
- GitHub commit / PR 自动化

### Phase 6.2
- Twitter/X 起草 + 人确认发布
- LinkedIn 起草 + 人确认
- Medium 起草 + 人确认

### Phase 6.3（最复杂）
- 周度 AI 引用自动监测
- 跨平台 KPI dashboard
- 失败时的自动重试 + 退化策略

### 不在路线图（永远不做）
- Reddit 自动发主帖（即使有账号）
- Wikipedia 自动编辑
- 任何中国平台（小红书/知乎/抖音/公众号）的反 AI 检测平台

---

## 给用户的现实建议

### 现在（V1.1）
```bash
# 你能立刻做的
1. 用 KK 跑完 5 阶段流程
2. 复制粘贴 KK 生成的内容到各平台手动发
3. 每周自己开 ChatGPT/Perplexity 测试 query
4. 数据回报 KK，让 KK 帮分析
```

### 60 天后（V2 集成完）
```bash
# 装上 Claude in Chrome 后
1. 跑 KK：自动部署到自有站
2. KK 起草所有内容，人确认后批量发
3. 每周自动监测 + 自动诊断报告
4. 你只看周度 dashboard，做调整决策
```

**预计效率提升**：手动操作时间 -80%，但**真闭环验证时间不变**（仍需 30-90 天）。

---

## 关键诚实声明

V2 浏览器自动化**解决的是"操作效率"问题**，不解决：

- ❌ 真闭环验证时间（仍需 30-90 天）
- ❌ 内容质量问题（垃圾内容自动化更糟）
- ❌ 平台反 AI 检测（高敏感平台仍要人）
- ❌ 真人互动需求（评论区灵魂还是要真人）

V2 的真正价值：**让单人 / 小团队能管多个品牌的 GEO**，而不是替代品牌的真人发声。

---

## V2 实现需要的技术依赖

```yaml
required:
  - Claude Code with Claude in Chrome MCP installed
  - 或 Codex CLI with browser tools
  - 或 任何支持 navigate/click/fill MCP 的 Claude/AI client

optional:
  - Cloudflare API (CDN 部署)
  - Shopify Admin API (商品同步)
  - WordPress REST API (内容发布)
  - GitHub API (已有官方支持)
  - Bing/Google Webmaster API
```

---

## 反思：V1.1 vs V2

V1.1 = "策略 + 内容工厂 + 合规手册"（顾问角色）
V2 = + "操作员"（手脚角色）

但 KK **永远不应该是真人替身**。它放大你的效率，不替代你的判断。

```
你的大脑 + KK 的策略 + KK 的手脚（V2） + 你的最终确认 = 高效安全的 GEO 运营
```
