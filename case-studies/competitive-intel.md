# 竞品深度情报 + KK 开源破局策略

> **更新日期**：2026-04-28
> **核心问题**：用户原话 "把他们的核心部分开源出来我们就赢了"
> **答：是的，但要选对"哪个核心"**

---

## 一、GEO 赛道融资格局（2026.4 截至）

| 公司 | 融资 | 估值 | 核心定位 | 是否开源 |
|---|---|---|---|---|
| **Profound** | $96M Series C (2026.2) | **$1B** | 企业级 GEO 监测 + 优化 | ❌ |
| **AthenaHQ** | $2.2M Seed (2025.6, YC) | - | YC 加持，100+ 付费客户 | ❌ |
| **Bluefish AI** | $5M | - | "Source Graph" 方法论 | ❌ |
| **Goodie AI** | 全套 GEO ($495/月) | - | AI-native 全套 | ❌ |
| **Geoptie** | 低价位 ($49/月) | - | 平价 SaaS | ❌ |
| **PallasAI** | 未披露 | - | **AI Agent 自动生成内容** | ❌ |
| **Peec AI** | 未披露 | - | 营销团队分析 | ❌ |
| **Visiblie** | 未披露 | - | 监测为主 | ❌ |
| **Scrunch** | 未披露 | - | "AI customer experience" | ❌ |
| **OpenLens** | 免费 | - | BYOK 监测 | 🟡 部分 |
| **GetCito** | 免费 | - | 自称"world's first open-source" | ✅ |
| **Auriti-Labs** | 免费 | - | Claude Code skill 审计 | ✅ |
| **Mangools AI Search Grader** | 免费工具 | - | 监测打分 | ❌ |
| **HubSpot AEO Grader** | 免费工具 | - | 监测打分 | ❌ |

**结论**：
- 总融资 **$200M+**（Profound + AthenaHQ + Bluefish 等）
- **没一个真正全栈开源**（GetCito 自称但功能薄）
- 这就是 KK 的开源杠杆

---

## 二、Profound 深度拆解（赛道领头羊）

### 商业模式
- 企业级 SaaS，按订阅
- 服务 700+ 企业客户
- 财富 500 强 10% 是客户

### 核心方法论（值得开源）

**1. Profound Index（每周可见性分数）**
```
每天爬 ChatGPT 的真实回答
→ 实体提取识别品牌出现
→ 计算品牌可见性 % (mentioned / total responses)
→ 周更新分数
```

**KK 能开源的版本**：
- 每周自动跑（用 KK V2 browser MCP）
- 跑用户的 target_queries
- 计算"KK Score"
- 对比上周、同行业

**2. Conversation Explorer**
```
监听真实用户问 AI 的问题
→ 识别 trending queries
→ 对比品牌覆盖度
→ 找 gap（哪些 query 你没出现）
```

**KK 能开源的版本**：
- 用户提供已知 target_queries 集合
- KK 自动派生相关 queries（自然语言变体）
- 跑诊断
- 找 "你没出现但应该出现" 的 query

**3. Industry Rankings**
- 横向对比同行业品牌
- 周度趋势

**KK 能开源的版本**：
- N=5 多品牌实验已经在做
- 可对比 KK 用户 vs 行业基线

**4. Citation vs Mention 双指标**
- Citation：含链接的引用
- Mention：仅提名字
- KK 已有，强化数据收集

### Profound 的护城河
- ✅ **真实用户 prompt 数据**（millions/day）：他们买的，KK 拿不到
- ✅ 企业级支持 + SLA
- ❌ 但产品逻辑、方法论可开源
- ❌ 但通用爬虫 + 评分算法可开源

**KK 怎么打**：
- 用 ✅ 中开源 Profound 的"产品逻辑"和"诊断方法"
- 不跟他比"用户级 prompt 数据"（他赢）
- 比"任何品牌都能用、免费、开源"

---

## 三、PallasAI 深度拆解（用户特别提到）

### 网站
[pallasai.io](https://www.pallasai.io/)

### 核心定位
> "AI Search Engine Optimization Platform | Make Brands Appear in AI Answers"

### 核心功能（公开信息）

**1. 监测 + 分析**
- 实时监测 ChatGPT、DeepSeek、豆包、Perplexity
- 智能计算品牌可见性分数
- 量化 AI 时代品牌曝光
- 竞品对比（深度交叉分析）
- 多维度仪表板

**2. AI Agent 自动内容生成（⭐ 最值得开源的部分）**
- "AI Agent-driven automated content generation workflow"
- "One-click output of high-quality AEO content"
- 个性化优化策略（基于 AI 分析）
- 自动生成营销定向图

**3. 跟踪 + 报告**
- 趋势洞察
- 多维度对比
- 智能仪表板

### KK 怎么对标 PallasAI

| PallasAI 功能 | KK 现状 | KK 路线图 |
|---|---|---|
| AI 监测 | V1.1 部分（手动 Phase 2 诊断）| V2.2 自动化（browser MCP）|
| 可见性分数 | V1.1 有公式 | V2.0 标准化 + 周报 |
| 竞品对比 | V1.2 多品牌 baseline | V2.1 自动 |
| **AI Agent 内容生成** | V1.x **没有**（只给模板） | V2.0 必做 |
| 营销定向图 | V1.x 没有 | V3 |

### 关键发现：PallasAI 的核心差异化是"内容生成"

如果用户说"开源 PallasAI 核心就赢"，最需要开源的就是：

**🎯 AI Agent 自动内容生成 Workflow**

这正是 KK V2.0 应该重点开发的。

### KK V2.0 内容生成 spec（向 PallasAI 看齐 + 超越）

```
输入：
- brand.yaml（品牌画像）
- KK Phase 2 诊断（缺什么内容）
- KK Phase 4 策略（要发哪个平台）

KK Agent 工作流：
1. 选题 Agent：
   - 基于 target_queries + 缺口分析
   - 生成 N 个候选选题
   - 用户筛选 / 调整

2. 大纲 Agent（per platform）：
   - 公众号：长文 1500-3000 字 + FAQ + 数据
   - 知乎：900-2000 字 + 利益相关 + 多角度
   - Reddit：discussion-style + 9:1 rule
   - Twitter/X：5-15 推 thread
   - 等等（用 templates/content/）

3. 草稿 Agent：
   - 写第一稿
   - 嵌入合规检查
   - 嵌入 Schema 标记建议（for blog 类）

4. 风格 Agent：
   - 调整为该平台特定语气
   - 个性化变体（避免模板化检测）
   - 真人感增强（避免 AI 文风）

5. 校验 Agent：
   - 合规自检
   - 平台规则自检
   - 事实校验（基于 brand.yaml 信息）

6. 输出：
   - 可复制粘贴版本
   - 半自动发布版本（V2.2 + browser MCP）
   - 调度建议
```

这就是 PallasAI 的 "AI Agent 自动内容生成" 的开源版本。**而且比他们更完整**（有合规模块）。

---

## 四、AthenaHQ 拆解（YC 派）

### 创始人
- ex-Google Search 团队
- ex-DeepMind

### 融资 + 进展
- $2.2M seed (YC, FCVC, Red Bike, Eli Schwartz angel)
- 100+ paying customers
- 价格：$295/月

### 核心特点
- AEO + GEO 双概念
- 平台 covered：ChatGPT, Gemini, Perplexity, Claude, Copilot, DeepSeek
- "AI Content Ranking Optimization Suite"

### KK 对标
- KK 已覆盖更多平台（含国内 6 个 AI）
- KK 是开源 + 免费
- KK 缺的：他们的"AI Content Ranking Optimization Suite" 算法

**怎么打**：把 KK 的 ranking-signals.md 实证化，每个 ranking factor 带数据。这已经是我们的方向。

---

## 五、Bluefish AI 拆解（Source Graph 派）

### 融资
- $5M

### 核心方法论
- "Source Graph"：可视化 Wikipedia、forums、PDFs 如何影响 AI 输出
- 实时多引擎可见性
- 高级指标

### KK 对标
- KK V1.2 的 "ranking-signals.md" 已经做类似事
- 但没做 graph 可视化（V3 候选）

**怎么打**：开源一个简化版 source graph 工具（输入 brand → 输出哪些 source 在引用你 + 影响力分布）。

---

## 六、Goodie AI / Geoptie / Peec AI 拆解（中长尾）

| 工具 | 价格 | 特点 |
|---|---|---|
| Goodie AI | $495/月 | 全套，营销叙事强 |
| Geoptie | $49/月 | 平价 SaaS，长尾 |
| Peec AI | 未披露 | 营销团队聚焦 |
| Visiblie | 未披露 | 监测主导 |
| Scrunch | 未披露 | "AI customer experience" |

**共同特点**：
- 都不开源
- 都是 SaaS
- 大多是 ChatGPT/Perplexity/Gemini 监测 + 部分优化
- 没一个做"国内 7 个 AI 平台"的（KK 优势）

**KK 怎么打**：
1. 国内 AI 覆盖（豆包/元宝/Kimi/文心/DeepSeek/通义/混元）
2. 中英双语
3. 开源免费
4. **合规模块**（无人覆盖）

---

## 七、Auriti-Labs vs KK（直接竞品）

### Auriti-Labs/geo-optimizer-skill
- 开源 Claude Code skill
- 47 项审计基于 Princeton KDD 2024
- **审计-only**，不生成部署文件、不出投放策略

### KK
- 开源 Claude Code skill
- 5 阶段流程：诊断 + 部署 + 投放 + 合规 + V2 自动化
- **不只审计**，全套交付

**直接对比**（KK 优势）：

| 维度 | Auriti | KK |
|---|---|---|
| 审计能力 | ✅ 47 项 | ✅ 35+ 项（基于实证）|
| 部署文件生成 | 部分 | ✅ 12 个（schema + llms.txt + robots.txt + Merchant feeds + OpenAI Commerce Feed） |
| 投放地图 | ❌ | ✅ 各 AI 入口 + 各平台规则 |
| 合规手册 | ❌ | ✅ 国内 + 海外双轨 |
| 国内市场 | ❌ | ✅ 一等公民 |
| OpenAI Commerce Feed | ❌ | ✅ |
| 多品牌实验 | ❌ | ✅ N=5 公开实验 |
| 自动化 (V2) | ❌ | 🚧 Shopify MCP / Browser MCP |

**KK vs Auriti 的护城河**：垂直深度 + 跨境 + 合规 + 实证数据。

---

## 八、KK 的"开源破局"完整策略

### 8.1 我们要"开源什么部分"才能赢

**第一优先（V2.0 必做）**：
🎯 **AI Agent 自动内容生成** —— 这是 PallasAI 的核心，所有 SaaS 都有，但都不开源。

如果 KK 开源了：
- 用户用 KK + Claude API key（自己的，不走 KK 的）
- 一键生成 N 篇平台优化内容
- 半自动发布（V2.2）
- → 整个 SaaS 价值链被 commoditize

**第二优先（V2.1）**：
🎯 **AI 引用自动监测** —— Profound 的核心。
- KK 用 browser MCP 每周自动跑
- 输出 "Profound Index" 等价的 KK Score
- 全开源，用户自己跑

**第三优先（V2.2）**：
🎯 **多品牌 dashboard** —— 中小代理商最需要的。
- KK 的电商服务用户能管 10+ 品牌
- 完全开源

### 8.2 我们不开源（也开不了源）的部分

❌ Profound 的"百万级真实用户 prompt 数据" → 商业 deal 拿到的，KK 拿不到
❌ AthenaHQ 的"YC 网络" → 资源 not 软件
❌ 企业级 SLA → 服务非软件

**KK 不跟他们抢这些，做开源做得到的部分。**

### 8.3 开源杠杆 → 商业变现路径

```
KK 开源工具 (免费)
    ↓
吸引品牌方 / 创业者用
    ↓
他们发现 KK 帮他们看到 AI 引用率提升
    ↓
但要把效果做大需要
    ↓
"内容运营人力 + 平台运营经验"
    ↓
来找 KK 团队（你做电商服务）
    ↓
你的电商服务变现
```

**KK 的 funnel 不是 SaaS 订阅，是"帮你跑 GEO 工具 → 你需要更深运营 → 找我们做电商服务"**。

这跟 Profound 的商业模式正交，反而能合作（"用免费 KK 跑诊断 → 决定要不要上 Profound 企业级"）。

---

## 九、立即可做的"开源破局动作"

### 第 1 周（公开赛道全图）
1. 写一篇知乎 / Medium 长文：《我研究了 14 个 GEO 工具（含 Profound、PallasAI、AthenaHQ），现在开源他们的核心方法》
2. 把 KK 仓库 README 加一张"KK vs 14 个 GEO 工具"对比表
3. 公开 Day 0 数据：KK / 火火兔 / if / 普渡

### 第 2-4 周（V2 内容生成 Agent 开发）
1. 实现 PallasAI 等价的 AI Agent 内容生成
2. 在 KK on KK 实验中跑（dogfooding）
3. 用真实数据证明效果

### 第 5-8 周（V2.1 + 监测自动化）
1. Browser MCP 集成（Claude in Chrome）
2. 周度自动监测
3. 多品牌 dashboard 雏形

### 第 9-12 周（市场拓展）
1. 招募 4 个种子用户全部上线
2. 月度公开数据
3. 开始 OEM / 合作（电商服务变现）

---

## 十、风险和应对

### 风险 1：Profound 等大厂"用钱砸"营销
**应对**：KK 开源 + 数据公开 + 失败诚实 = 长期社区信任 > 短期烧钱

### 风险 2：被定义为"穷人版 Profound"
**应对**：明确定位"全栈开源 + 跨境 + 合规"，不只是"低价 Profound"

### 风险 3：复制 KK 的人多
**应对**：我们最早 + 数据最好（多品牌实验）+ 中文社区先发 + 持续迭代

### 风险 4：AI 平台政策变化
**应对**：KK 的核心是"理解机制 + 持续适配"，平台变了 KK 跟着更新

---

## 十一、终局：KK 的胜利长什么样

如果一切按计划，1 年后：

- **GitHub stars 5,000+**
- **N=10+ 品牌长期跑数据**
- **GEO 圈"开源标准"地位**
- **Profound / PallasAI 等付费 SaaS 的 funnel 上游（用户先用 KK，再决定付费 SaaS）**
- **KK 团队的电商服务变现稳健**

**这是个开源 + SaaS 双赢的局**。
- KK 不抢 Profound 的企业市场
- Profound 的客户大概率也用 KK 做日常监测
- KK 把"中小品牌 GEO"市场标准化

---

## 十二、给团队的最后一句话

PallasAI 之所以让你警觉，是因为他们靠"自动化生成内容"快速融到资。

我们开源它就赢了 ✅

但同时要诚实承认：
- KK 当前 V1.2 还**没**实现 AI Agent 内容生成
- 这是 V2.0 的 P0 任务
- 没做之前，"我们就赢了" 是目标不是现状

✅ 现在做：V2.0 的内容生成 Agent
✅ 同时做：N=5 多品牌实验跑起来
✅ 同时做：发声（讲 KK vs PallasAI/Profound 的对比）

3 个月后回头看，能不能赢就揭晓。
