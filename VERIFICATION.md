# KK 知识与功能验证清单

> 这是 KK 项目的"诚实声明"。
> 哪些是有官方文档/实证研究支撑的、哪些是合理推测、哪些是无法验证的。
> Last updated: 2026-04-28 (V1.1)

---

## 验证状态分类

- 🟢 **VERIFIED**：有官方文档或第三方实证研究支撑（带链接）
- 🟡 **REASONED**：基于多个来源推理得出，逻辑合理但无单一权威源
- 🔴 **ASSUMED**：行业常识或推测，未经严格验证，可能过时
- ⚠️ **UNVERIFIABLE**：本质上需要时间观察的（如"被 AI 引用率"）

---

## 一、AI 平台爬虫与准入规则

### 🟢 VERIFIED

| 事实 | 来源 |
|---|---|
| OpenAI 有 3 个爬虫（GPTBot/OAI-SearchBot/ChatGPT-User） | [OpenAI 官方文档](https://platform.openai.com/docs/gptbot) |
| Anthropic 有 3 个爬虫（ClaudeBot/Claude-User/Claude-SearchBot） | [Anthropic 官方文档](https://privacy.claude.com/en/articles/8896518) |
| Anthropic 支持 Crawl-delay | 同上 |
| Perplexity 有 PerplexityBot 和 Perplexity-User | [Perplexity 官方文档](https://docs.perplexity.ai/docs/resources/perplexity-crawlers) |
| Perplexity-User 一般忽略 robots.txt（用户主动） | 同上 |
| Google-Extended 仅用于 Gemini APP / Vertex AI 训练 | [Google 官方](https://developers.google.com/crawling) |
| 阻止 Google-Extended 不影响 Google 搜索/AI Overview | 同上（Google 官方明确） |
| Bytespider 不遵守 robots.txt | [Cloudflare 2026 报告](https://blog.cloudflare.com/control-content-use-for-ai-training/) |
| Perplexity 使用 stealth crawler 绕过 no-crawl | [Cloudflare 2026 报告](https://blog.cloudflare.com/perplexity-is-using-stealth-undeclared-crawlers-to-evade-website-no-crawl-directives/) |
| OpenAI Commerce Feed 用 SFTP push 模型 | [OpenAI Commerce Spec](https://developers.openai.com/commerce/specs/feed/) |
| Shopify/Etsy 商家自动接入 ChatGPT Commerce | [OpenAI 商家页](https://chatgpt.com/merchants/) |

### 🟡 REASONED

| 事实 | 来源 |
|---|---|
| 国内 AI 内容来源占比（豆包←抖音、元宝←公众号等） | 多个 SEO 行业分析（[白杨SEO](https://www.baiyangseo.com/blog/1112.html), [卢松松](https://lusongsong.com/info/post/18861.html)）+ 平台公开整合关系 |
| Kimi 知乎引用占比突出 | 行业实测但无官方占比数据 |
| 豆包优先抓字节系生态 | 字节官方业务关系 + 行业实测 |

### 🔴 ASSUMED

| 事实 | 风险 |
|---|---|
| 各 AI 入口的"占比%"具体数字 | 估算值，会随时间变化 |
| 通义千问内容来源 | 阿里未公开，仅推测 |
| DeepSeek 联网搜索后端 | 未官方公开（推测百度/必应内核） |

---

## 二、引用与排序信号

### 🟢 VERIFIED

| 事实 | 数据来源 |
|---|---|
| Wikipedia 是 ChatGPT 最大引用源（7.8%） | [Profound 2026 研究](https://www.tryprofound.com/blog/ai-platform-citation-patterns) |
| Reddit 是 Perplexity 最大引用源（46.7%） | 同上 |
| YouTube 占 Perplexity 13.9% | 同上 |
| ChatGPT 自发引用率 1% | [Nieman Lab 研究](https://www.niemanlab.org/2026/03/) |
| Claude 自发引用率 16% | 同上 |
| 一致 H 标题层级 +40% 引用率 | SE Ranking 2026 |
| 结构化数据 +73% Google AI Overview 选中率 | ALM Corp 2026 |
| 多模态内容 +156% 选中率 | ALM Corp 2026 |
| 品牌网络提及与 AI Overview 相关性 0.664 | ALM Corp 2026 |
| 反链与 AI Overview 相关性 0.218 | ALM Corp 2026 |
| 38% AI Overview 引用 URL 在 SERP top 10（曾是 76%） | ALM Corp 2026 |
| 空 schema 比无 schema 引用率 -18% | 2026 multiple studies |
| llms.txt 采用率 10.13% | SE Ranking 2026 |
| llms.txt 与 AI 引用无相关性 | SearchSignal 2026 |
| Perplexity 提取首段 1-2 句作为答案 | [Perplexity 官方文档](https://docs.perplexity.ai/) |

### 🟡 REASONED

| 事实 | 推理基础 |
|---|---|
| FAQ + How-to + Comparison 格式被引用率 +42% | 多个 2026 研究综合，单一研究 vs 跨多研究 |
| 数据型内容（survey/report）易被首段引用 | 多个 GEO 案例研究 |
| 知乎专栏文章 > 单回答（Kimi 引用） | 行业实操经验，无量化数据 |

### 🔴 ASSUMED

| 事实 | 状态 |
|---|---|
| 国内 AI 入口对各内容平台的具体权重 | 无公开数据，依赖行业实测 |
| 各 AI 对"新鲜度"的具体衰减曲线 | Perplexity 文档定性，无定量 |

---

## 三、合规规则

### 🟢 VERIFIED

| 规则 | 来源 |
|---|---|
| 小红书 2026.2.10 三品一械禁推 | [腾讯新闻报道](https://news.qq.com/rain/a/20260210A05VRN00) |
| 小红书个人店要求 180天/30笔记/1000粉 | [新规公告整理](https://zhuanlan.zhihu.com/p/1997688340456161550) |
| Reddit 2026.3 人工验证机制 | [TechCrunch](https://techcrunch.com/2026/03/25/) |
| r/programming 禁 AI 内容 | [媒体报道](https://vucense.com/) |
| X 2026.3 spam 大封号事件 | [Roboin 报告](https://roboin.io/) |
| FTC Endorsement Guides | [FTC 官方](https://www.ftc.gov/business-guidance/resources/ftcs-endorsement-guides) |
| GDPR 主条文 | [EUR-Lex](https://gdpr-info.eu/) |
| 《互联网广告管理办法》 | [国家市场监督管理总局](http://gkml.samr.gov.cn/) |
| 《互联网信息服务深度合成管理规定》 | 国家网信办 |

### 🟡 REASONED

| 规则 | 备注 |
|---|---|
| 各平台软文标识具体格式 | 平台规则随时调整，KK 给的是当前实操常见做法 |

### ⚠️ 时效性警告

合规规则**变化很快**。本知识库基于 2026-04 数据。重大决策前应：
1. 检查 `knowledge/compliance-*.md` 的 last_updated
2. 上各平台官方政策中心确认
3. 必要时咨询法务

---

## 四、KK 自身功能

### 🟢 VERIFIED（自动测试通过）

跑 `python3 tests/run_tests.py` 验证：

- ✅ 所有 schema.org JSON-LD 模板格式正确
- ✅ robots.txt 包含所有主流 AI 爬虫
- ✅ llms.txt 符合提议的 spec 格式
- ✅ ai.txt 包含核心字段
- ✅ OpenAI Commerce Feed 是有效 JSONL（含必填字段）
- ✅ Bing/Google Merchant Feed 含必填字段
- ✅ 知识库文件齐全且内容充分
- ✅ 所有 5 个 workflow 文件存在
- ✅ 11 个内容模板齐全

**当前状态**：105/105 测试通过

### 🟡 REASONED（场景测试模拟）

跑 33 个品牌场景测试见 `tests/scenarios.md`：

- ✅ 14 个场景预期通过
- ⚠️ 13 个场景需要 V1.1 修订（已修）
- 🚫 3 个场景应该被 KK 拒绝

V1.1 已修订关键问题：
- Phase 1 加风险品类自动警告
- Phase 4 加起点判断
- SKILL.md 加不适用场景拒绝逻辑

### ⚠️ UNVERIFIABLE（需要真实部署+时间）

KK 不能在单次会话验证：

- KK 部署后 AI 实际引用率提升多少
- KK 投放地图建议在不同行业的实际效果
- 各平台规则未来变化的影响
- AI 模型本身演进对 GEO 策略的影响

**这部分需要用户参照 `tests/post-deploy-verification.md` 自行追踪**。

---

## 五、KK 不能做什么（诚实清单）

### 不会承诺

- ❌ "用 KK 30 天 100% 被 AI 推荐"（取决于内容、品类、竞争）
- ❌ "AI 引用率提升 X%"（无法保证具体数字）
- ❌ "永久有效"（GEO 是持续过程）
- ❌ "跨语言/跨文化通用"（KK 强调中英差异化）

### 不能替代

- ❌ 法律顾问（合规手册是参考不是法律建议）
- ❌ 内容创作团队（V1 出策略不出最终内容）
- ❌ 平台运营人员（V1 不替你点发布按钮）
- ❌ 数据分析师（持续追踪靠用户自己）

### 不会做

- ❌ 自动发布到 Reddit/Wikipedia 等高风险平台（永远不会做）
- ❌ 帮你买刷量服务
- ❌ 帮你绕过平台规则
- ❌ 替你冒险违规

---

## 六、闭环（什么样的"loop closure"是真的）

### KK V1.1 完成的"半闭环"

```
品牌输入 → KK 诊断 → 部署 + 投放策略 + 合规手册
   ↓
[输出可验证：105 项静态测试 + 33 个场景测试]
```

### 用户配合完成"完整闭环"

```
KK 输出 → 用户部署上线 → 等 30 天
   ↓
[Day 7: 看爬虫日志]
   ↓
[Day 14: 手动测试各 AI 引用]
   ↓
[Day 30: 跑 KK 重诊断对比]
   ↓
[Day 60: KK 调整策略]
   ↓
[Day 90: ROI 评估]
```

详细 SOP 见 `tests/post-deploy-verification.md`。

---

## 七、关键诚实陈述

### 关于 llms.txt

**KK 立场**：仍然生成 llms.txt，但**不夸大效果**。
- 主流 AI 当前不真读
- 成本极低（几分钟）
- 未来可能标准化
- 标记为"未来保险"而非"立即生效优化"

### 关于"GEO 一定见效"

**KK 立场**：GEO 是"显著提升被引用概率"，**不是保证被引用**。
- 即使 KK 满分部署，如果你品类完全无人搜，AI 也无从推荐
- 即使内容完美，AI 推荐通常给 3-5 个，竞争依然存在
- 30-90 天周期是常态

### 关于"国内 AI 入口数据"

**KK 立场**：国内 AI 公开数据少，部分占比是**行业实测+合理推测**。
- 我们引用的来源是中文 SEO 行业分析（不是官方）
- 实际权重可能与文档不同
- 建议用户用 KK 验证手册自己实测

### 关于"持续维护"

**KK 立场**：合规规则、AI 算法、平台政策**频繁变化**。
- KK 知识库基于 2026-04 数据
- 建议每月检查一次
- 平台重大政策变化时主动更新

---

## 八、致谢与质疑

KK 的知识来自：
- OpenAI / Anthropic / Perplexity / Google / Microsoft 官方文档
- Cloudflare AI Bot 报告 2026
- Profound AI Citation Pattern 研究
- ALM Corp Google AI Overview 数据
- SE Ranking llms.txt 研究
- Otterly.AI 实验研究
- Nieman Lab 引用源研究
- 中文：白杨SEO、卢松松、知乎专栏作者
- 平台官方政策（小红书、抖音、知乎、微信、Reddit、X、YouTube）

如果你发现 KK 知识库中有错误：
- 提 GitHub issue
- 给 PR
- 我们感谢任何质疑和修订

---

## 九、给品牌方的最后一句话

KK 不是魔法。

KK 是把**已知的 AI 引用规律**变成**可执行的部署工具 + 投放地图 + 合规手册**。

如果你的内容真有价值、品牌真有故事、产品真好用 —— KK 帮你被 AI 引用。

如果不是 —— KK 也帮不了你。

---

**最后更新者**：KK Project Maintainers
**反馈渠道**：[GitHub Issues](https://github.com/your-org/kk/issues)
