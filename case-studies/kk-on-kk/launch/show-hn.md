# Show HN 文案草稿

> Target: news.ycombinator.com
> Posting time: Monday/Tuesday 9-11am EST
> Format: Show HN (best for project launches)

---

## 标题选项（按推荐度）

### Option A（推荐）
```
Show HN: KK – open-source GEO toolkit for Claude Code (Chinese + English)
```

理由：
- 明确是 Claude Code skill（一搜就明白）
- "Chinese + English" 是真差异化（HN 受众里有海外华人）
- 不用 superlatives

### Option B
```
Show HN: KK – I built an open-source GEO skill and tested it on itself
```

理由：
- 元叙事吸引人
- "tested on itself" 暗示有真实数据
- 故事性强

### Option C（更直接）
```
Show HN: KK – generate AI-friendly schema, llms.txt, OpenAI commerce feed in one command
```

理由：
- 具体功能讲清楚
- 提到 OpenAI commerce feed（信息差武器）

---

## 正文（推荐 Option A 配套）

```
Hi HN,

I built KK, an open-source Claude Code skill for GEO (Generative Engine Optimization).

Most existing GEO tools fall into two camps: audit-only (give you a score) or 
academic (theoretically optimize content). KK actually generates production-ready 
files: schema markup, llms.txt, robots.txt with all major AI crawlers, and merchant 
feeds for ChatGPT/Bing/Google.

What's different:

1. Chinese + English first-class. Most open-source GEO tools are English-only; 
   the dominant Chinese tool (SheepGeo) is closed-source SaaS. KK handles both 
   markets natively, including the 2026 Xiaohongshu/Douyin compliance changes.

2. Built-in OpenAI Commerce Feed. ChatGPT Shopping has its own product feed 
   spec separate from Bing Merchant Center (JSONL+SFTP push). I haven't seen 
   other open-source GEO tools mention this.

3. Compliance-first. Each platform has its own rules (FTC for US, GDPR for EU, 
   "三品一械" for Chinese cosmetics, etc.). KK includes a compliance checklist 
   per platform.

4. I dogfooded it. There's a public case study where I'm using KK on KK itself 
   over 90 days. Day 0 baseline data, deploy files, content output - all 
   committed to the repo. Successes and failures both public.

Honest about limitations:
- llms.txt has 10% adoption and major AIs don't actually use it as a ranking 
  signal yet (per SE Ranking 2026). KK still generates it (low cost) but 
  doesn't oversell.
- Real "is it working" verification needs 30-90 days of deployment time. 
  KK can't prove its effectiveness in a single session.
- Generic schema actually hurts citation rate by 18% (verified). KK enforces 
  filling in real data.

GitHub: [link]
Day 0 baseline: [link to case study]
Verification document (verified vs assumed): [link]

Built this primarily as a customer acquisition tool for our e-commerce service, 
but everything's MIT licensed - hopefully useful to others doing GEO work too.

Happy to answer questions about how each AI platform actually ingests content 
(I researched the official docs from OpenAI/Anthropic/Perplexity/Google for this).
```

---

## 评论区准备（前 1 小时关键）

### 预期问题 1: "How is this different from Auriti-Labs?"
准备答案：
> Auriti is audit-focused (47-method check). KK adds: production deploy files, 
> per-AI content distribution map, per-platform compliance, and Chinese market 
> support. They solve different problems - I'd recommend running both honestly.

### 预期问题 2: "Does llms.txt actually do anything?"
准备答案：
> Per SE Ranking's 2026 study of 300k domains, no major AI platform uses it as 
> a ranking signal yet. KK generates it because cost is low and future adoption 
> is plausible, but I explicitly mark it as "future-proofing" not "immediate 
> impact." See ranking-signals.md in the repo for sourced data.

### 预期问题 3: "Why Claude Code skill specifically?"
准备答案：
> Three reasons: (1) zero-deploy install, (2) Anthropic's tool ecosystem is 
> growing fast, (3) the skill format lets you walk through workflows 
> conversationally. But the knowledge files are framework-agnostic - you 
> could port to Cursor/Aider/raw API.

### 预期问题 4: "Are you affiliated with any AI company?"
准备答案：
> No. Built independently. We run an e-commerce service and KK is our open 
> source customer acquisition tool. MIT license means anyone can use, modify, 
> commercialize.

### 预期问题 5: "How do you verify it works?"
准备答案：
> Honest answer: in a single session, I can't. Real verification requires 
> 30-90 days of deployment. I'm running a public case study on KK itself - 
> Day 0 baseline is public, Day 30 results will be too (success OR failure). 
> See case-studies/kk-on-kk/ in the repo.

---

## 发布前 checklist

- [ ] GitHub 仓库已 public
- [ ] README 写好（含安装步骤）
- [ ] LICENSE 是 MIT
- [ ] tests/run_tests.py 能跑通（105/105）
- [ ] Day 0 baseline report 已 commit
- [ ] VERIFICATION.md 已 commit
- [ ] 简单落地页已上线
- [ ] 准备好快速回复评论的状态（前 2 小时关键）

---

## 发布后 24 小时

- 第 1 小时：盯评论，每条都回复
- 第 2-4 小时：根据评论调整 README
- 第 24 小时：写"HN 发布 24 小时观察"博客（HN 看过的人会再次关注）

---

## 不要做的事

- ❌ 让朋友刷 upvote（HN 检测机制极强，必死）
- ❌ 用 superlatives（"the first", "the best"）
- ❌ 用 emoji 和 marketing 语言
- ❌ 删评论（即使是负面的，回应）
- ❌ 大量自夸（HN 反感）
- ❌ 用付费 PR

---

## 备份发布渠道

如果 HN 没上首页，备用：

- Lobsters (类 HN，技术导向)
- DEV.to
- Indie Hackers
- Reddit r/SaaS / r/programming（注意 r/programming 禁 AI 内容）
- Product Hunt

国内：
- V2EX（开发者社区）
- 即刻（创业者社区）
- 知乎（深度文章）
- 少数派
- CSDN
