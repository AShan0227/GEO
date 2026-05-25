# GEO / AI Visibility 企业竞品调研

> Last updated: 2026-05-15  
> 目的：对全球和国内 GEO / AI Search Visibility / AEO 产品做商业化、功能、底层逻辑和刺猬 V3 借鉴分析。

## 1. 总结判断

全球 GEO 产品已经形成三个梯队：

1. `监控工具层`：Otterly、Peec、Rankscale、LLMSight、Ahrefs Brand Radar、Semrush AI Visibility。核心是 prompt 监控、AI 可见度、竞品、情绪、citation。
2. `监控 + 动作建议层`：Scrunch、AthenaHQ、Writesonic。开始做 page audit、content recommendations、Action Center、AI crawler / llms.txt / robots / schema 修复建议。
3. `企业增长系统层`：Profound、Evertune、Athena Enterprise。开始接真实前端采样、server log / AI crawler、GA4/GSC、内容代理、AI referral attribution、prompt volume / consumer intent 数据。

国内 GEO 服务整体还在早期，多数是 `服务商 + 内容分发 + 监测复盘`，SaaS 产品感不强。比较常见的表达是问法库、品牌口径、知识库、关键页面、公众号/知乎/百家号分发、30/60/90 天复盘。个别服务商承诺首屏曝光率或短周期效果，这对刺猬是反面提醒：不能过度承诺，必须用采样方差和因果归因约束销售话术。

刺猬 V3 的差异化不是“又一个 AI visibility dashboard”，而是：

```text
真实入口采样
+ 搜索候选池重建
+ citation selection / absorption
+ 受控内容实验
+ 分批发布
+ treatment / holdout / 同题复测
+ 策略记忆和动作权重学习
+ 托管执行
```

## 2. 海外产品对比

| 产品 | 公开定价 | 服务内容 | 可见底层逻辑 | 对刺猬的借鉴 |
|---|---:|---|---|---|
| Profound | 未公开具体金额；功能页提到 Starter 50 prompts、Growth 100 prompts、Enterprise 定制 | Answer Engine Insights、Agent Analytics、Prompt Volumes、Agents、Shopping；覆盖 ChatGPT、Perplexity、Claude、Gemini、Google AI、Copilot、Grok、Amazon Rufus、Meta AI、DeepSeek | 强调采样来自消费者前端体验，不只 API；每天跑 prompt；RAG-based search 分析；server logs / AI crawler / attribution | 真实 Web/App 采样方向正确；补 Prompt Volumes、server log AI crawler、AI referral attribution |
| Scrunch AI | Starter $250/mo 年付或 $300 月付；Growth $417/mo 年付或 $500 月付；Enterprise custom | Prompt Manager、Insights、Citations tracking、Page Audits、Reporting、Agent traffic monitoring、AXP | AI visibility + agent traffic + AI-friendly site；AXP 类似为 agent 生成更友好的站点体验 | 重点借鉴 AXP：给 AI bot 的干净结构化页面和 agent-readable surface |
| AthenaHQ | Self-Serve 标准 $295/mo，页面展示首月优惠 $95/mo；Enterprise custom | 3,600 credits；8 大 LLM；On/Off-page GEO、competitor monitoring、citation intelligence、AI crawling、blindspot detection；Enterprise 有 ACE、GA4/GSC、API、SSO、专属 GEO specialist | 监控 + 内容引擎 + citation engine + crawler access + GA4/GSC 归因 | 补强客户工作台、GA4/GSC/Shopify 连接、citation engine 可解释化 |
| OtterlyAI | Lite $29/mo；Standard $189/mo；Premium $489/mo；年付 $25/$160/$422；Gemini / Google AI Mode 额外加价 | 15/100/400 prompts；ChatGPT、Google AI Overviews、Perplexity、Copilot；Daily tracking、Brand Visibility Index、Domain Ranking、Link Citation Analysis、GEO URL Audit | 低价自助监控，按 prompt 数量和平台加价 | 低端监控对标；刺猬不应打成低价工具，而应高价值托管服务 |
| Peec AI | 静态页面未暴露具体金额；展示 Starter / Pro / Advanced / Enterprise，50/150/350 prompts，Enterprise custom | 选择 3 个模型，Daily tracking，1/2/5 projects，多国家，Looker，API/SSO/MCP（高阶） | prompt × model 定价，多项目/多品牌，agency bundle | 借鉴 prompt 配额、模型选择、agency bundle；支持代理商多客户模式 |
| Rankscale | Essentials 起 $20/mo；Pro $99/mo；Growth $385/mo；Enterprise $780/mo | 17+ AI engines、AI rank tracking、source analysis、query fan-out、shopping analysis、GA4/GSC/API/webhooks | 以 credit 模型覆盖多引擎、多 query 变体和 source box | 借鉴 query fan-out、shopping AI、source box；价格可作为中端 SaaS 参照 |
| LLMSight | Free；Starter $29/mo；Growth $99/mo；Enterprise custom | 3k/12k credits；LLM visibility、sentiment、attribution、benchmark、API；宣称 repeated sampling、Wilson CI、adaptive sampling | 把统计置信区间和自适应采样写进产品 | 强烈借鉴：方差、置信区间、自适应扩样要成为刺猬卖点 |
| Evertune | 未公开，Book demo | User Insights、Brand Monitoring、Website Optimization、Content Strategy、AI Retargeting；基于 25M 用户和直接 LLM integration | 做 AI 搜索里的 consumer insight、citation source 广告/retargeting、内容策略 | 借鉴“AI 引用源广告/投放”思路：对高频 citation source 做内容/媒体/投放动作 |
| Ahrefs Brand Radar | Add-on：Select platforms $398/mo，All platforms $699/mo；Ahrefs 主套餐另计 | 400M+ monthly prompts、AI Overviews、ChatGPT、Perplexity、Gemini、Copilot、You.com；可看品牌、竞品、prompt、网页、YouTube/TikTok/Reddit | 传统 SEO 数据库 + AI visibility 大规模 prompt 数据 | 刺猬短期无法拼数据量；应接入搜索候选池和第三方 SEO 数据源 |
| Semrush AI Visibility Toolkit | AI Toolkit $99/mo；Semrush One 起 $199/mo；Enterprise custom | AI visibility、品牌提及、情绪、AI citation、weekly monitoring、Semrush prompt DB | SEO suite 数据 + AI prompts + citation tracking | 借鉴“SEO 数据 + AI visibility”打包方式；后期接 GSC/Bing/GA4 |
| Writesonic GEO | Starter $79/mo 年付；Basic $199/mo；Growth $399/mo；Enterprise custom | GEO tracking、Action Center、AI articles、site audit、agentic workflows、10 AI platforms（企业版） | 监控 + action center + 内容生成/发布工作流 | 刺猬要超过它：动作不能只生成内容，而要绑定实验、复测和因果归因 |

## 3. 国内产品和服务观察

| 产品/公司 | 公开定价 | 服务内容 | 可见底层逻辑 | 风险/借鉴 |
|---|---:|---|---|---|
| iGEO | 未见公开价 | 问法数据库、企业信息库、知识库、关键页面、内容分发、监测复盘；强调 30/60/90 天周期 | 服务型 GEO，围绕品牌语料、内容矩阵和复盘 | 借鉴 SOP 和周期管理；但刺猬要用实验和因果证据避免“只发内容” |
| 百搜 GEO | 未见公开价 | 声称全栈 GEO、AI 首屏曝光率、实体识别、BERT/知识图谱、数据源制造 | 更偏强营销承诺 + 内容/数据源铺设 | 反面参考：销售承诺必须被采样方差、事实红线和因果归因约束 |
| 牧格 GEO | 未见公开价 | AI 平台实时监控、10+ 平台、5 分钟更新、策略模板、AI 实验框架、AB 测试、私有部署 | 相对接近 SaaS + 监控 + 实验 | 借鉴监控 UI、AB 测试表达、私有部署；刺猬补强真实入口采样和吸收评分 |
| VGeo / 华万等服务站点 | 多为咨询报价 | GEO 检索排名优化、内容矩阵、媒体发布、问答/百科/新闻分发 | 服务交付为主，产品化和可审计实验弱 | 说明国内市场教育还早，刺猬可用“托管执行 + 实验证据”做高端定位 |

## 4. 底层逻辑归纳

当前企业能看出来的底层逻辑主要有八类：

1. `Prompt Sampling`：用固定问题或真实搜索问题定期问 AI，统计 visibility、rank、sentiment、citation。
2. `Prompt Volume / Query Demand`：从搜索数据、用户数据或合成 prompt 估计哪些问题最重要。
3. `Citation / Source Analysis`：统计 AI 引用了哪些 URL、域名、平台、竞品来源。
4. `Website / AI Bot Readiness`：检查 schema、robots、llms.txt、页面结构、AI crawler 可读性。
5. `Agent / AI Traffic Analytics`：从 server logs、GA4/GSC、referral 判断 AI crawler 和 AI answer 是否带来流量。
6. `Content Recommendations`：基于缺口生成文章、FAQ、页面、媒体稿、action center。
7. `Workflow / Managed Service`：企业版加入专属顾问、SSO、API、报表、CRM/BI 集成。
8. `Attribution`：少数产品开始提 attribution，但公开信息里很少看到严格 treatment/holdout/DiD。

## 5. 刺猬 V3 需要补进产品的能力

1. `Prompt Volume Layer`：不能只靠客户主观问题池，要估计每类问题的真实商业权重。参考 Profound、Ahrefs、Semrush、Rankscale。
2. `AI Crawler / Agent Log Layer`：接 server/CDN logs、GA4/GSC/Bing，识别 GPTBot、OAI-SearchBot、PerplexityBot、Bytespider 等。参考 Profound、Athena、Scrunch。
3. `Confidence Interval / Adaptive Sampling`：样本方差报告要升级到置信区间和自动扩样。参考 LLMSight。
4. `Action Center`：客户侧要有老板看得懂的动作中心，但底层仍绑定实验和归因。参考 Writesonic、Athena。
5. `AI-native Surface / AXP`：给 AI bot 的页面要干净、结构化、可引用。参考 Scrunch。
6. `Shopping / Ecommerce AI`：火火兔这类消费品牌必须纳入 Amazon Rufus、京东、淘宝、抖音、Google Shopping/AI Mode、Perplexity Shopping 等电商 AI 场景。参考 Profound、Rankscale、Writesonic。
7. `Agency / Multi-brand Mode`：未来可支持代理商批量跑多个品牌。参考 Peec。

## 6. 刺猬 V3 的商业定位

不建议和 Otterly / Peec / Rankscale 打低价监控。刺猬应该定位为：

```text
AI 搜索排序增长托管系统
= 监控
+ 诊断
+ 黑盒实验
+ 内容/信源/官网修复执行
+ 分批发布
+ 复测归因
+ 策略记忆
```

可商业化包装：

1. `诊断版`：Day 0 baseline + 候选池 + citation trace + absorption + 失败诊断。
2. `增长托管版`：诊断 + 动作实验库 + 内容/官网/第三方信源执行 + Day 7/14/30 复测。
3. `企业实验版`：多账号、多平台、多地区、多时间段、API/SSO、GA4/GSC/server log、私有部署、行业策略库。

## 7. 对 V3 方案的直接修改

这份调研要求刺猬 V3 增加四个明确产品层：

1. `Market/Competitor Intelligence Layer`：持续追踪 GEO 企业、价格、功能、公开方法论。
2. `Prompt Demand Layer`：把问题权重从人工拍脑袋升级为搜索量、AI prompt volume、转化价值、老板关切综合权重。
3. `AI Traffic Attribution Layer`：把 AI crawler、AI referral、server log、GA4/GSC 接入复测归因。
4. `Commercial Packaging Layer`：把同一底层能力包装成诊断、托管、企业实验三档。

刺猬当前优势：方案深度、因果意识、国内平台真实采样、托管执行、受控实验设计。  
刺猬当前短板：UI、企业集成、prompt demand 数据、server log/AI traffic、真实样本规模、销售交付物。

