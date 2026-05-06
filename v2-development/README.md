# KK V2 开发路线图

> V2 = V1.x（顾问角色）+ 浏览器自动化（手脚角色）
> 总思路：**AI 不模拟真人，只在用户授权 session 里操作**

---

## V2 模块清单

| 模块 | 状态 | 优先级 | 依赖 |
|---|---|---|---|
| Shopify MCP 集成 | 🟢 可立即开发（官方 MCP 已发布 2026.4）| P0 | Shopify Dev MCP |
| GitHub API 集成 | 🟢 可立即开发 | P0 | gh CLI（已有） |
| Bing Webmaster API 集成 | 🟢 可立即开发 | P1 | Bing API key |
| Google Search Console API | 🟢 可立即开发 | P1 | Google OAuth |
| WordPress REST API | 🟢 可立即开发 | P1 | site URL + admin |
| Twitter/X 半自动 | 🟡 需 browser MCP | P2 | Claude in Chrome |
| LinkedIn 半自动 | 🟡 需 browser MCP | P2 | 同上 |
| AI 引用自动监测 | 🟡 需 browser MCP | P2 | 各 AI 账号 |
| 多品牌 dashboard | 🔴 V3 | - | 数据后端 |

---

## 文件清单

```
v2-development/
├── README.md                       # 本文件
├── shopify-mcp/                    # Shopify 集成
│   ├── setup.md                    # 安装步骤
│   ├── workflows.md                # KK 工作流
│   └── examples.md                 # 使用示例
├── github-api/
│   ├── setup.md
│   └── workflows.md
├── webmaster-tools/
│   ├── bing-setup.md
│   └── google-setup.md
├── wordpress/
│   └── setup.md
└── browser-automation/
    ├── claude-in-chrome.md         # 浏览器 MCP 装填
    ├── safety-protocol.md          # 安全协议
    └── monitoring-workflows.md     # AI 引用监测自动化
```

---

## 开发优先级

### P0（V2.0 必做，基于已有成熟技术）

#### 1. Shopify MCP 集成
**为什么 P0**：
- ✅ Shopify 官方 MCP server 2026.4.9 发布
- ✅ Shopify/Etsy 商家自动接入 ChatGPT Commerce + Perplexity
- ✅ KK 用户里电商品牌占比最大

**KK 应用**：
- Phase 3 自动化：嵌入 schema 到商品页
- Phase 4 自动化：批量更新商品描述（按 AI 友好格式）
- Phase 5 自动化：合规检查（不带绝对化用语）
- Day 30/60/90：自动 pull 销量数据 + AI 引用变化对比

#### 2. GitHub API 集成
**为什么 P0**：
- ✅ 已有官方支持
- ✅ KK 自己就是 GitHub 项目，dogfood 闭环
- ✅ 案例研究 commit 自动化

**KK 应用**：
- Day 0/7/14/30 自动生成 case study commit
- 数据可视化（GitHub README badges）

### P1（V2.1，工具型，用户配置后 KK 自动调用）

#### 3. Bing Webmaster Tools API
- 自动提交 sitemap
- 抓取爬虫日志
- URL inspection 批量

#### 4. Google Search Console API
- 同上 + AI Overview 监测

#### 5. WordPress REST API
- 自动嵌入 schema 到 post head
- 批量更新文章 meta

### P2（V2.2，需 browser MCP）

#### 6. Twitter/X 半自动
- KK 起草长帖 → 填到 X compose 框 → 用户审核 → 用户点发布
- 监测发布后 24h engagement → 反馈到下次起草

#### 7. AI 引用自动监测
- 每周自动跑 KK Phase 2（重诊断）
- browser MCP 打开各 AI APP，自动问 target_queries
- 截图 + 提取引用源
- 对比基线 → 生成趋势报告

---

## 安全协议（V2 必须严格遵守）

### 永远不做
- ❌ 注册新账号（任何平台）
- ❌ 输入手机/邮箱进行验证
- ❌ 同意 TOS/隐私政策点击
- ❌ 发送付款动作
- ❌ 修改账户安全设置（密码、2FA、绑定手机）
- ❌ 多账号间切换（防误操作）
- ❌ 国内反 AI 平台（小红书/知乎/抖音/公众号）的发布自动化
- ❌ Reddit 主帖自动发布
- ❌ Wikipedia 自动编辑

### 关键节点必须人确认
- ✅ "即将操作 X，确认 [Y/n]"
- ✅ 发布前最终预览
- ✅ 任何破坏性操作（删除、修改）

### 错误处理
- 任何步骤失败 → 立即停止 → 错误日志给用户
- 不"硬跑"绕过 captcha
- 不重试网络问题超过 3 次

---

## V1 vs V2 对比

| 能力 | V1.x | V2 |
|---|---|---|
| 策略输出 | ✅ 完整 | ✅ 完整 |
| 内容草稿生成 | ✅ 模板辅助 | ✅ + 自动批量化 |
| 自有站部署文件 | ✅ 生成下载 | ✅ + 自动嵌入到站点 |
| Bing/Google 提交 | 🟡 给步骤说明 | ✅ API 自动 |
| Shopify 商品优化 | 🟡 给 patch 建议 | ✅ API 直接更新 |
| Twitter 发布 | ❌ 复制粘贴 | ✅ 起草 + 人审 + 自动发 |
| 周度诊断 | 🟡 用户手动跑 | ✅ 定时自动 |
| 多品牌管理 | 🟡 一次一个 | ✅ 并行 |

---

## 用户配置流程（V2 完成后）

```bash
# 第一次设置
cd /Users/sylvan/GEO  # KK 安装目录
claude
> 配置 KK V2 自动化

KK V2: 你想启用哪些自动化集成？
[ ] Shopify MCP (推荐 - 自动接入 ChatGPT/Perplexity)
[ ] GitHub API (推荐 - 案例研究自动化)
[ ] Bing Webmaster Tools (建议 - ChatGPT 重要)
[ ] Google Search Console (建议 - Gemini 重要)
[ ] WordPress (如有)
[ ] Browser MCP (Twitter/X、AI 监测)

KK V2: 好，开始配置 Shopify...
[KK 引导用户输入 store URL + API key]
[KK 测试连接]
[KK 配置完成 → 后续 KK Phase 3-5 都可调用]
```

---

## 开发分工建议

如果你有团队：

**Solo 1-2 周**：
- Shopify MCP 集成（基于官方）
- GitHub API 工作流
- KK Phase 3-5 自动化

**Team 4-8 周**：
- 加 Bing/Google Webmaster API
- 加 WordPress / Ghost 等
- Browser MCP 安全协议 + 半自动工作流

**Team 8-16 周**：
- AI 引用自动监测（每周自动跑 Phase 2）
- 多品牌 dashboard
- V3 准备
