# KK on KK · 30 天行动计划

> 这不是市场计划，是**真实可执行的实验**。每个动作都对应一个测量点。

---

## 实验目标

证明（或证伪）：用 KK 给 KK 自己做 GEO，能在 30 天内显著提升 AI 引用率。

---

## 阶段划分

### Week 1（Day 1-7）：GitHub 公开 + 基础设施

#### 必做
- [ ] **Day 1**：GitHub 仓库公开（private → public）
- [ ] **Day 1**：仓库 README 更新（含 Day 0 baseline 链接、metrics badges）
- [ ] **Day 1**：建一个简单的落地页（GitHub Pages 即可）
  - 域名：暂用 `your-org.github.io/kk` 或买 `kk-geo.com`
  - 内容：3 句话讲清楚 KK 是什么 + 5 阶段流程图 + GitHub 链接 + 安装命令
- [ ] **Day 2**：用 KK 给落地页做完整 deploy（schema、llms.txt、robots.txt、ai.txt、ai-summary.json）
- [ ] **Day 2**：提交 Bing Webmaster + Google Search Console 验证 + sitemap
- [ ] **Day 3**：申请收录 Awesome 列表
  - amplifying-ai/awesome-generative-engine-optimization
  - DavidHuji/Awesome-GEO
  - izak-fisher/generative-engine-optimization-tools
- [ ] **Day 4-7**：服务器日志监测，看哪些 AI 爬虫来了

#### 测量
- Day 7：跑 `tests/run_tests.py` 重新验证
- Day 7：手动问各 AI "open source GEO tool"，记录是否提及（预期：仍未提及，太早）
- Day 7：服务器日志统计：GPTBot/ClaudeBot/PerplexityBot/Bytespider 各来过几次

---

### Week 2（Day 8-14）：内容铺设 第一波

#### 必做
- [ ] **Day 8**：Show HN 发布（周一/周二上午 9 点 EST）
  - 标题：`Show HN: KK – Open source GEO toolkit (Chinese + English) for Claude Code`
  - 文案见 `launch/show-hn.md`
- [ ] **Day 8**：即刻发首帖（用户中文创业圈，转发率高）
  - 文案见 `launch/jike.md`
- [ ] **Day 9**：知乎专栏写一篇深度文
  - 标题：《我做了开源 GEO 工具，用它给自己做 GEO —— Day 0 数据公开》
  - 文案见 `launch/zhihu.md`
- [ ] **Day 9**：V2EX、少数派、CSDN 同步发
- [ ] **Day 10**：写一篇专门讲 OpenAI Commerce Feed 的深度文（信息差牌）
  - 标题：《我研究了 ChatGPT Shopping 真实数据接口，发现所有 GEO 工具都漏了一个通道》
- [ ] **Day 11**：Twitter/X 发英文长帖
  - 同步推 GitHub 链接 + Day 0 数据
- [ ] **Day 12-14**：Reddit r/SaaS、r/EntrepreneurRideAlong（小心 9:1 规则）

#### 测量
- Day 14：手动问各 AI 同样 query
  - "open source GEO tool" → KK 应该开始出现（哪怕排名靠后）
  - "中文 GEO 工具开源" → KK 出现概率最高（蓝海 query）
  - "Claude Code GEO skill" → KK 应该至少进入 top 10

- Day 14：GitHub stars 统计
- Day 14：Hacker News 排名 / 评论数
- Day 14：对照组同样 query，看排名变化

---

### Week 3（Day 15-21）：基础设施信号增强

#### 必做
- [ ] **Day 15**：被引用源加固
  - 提交到更多 Awesome 列表
  - 在自己的博客 + Medium 同步 Day 14 进展报告
- [ ] **Day 16**：写第二篇深度文 《30 个开源 GEO 项目深度对比》（含 KK，但客观）
  - 同步发知乎、Medium、Substack
- [ ] **Day 17**：联系 GEO 行业已有内容创作者（Profound、Otterly.AI 博客作者）
  - "嘿我们做了个开源工具，可能值得加入你们的对比清单"
- [ ] **Day 18**：参与社区讨论
  - HN 上其他 GEO 相关帖子留有价值评论（不要硬推 KK）
  - r/SaaS 真实分享经验
  - 知乎"AI 搜索优化"话题持续答主输出
- [ ] **Day 19-21**：根据 Day 14 数据反馈，**强化薄弱平台**
  - 哪个 AI 还没引用 → 针对该 AI 的"老巢"加投

#### 测量
- Day 21：完整诊断（同 Day 0 query 列表）
- 对照组同样查询
- 计算 30 天 vs Day 0 的相对变化

---

### Week 4（Day 22-30）：复盘 + 公开数据

#### 必做
- [ ] **Day 25**：写《KK on KK · Day 30 复盘》
  - 数据全公开，包括失败的部分
  - 哪些假设被验证了，哪些没有
  - 调整后续策略
- [ ] **Day 27**：基于复盘，更新 KK 知识库
  - 实证数据加进 `knowledge/ranking-signals.md`
  - 失败的策略移除
- [ ] **Day 30**：发"30 天复盘帖"
  - HN / 即刻 / 知乎 / Twitter 全平台同步
  - 数据透明 + 失败诚实 = 二次传播

#### 测量
- Day 30：完整诊断报告 vs Day 0
- 关键指标：
  - GitHub stars
  - 各 AI 入口 KK 提及率
  - 对照组相对变化
  - 流量数据（落地页 GA）

---

## 关键 KPI

### 量化目标（Day 30）

| 指标 | Day 0 | Day 30 目标 | 严格目标 |
|---|---|---|---|
| GitHub stars | 0 | 50+ | 100+ |
| HN 评论数（如果上首页） | 0 | 50+ | 200+ |
| 各 AI 入口提及率均值 | 0% | 10% | 20% |
| Awesome 列表收录数 | 0 | 2 | 5 |
| 落地页独立访客 | 0 | 1000 | 5000 |
| 对照组（Auriti）相对优势 | -100% | -50% | 持平 |

### 失败定义

如果 Day 30 出现以下情况，**承认失败并公开复盘**：
- ❌ AI 引用率 ≤ 2%
- ❌ GitHub stars ≤ 10
- ❌ Awesome 列表 0 收录
- ❌ HN/即刻/知乎全部没火

失败原因诚实分析 → 调整策略 → 不删旧帖 → 继续 Day 60 实验。

---

## 资源需求

### 时间
- 第 1 周：20 小时（基础设施 + 落地页）
- 第 2 周：30 小时（内容创作密集）
- 第 3 周：15 小时
- 第 4 周：15 小时
- **总计：80 小时**

### 金钱
- 域名（可选）：~$10
- VPS（可选，如果不用 GitHub Pages）：$5/月
- **总计：~$30**

### 团队
- 最少：1 人（你自己）
- 推荐：2 人（你 + 1 个内容/运营）
- 理想：3 人（+ 1 个开发/运维）

---

## 风险预案

### 风险 1：HN 没上首页
**预案**：HN 是流量但不是唯一渠道。即刻/知乎/Twitter 任一个起来也行。

### 风险 2：AI 还是不引用 KK
**预案**：30 天太短。延长到 60-90 天。期间持续输出内容。

### 风险 3：竞品攻击 / 抄袭
**预案**：MIT 协议鼓励 fork。差异化在持续输出 + 中文+合规深度，单次抄袭难以复制。

### 风险 4：核心维护者没时间
**预案**：把实验拆解到任何人都能续接的状态（已 commit 进仓库的 30 天计划）。

---

## 给团队的最后一句话

这是个**公开的实验**。

如果成功 → 我们的电商服务获得最强 social proof
如果失败 → 我们至少诚实地学到了什么不行

两个结果都比"做了但没数据"好。
