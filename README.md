# KK · 5 分钟改善 AI 可读信息环境

> 开源 GEO 工具 · 给小品牌、个人创作者、独立开发者
> Open source GEO toolkit for the rest of us

**🚀 你只想 5 分钟搞定 GEO？跑 Phase 0** → [快速开始](./workflows/00-quickstart.md)

**🔬 想看真实数据？** → [N=5 多品牌实证](./case-studies/) | [战略综述](./STRATEGY.md) | [VERIFICATION](./VERIFICATION.md)

[English](#english) | [中文](#中文)

---

## 中文

### 是什么

KK 是一个 [Claude Code](https://claude.com/claude-code) skill，帮**小品牌、个人创作者、独立开发者** 5 分钟内改善 AI（ChatGPT、Perplexity、Claude、Gemini、豆包、元宝、Kimi 等）可抓取、可理解、可引用的信息环境。

不是给企业的复杂 SaaS，是给所有人的简单工具。

**核心定位**：
- ✅ 5 分钟基础部署（Phase 0）→ 补齐 AI 可读基础资产
- ✅ 完整 5 阶段流程（Phase 1-5）→ 系统化监测和优化 AI 推荐可见度
- ✅ 中文 + 英文双语（覆盖国内 7 + 海外 5 个 AI）
- ✅ 开源 + 免费 MIT 协议

### 解决什么问题

AI 已经成为新一代搜索入口，但每个 AI 都有自己的"老巢"内容生态：

- 豆包优先吃**抖音/头条**
- 腾讯元宝优先吃**微信生态**
- Kimi 大量引用**知乎**
- ChatGPT 重度依赖 **Wikipedia + Bing**
- Perplexity 47% 引用来自 **Reddit**
- Grok 实时拉 **X/Twitter**

发对地方才有用。KK 帮你弄明白：**发什么、发哪、怎么发不被封**。

### 能做什么（V1）

四件套交付：

| 模块 | 输出 | 自动化 |
|---|---|---|
| 📊 **诊断报告** | 品牌当前在各 AI 入口的曝光现状 | 自动 |
| 🔧 **自有站部署包** | Schema / llms.txt / robots.txt / Merchant Feeds | 全自动生成 |
| 🗺️ **内容投放地图** | 各 AI 入口的"喂料"策略 + 模板 | 自动生成方案 |
| 📖 **合规手册** | 国内+海外发布规则 + 避坑清单 | 自动 |

### 安装

```bash
# 1. 克隆到本地
git clone https://github.com/your-org/kk.git ~/.claude/skills/kk

# 2. 在任何项目目录启动 Claude Code
claude

# 3. 让 KK 接管
> 用 KK 帮我做 GEO
```

### 使用

```
> 用 KK 帮我做 GEO

KK: 你好，我是 KK。先了解你的品牌：
   - 品牌名字？
   - 主营什么？
   - 目标市场是国内、海外，还是双线？
   - ...

[KK 走完问答 → 跑诊断 → 生成部署包 → 输出投放地图 + 合规手册]
```

### 为什么不只是电商

KK 不限品类。任何想被 AI 推荐的品牌/内容创作者都能用：

- 🛍️ 电商品牌（"推荐一款500元以下的XX"）
- 💼 SaaS 工具（"有什么好的项目管理软件"）
- 🎓 知识付费（"X 领域有哪些值得关注的人"）
- 🏥 服务机构（注意合规！医疗/医美严格管制）
- 📱 应用产品（"有什么好用的XX 类 App"）

### 路线图

- ✅ **V1.3（当前）**：完整顾问能力 + 多品牌实证 + V2 开发框架
  - 5 阶段流程：诊断 / 部署 / 投放 / 合规 / 自动化预览
  - OpenAI Commerce Feed 模板（需平台审核，不保证收录或展示）
  - 12 个 AI 平台采集机制详细汇总（含国内 7 个）
  - 4 个真实品牌 Day 0 baseline / 初测案例（KK / 火火兔 / if 果酒 / 普渡机器人）
  - 14 个 GEO 竞品深度情报（Profound / PallasAI / AthenaHQ / Bluefish 等）
- 🚧 **V2.0（开发中）**：AI Agent 内容生成 + Shopify MCP 自动化
  - 对标 PallasAI 的 AI Agent 内容生成（开源版）
  - Shopify 商品 schema 批量嵌入（Shopify 官方 MCP）
  - 半自动内容发布（Twitter/X / LinkedIn —— 起草+人确认）
  - 见 `v2-development/`
- 🔜 **V2.1**：周度 AI 引用自动监测（browser MCP）
- 🔜 **V3**：多品牌 dashboard

### KK vs Profound / PallasAI / Auriti

| 维度 | KK | Profound | PallasAI | Auriti |
|---|---|---|---|---|
| 形态 | 开源 Claude Code skill | $1B SaaS | SaaS | 开源 |
| 价格 | 免费 | 贵（企业级）| 付费 | 免费 |
| 国内 AI 覆盖 | ✅ 7 个 | ❌ | 部分 | ❌ |
| 部署文件生成 | ✅ 12 个 | ❌ | ❌ | 部分 |
| AI Agent 内容生成 | 🚧 V2.0 | ❌ | ✅ | ❌ |
| 多品牌实验数据 | ✅ 公开 N=5 | ✅ 私有 | ❌ | ❌ |
| 合规模块 | ✅ | ❌ | ❌ | ❌ |

详见 [`case-studies/competitive-intel.md`](./case-studies/competitive-intel.md)。

### 诚实声明

KK 的知识库基于**公开文档 + 第三方实证研究**。但有几点必须说清楚：

- ⚠️ **llms.txt 仍是"未来保险"**：2026 年 4 月数据显示主流 AI 不真读，10% 站点采用，KK 仍生成它（成本极低）但不夸大效果
- ⚠️ **平台规则会变**：建议每月检查 `knowledge/compliance-*.md` 是否需要更新
- ⚠️ **闭环验证需要时间**：KK 帮你部署后，AI 引用变化通常 30-90 天才显现

详见 `VERIFICATION.md` 和 `case-studies/`。

### 公开实验：N=5 多品牌验证

为了证明 KK 真的有用，我们做 **5 个并行实验**：

| 实验 | 类型 | 状态 | 链接 |
|---|---|---|---|
| 🐕 KK on KK（开源工具） | Tool | 🟢 Day 0 完成 | [查看](./case-studies/kk-on-kk/day-0/baseline-report.md) |
| 🐰 火火兔（早教硬件） | C 端电商 | 🟢 Web + AI APP 文本基线完成 / 截图待补档 | [查看](./case-studies/seed-001-huohuotu/day-0/baseline-report.md) |
| 🍸 if 果酒（淘宝 if酒类旗舰店）| C 端电商 | 🟢 Web + AI APP 主体纠偏文本完成 / 发布前内容草稿已生成 / 截图待补档 | [查看](./case-studies/seed-002-if-fruit-wine/day-0/baseline-report.md) |
| 🤖 普渡机器人（服务机器人）| B2B | 🟢 Web + 中文 AI APP 文本基线完成 / 英文待补跑 | [查看](./case-studies/seed-003-pudu-robotics/day-0/baseline-report.md) |
| ✍️ 第 5 个种子用户 | TBD | 🔜 招募中 | [申请](./case-studies/seed-users/recruitment-post.md) |

每个品牌都有真实 Day 0 baseline 数据。30/60/90 天后追踪对比。

**为什么 N=5**：N=1 是故事，N=5 是数据。一个失败可能是品牌问题；3 个失败 = 方法论问题。

**对照组**：每个品牌都跟同品类竞品做对照（Auriti / AutoGEO / Gego / SheepGeo 等已建立 baseline）。

数据全部公开 commit 进仓库，**包括失败的部分**。详见 [`case-studies/multi-brand-design.md`](./case-studies/multi-brand-design.md)。

### 想当种子用户？

我们也想用 KK 在真实品牌（电商/SaaS/服务业）上做验证。如果你愿意当种子用户：

- ✅ 我们免费帮你跑完整 KK 流程
- ✅ 30 天免费跟踪 + 调整
- ✅ 数据匿名化处理（同意公开则可作为案例）
- ❌ 我们不要你账号密码，不替你发任何内容

[GitHub Issue 申请](https://github.com/your-org/kk/issues/new)（仓库公开后链接生效）

### 协议

MIT License - 免费用，免费改，免费商用。

### 关于

KK 由 [GEO Lab] 团队开源维护。我们做电商服务，KK 是我们送给社区的礼物 —— 也是我们与你建立连接的方式。

---

## English

### What is KK

KK is a [Claude Code](https://claude.com/claude-code) skill that helps brands build auditable, AI-readable information assets and monitor recommendation visibility across AI assistants (ChatGPT, Perplexity, Claude, Gemini, Grok, Doubao, Yuanbao, Kimi, etc.).

Not another audit-and-score tool. KK actually **does the work**.

### Why KK

Each AI has its own preferred "feeding ground":

- **Doubao** → Douyin / Toutiao (ByteDance ecosystem)
- **Yuanbao** → WeChat Official Accounts (Tencent ecosystem)
- **Kimi** → Heavy Zhihu citations
- **ChatGPT** → Wikipedia + Bing index
- **Perplexity** → 47% Reddit citations
- **Grok** → Live X/Twitter feed

Publishing to the right place matters. KK figures out: **what to publish, where, and how — without getting banned**.

### Deliverables (V1)

| Module | Output | Automation |
|---|---|---|
| 📊 **Diagnostic Report** | Current brand visibility across AI entry points | Auto |
| 🔧 **Site Deployment Pack** | Schema / llms.txt / robots.txt / Merchant Feeds | Fully auto |
| 🗺️ **Distribution Map** | Per-AI strategy + content templates | Auto-plan |
| 📖 **Compliance Manual** | China + Global publishing rules + risk checklist | Auto |

### Install

```bash
git clone https://github.com/your-org/kk.git ~/.claude/skills/kk
claude
> Run KK on my brand
```

### License

MIT
