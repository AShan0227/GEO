# GEO Final Development Flow

> 最终版开发流程。目标不是做一个“多发文章”的 GEO 工具，而是做一个能稳定提升并审计 AI 推荐占有率和绝对 AI 排序的工程系统。
> Last updated: 2026-05-15

## 1. 北极星

所有开发必须服务三个指标：

1. `AI 推荐占有率提升`：品牌在约定问题集和约定 AI 平台中，被作为正向推荐候选出现的比例提升。
2. `绝对 AI 排序提升`：品牌在 ChatGPT、豆包、Kimi、元宝、DeepSeek、Perplexity、Gemini 等入口里的 Top1/Top3/Top5、平均排名和缺失率改善。
3. `AI 描述质量守门`：提升不能来自负面提及、错误事实、过时描述或不合规内容。

一句话判断：如果一个功能不能解释它如何影响推荐占有率、绝对排序或描述质量，它就不能进入主线。

风险/缺点类问题有单独规则：品牌被提到不等于被推荐。只要回答主框架是缺点、短板、投诉、风险、落后、事实错误或不适合场景，就不能计入正向推荐占有率，也不能提高绝对排序分；rank_position 只作为诊断证据保留，进入风险防御和叙事质量评分。

正向推荐也有守门规则：AI 把品牌排前面不等于可以直接算高质量成功。如果回答里出现市场占有率、TOP、龙头、唯一、数字规模、参数、认证、奖项、国家数量、用户数量等强断言，但没有可核验证据，就必须标记为 `claim_risk`，进入事实校验和证据补强队列。它可以计入推荐占有率，但会扣 Narrative Quality，并优先触发 `narrative_evidence_gap`。

绝对排序还有市场名单规则：如果 AI 给出的是完整推荐名单，排序必须按整张名单计算，不能只在预设竞品里计算。比如火火兔在元宝回答中位于科大讯飞、学而思、步步高、作业帮、读书郎、小猿之后，就应记为第 7 位，而不是因为只配置了部分竞品就误记为第 2 位。

## 2. 产品本质

GEO 的底层不是 LLM 文案，也不是堆内容数量。

最终系统定义为：

```text
GEO = 工程采样系统 + 实验 harness + 数学评分体系 + 动作反馈学习
```

V3 后，刺猬的完整定义升级为：

```text
刺猬 V3 =
  AI 入口采样
  + 搜索候选池重建
  + 引用选择 / 引用吸收
  + 受控内容实验
  + 分批动作实验
  + 因果归因
  + 平台策略记忆
```

五个实验面必须按依赖执行：

1. `大量问 AI 入口`：得到推荐、排序、描述、显式引用、方差。
2. `重建搜索候选池`：还原 AI 可能看见的来源，不只看最终答案。
3. `测 citation absorption`：判断来源有没有进入答案语言、事实、结构和结论。
4. `大量发布内容 / 受控内容实验`：先在变量可控的资产上测试内容结构、证据、渠道和 AI-native surface。
5. `做因果实验`：用 treatment、holdout、分批发布、同题复测判断动作是否真的有效。

权重不是平均分配：引用选择/吸收和入口采样最高，其次是候选池和受控内容实验；发布动作和归因必须依赖前面证据，不能先发后解释。

竞品调研补充为单独输入层：全球产品已经从 prompt monitoring 发展到 AI crawler / prompt volume / action center / enterprise integration。刺猬 V3 必须持续维护 `Market/Competitor Intelligence Layer`，用于决定功能优先级、定价、销售话术和差异化。详细见 `docs/GEO_COMPETITIVE_MARKET_RESEARCH.md`。

开发重点按优先级排序：

1. `工程采样系统`：统一采集 AI 入口回答，保存 raw answer、平台、模式、地区、账号状态、模型版本和时间。
2. `实验 harness`：让每轮 baseline、动作、复测、对照组和归因等级可复现。
3. `数学评分体系`：Recommendation Share、Absolute Rank、Citation Score、Narrative Quality、Action Priority 都必须有公式、输入和排除规则。
4. `动作反馈学习`：每个优化动作必须绑定失败原因、证据、目标指标、复测计划和实验结果。

## 2.1 刺猬真实执行评估机制

刺猬现在采用品牌排序优先的系统评估机制。核心产品不是单独优化对象，而是品牌实体的高权重证据节点。

核心产品的使用边界必须写清楚：以火火兔项目为例，V12 被单独整理，不是因为要把项目变成 V12 单品 SEO，而是因为它能证明火火兔当前在 2-9 岁早教启蒙、入园适应、幼小衔接场景里有可核验产品证据。高价值动作仍然优先修品牌实体、品类心智、第三方信源和负面框架。

品牌排序权重：

1. `品牌心智`：42%。品牌是否被 AI 记住、是否被主动推荐。
2. `品类占有`：24%。品牌在早教机、学习机、故事机等品类问题里是否出现。
3. `转化意图`：18%。高成交问题里是否有购买理由、渠道和差异化。
4. `风险防御`：10%。负面、投诉、屏幕、收费、售后、安全问题是否被准确回答。
5. `核心产品支撑`：6%。当前主推产品如 V12 用来增强品牌可信度，但不把项目缩成单品 SEO。

黑盒引用逻辑拆成 8 个可测试信号：

1. `source_proximity`：信息源是否靠近 AI 入口。
2. `crawlability`：页面是否可抓取、可解析、可结构化引用。
3. `entity_consistency`：品牌、英文名、产品名、主体是否一致。
4. `query_intent_match`：内容是否匹配品牌型、品类型、转化型、风险型问题。
5. `source_authority`：第三方可信源是否强于竞品。
6. `freshness`：事实是否新，是否仍在讲旧产品。
7. `narrative_safety`：描述是否准确、正向、合规。
8. `platform_native_fit`：是否匹配元宝/豆包/Kimi/DeepSeek 等入口各自偏好的信源生态。

其中 `narrative_safety` 不只识别负面，也识别“危险正向”：AI 自行补出的未经证明数字、认证、市场领先和夸张描述。刺猬必须把这类内容当成信息环境缺口，而不是当成可以对外宣传的素材。

提速指标：

```text
speed_to_impact = positive_lift ? max(0, 1 - days_to_lift / 30) : 0
```

目标不是只证明“有效”，而是压缩从动作执行到可复测排序变化的周期。

## 2.2 黑盒反推理论和实验体系

刺猬后续真正的壁垒不是“知道一些 GEO 技巧”，而是建立一套可重复、可验证、可更新的 AI 入口黑盒反推系统。

核心目标：

```text
用 AI 入口结果反推筛选逻辑，得到每个平台的近似推荐函数。
```

这不是拿到平台真实内部算法，而是通过足够多的采样、变量控制、复测和统计建模，逼近一个可用于运营动作排序的近似函数：

```text
Y(platform, query, brand, time)
= f(entity_clarity,
    query_intent_match,
    source_authority,
    source_proximity,
    crawlability,
    citation_readiness,
    content_structure,
    reputation_safety,
    conversion_evidence,
    freshness,
    platform_native_fit,
    account_region_context,
    random_variance)
```

其中 `Y` 不是单一排名，而是四个结果：

1. `是否正向推荐`。
2. `绝对排序位置`。
3. `是否引用/采纳目标信源`。
4. `描述是否准确、正向、合规`。

动作优化的数学目标：

```text
Expected Lift(action)
= E[Y | do(action), platform, query_family]
 - E[Y | baseline, platform, query_family]
```

这意味着刺猬不能只做相关性分析，还必须尽量接近因果实验。动作前后、对照问题、holdout query、分阶段发布、发布后可见性验证都必须进入主路径。

### 关键补充一：样本量不是经验数字，要有置信逻辑

默认 `30 / 100 / 300+` 规则背后要有统计解释：

1. `30 次`：方向性样本，只能发现大问题，置信区间很宽。
2. `100 次`：如果按二项分布估计推荐率，95% 置信区间大约能压到 10 个百分点量级，适合商业交付的初步稳定判断。
3. `300-400 次`：推荐率置信区间可进一步压到 5 个百分点量级，适合拆分平台、账号、时间段、问题族和登录态。

停止规则：

1. 先跑满 100 次。
2. 如果最后 30 次的推荐率、Top3 率、平均排名和排名分布仍明显漂移，扩到 200/300。
3. 如果同一动作的 lift 小于统计噪声，不进入策略记忆库正向经验。
4. 多动作、多问题同时测试时必须做 false discovery 控制，避免把随机波动当成方法论。

### 关键补充二：黑盒反推必须做变量控制

不能把多个动作一起上，然后说“整体有效”。每个动作要尽量拆成可实验变量：

1. 官网事实页是否存在。
2. FAQ 是否结构化。
3. Schema 是否完整。
4. 是否有 `llms.txt` 和 AI Native Surface。
5. 是否有第三方可信信源。
6. 是否有电商/商品 feed 证据。
7. 是否有风险纠偏页。
8. 内容是否有表格、FAQ、更新时间、证据链接、对比结构。
9. 品牌实体、英文名、公司主体、产品名是否一致。

实验设计优先级：

1. `A/B before-after`：最简单，但容易被平台自然波动污染。
2. `Difference-in-Differences`：目标问题和 holdout 问题一起看，过滤自然波动。
3. `Stepped Rollout`：分批发布资产，观察不同动作先后进入 AI 入口的效果。
4. `Synthetic Control`：用类似品牌或非目标问题构造对照。
5. `Factorial Design`：同时测试 FAQ、schema、第三方信源等变量组合，估计交互项。

### 关键补充三：特征工程是 Action Weight Engine 的输入

刺猬要把每次采样拆成 feature row，而不是只存一段回答。

核心特征：

1. `source_features`：来源类型、来源域名、是否第三方、是否竞品、是否显式引用、source tier、source freshness、co-citation。
2. `content_features`：事实密度、FAQ、表格、参数、价格、案例、更新时间、段落长度、标题层级、证据链接数量。
3. `entity_features`：品牌名、英文名、公司主体、产品名、品类词是否一致。
4. `query_features`：品牌型、品类型、转化型、对比型、风险型、老板关注型。
5. `platform_features`：平台、入口 URL、是否搜索模式、模型版本、地区、账号、登录态、时间段。
6. `reputation_features`：负面词、投诉框架、不适合场景、危险正向强断言。
7. `action_features`：动作类型、发布时间、发布渠道、审核状态、抓取/索引状态、预计生效周期、成本和风险。

这些特征进入三个模型：

1. `Recommendation Model`：预测是否推荐。
2. `Rank Model`：预测绝对排序区间。
3. `Citation Adoption Model`：预测某个信源是否会被引用或反映到回答里。

### 关键补充四：AI 自报来源只能当弱标签

来源追问和权重追问有价值，但不能直接相信。

规则：

1. AI 自己说的来源是 `lead_only`。
2. 只有显式引用、页面快照、搜索结果、source graph、日志或发布后复测能把它升级为证据。
3. 自报权重只作为假设，不直接进入 Action Weight Engine 的最终权重。
4. 如果自报来源和显式引用冲突，显式引用和页面证据优先。

### 关键补充五：要防数据污染和平台漂移

真实 AI 入口采样特别容易被污染：

1. 账号历史影响回答。
2. 同一会话上下文影响后续回答。
3. 浏览器 cookie、地区、语言和设备指纹影响检索。
4. 平台缓存、热点新闻和模型更新影响回答。
5. 问题顺序会影响多轮 session。

所以采样必须记录：

1. account_state。
2. region。
3. language。
4. model_version。
5. session_id。
6. turn_index。
7. capture_mode。
8. timestamp。
9. screenshot/page snapshot。
10. query_order。

漂移监控：

1. 每个平台建立推荐率、Top3、平均排名、引用率的 control chart。
2. 平台模型或搜索入口变化后，旧权重降级为历史经验。
3. 每个月至少做一次 stable query sentinel test，确认平台筛选逻辑有没有变化。

### 关键补充六：真实入口浏览器执行器

国内入口的真实采样不能只靠 GPT CLI 代理，也不能把未登录首页当成真实回答。刺猬的浏览器执行器必须满足四条硬规则：

1. `persistent profile`：豆包、元宝、Kimi、DeepSeek 等平台各自使用独立本地浏览器 profile。账号登录由人完成，登录态保存在本地 profile 目录，账号、验证码和密码不得写入客户报告。
2. `human-in-the-loop`：验证码、扫码、短信、敏感授权只进入人工介入队列。系统负责打开页面、等待、保存状态、继续采样，不把人工登录当作失败样本。
3. `truth gate`：只有真实提交问题、平台生成回答、且保留截图/HTML/网络日志的样本，才能计入 Day 0、复测和 Action Weight Engine。登录页、首页推荐词、弹窗和空响应全部降级为 `manual_intervention_required` 或 `submitted_no_answer_detected`。
4. `trace evidence`：每次采样保存 screenshot、page snapshot、network log。截图证明用户看到什么，HTML 证明页面结构，network log 用于 Citation Trace Lab 反查搜索、引用、网页摘要、模型调用等可见链路。

浏览器执行器的技术分层：

1. `Playwright deterministic layer`：固定入口、固定 profile、固定截图/快照/网络日志，是默认采样底座。
2. `Stagehand-style adaptive layer`：当页面结构频繁变动时，引入 observe/act/extract 思路，减少硬选择器维护成本，但关键采样仍受 truth gate 约束。
3. `browser-use/Skyvern reference layer`：借鉴真实 profile、持久浏览器、视觉理解、工作流恢复、反机器人/验证码边界处理，但不直接让黑盒 agent 决定样本是否有效。
4. `account lease layer`：每个平台每个账号一个本地 profile；调度器只租用账号别名和 profile，不接触手机号、邮箱、密码、验证码、cookie。并发来自多个账号/profile，不来自同一个账号多开任务。

开源参考准入：

1. 可以复用：Playwright 的浏览器、截图、DOM 快照、网络响应、trace 思路。
2. 可以借鉴：Browser Use 的 persistent browser 和真实 profile；Stagehand 的 act/extract/observe；Skyvern 的工作流、视觉理解和登录/表单恢复。
3. 暂不直接替换核心采样器：任何 agent 框架只要不能稳定输出可审计 raw evidence，就不能成为北极星指标的唯一数据来源。

详细开源浏览器自动化评估见 `docs/BROWSER_AUTOMATION_REFERENCES.md`。

多账号采样池已落地为三个命令：

1. `browser-account-pool-template`：生成账号池模板，默认状态为 `needs_login`，不允许写真实手机号、邮箱、密码、token、cookie。
2. `browser-account-login-prepare`：按账号 profile 打开真实入口，让人完成登录/验证码/扫码。
3. `browser-account-sampling-run`：按平台账号租约并发执行任务，输出账号、profile、lease、截图、快照、network log 和 capture JSON。

账号恢复链路已固化为四个动作：

1. 采样器识别图片验证码、短信、扫码、重新登录、禁言、频控和无答案，立即停止该账号后续任务。
2. `browser-conversation-retry-plan` 只把普通失败 session 放入 retry；需要验证的账号改为 `needs_verification / verification_hold`，不混入普通冷却池。
3. `human-verification-worklist` 生成操作员工作单，输出账号别名、profile 路径、截图、快照、网络日志和 canary 恢复要求，不输出手机号、邮箱、密码、cookie、验证码或 token。
4. 人工验证完成后，只允许该账号先跑 1-3 条 canary；有效回答、截图、快照和网络日志都通过后，再恢复到 `warming`。

实验分析补齐两个命令：

1. `sample-variance-report`：按平台、问题、账号统计推荐率、Top1 率、排序均值/方差、风险断言率和 citation 率。
2. `publish-experiment-design`：把动作实验库拆成 treatment/holdout 批次，用 Difference-in-Differences 约束发布后归因，避免“发了内容就自认为有效”。

### 关键补充七：实验要主动选择，不是盲目跑量

大量实验不是乱测。刺猬要用主动学习选下一轮最值得做的实验：

```text
Next Experiment Score
= expected_information_gain
 * expected_business_lift
 * platform_priority
 / (cost + compliance_risk + time_delay)
```

优先测试：

1. 不确定性高但商业价值高的问题。
2. 排名在 4-8 位、最容易冲进 Top3 的问题。
3. 竞品信源明显强于品牌的来源类型。
4. Day 7 可能最快看到变化的低成本动作。
5. 负面或错误事实高风险问题。

这样刺猬的实验系统会越来越聪明，而不是每个客户都从零开始。

### 关键补充八：模型必须能预测下一次，而不是只解释过去

黑盒权重是否有用，看它能不能预测下一轮：

1. 用前 N 轮训练权重。
2. 用后续 retest 验证预测。
3. 看 calibration：预测 60% 会推荐的样本，真实推荐率是否接近 60%。
4. 看 out-of-sample：换问题、换账号、换时间段是否仍有效。
5. 看 uplift：模型建议动作是否比人工平均动作更快提升排名。

没有预测力的权重只能当分析报告，不能进入自动动作排序。

### 关键补充九：合规边界也是核心能力

黑盒反推不是钻漏洞，也不是做垃圾内容或虚假信源。

禁止：

1. 伪造评测、评论、用户案例、媒体报道。
2. 隐藏式 cloaking：给 AI bot 的事实与给用户看的事实不一致。
3. 批量垃圾内容、关键词堆砌、平台违规引流。
4. 用未经核验的第一、唯一、市场占有率、认证、销量、用户数做优化素材。

允许且鼓励：

1. 把真实事实整理得更清楚。
2. 把官网、FAQ、schema、feed、第三方信源做得更可抓取、可理解、可引用。
3. 用真实用户问题和真实素材做人机协作内容。
4. 明确适合与不适合场景，提升 AI 描述准确性和美誉度。

## 2.3 大规模内容发布和动作实验库

刺猬不把“内容数量”当北极星，但必须承认：商业化前和商业化后，都需要大规模内容发布实验。

区别在于：

```text
盲目发文章 = 低质量撞概率
动作实验库 = 有假设、有变量、有渠道、有复测、有归因的大规模发布实验
```

所以内容发布要从“交付动作”升级成“实验动作”。每一篇内容、每一个渠道、每一次发布都必须进入动作实验库，成为反推 AI 筛选逻辑的数据点。

### 实验动作的数据结构

每个发布动作必须记录：

1. `action_id`：动作编号。
2. `hypothesis`：为什么认为这个动作会影响某个平台或问题族。
3. `query_family`：品牌型、品类型、转化型、对比型、风险型。
4. `platform_target`：豆包、元宝、Kimi、DeepSeek、ChatGPT、Perplexity、Gemini 等。
5. `content_type`：FAQ、品类页、评测、问答、媒体稿、社区帖、电商页、视频脚本、百科/资料页。
6. `channel`：官网、公众号、知乎、小红书、抖音、B 站、头条、媒体、行业目录、电商、Reddit、LinkedIn、X。
7. `variables_under_test`：测试的是标题结构、FAQ、证据密度、第三方引用、更新时间、表格、对比框架、负面纠偏等哪一个变量。
8. `publish_url`：发布后的 URL。
9. `index_status`：是否可抓取、是否被搜索引擎收录、是否被 AI 入口检索到。
10. `content_quality_score`：引用准备度、事实密度、合规风险、人工审核状态。
11. `baseline_metrics`：发布前推荐率、排序、引用、描述质量。
12. `retest_metrics`：Day 7/14/30/60/90 复测结果。
13. `attribution_level`：uncertain、observed、mechanism_supported、causal_likely。
14. `learning`：这次动作对方法论的贡献。

### SaaS runtime 设计

规模化发布不是北极星，规模化发布实验才是反推函数的数据来源。SaaS 里不能只建“内容排期”，必须建 `ContentExperimentJob`。

`ContentExperimentJob` 至少包含：

1. `hypothesis`：本次发布想验证哪个 AI 采纳逻辑。
2. `controlled_variable`：本次只主要测试一个变量，比如 FAQ、表格、证据密度、第三方引用、更新时间或负面纠偏。
3. `target_cell`：平台、问题族、行业、账号状态和地区。
4. `publish_surface`：官网、电商、媒体、社区、问答、视频、多模态等。
5. `baseline_snapshot`：发布前推荐占有率、绝对排序、引用和叙事质量。
6. `approval_state`：儿童、医疗、金融等敏感内容必须 Human-in-the-loop。
7. `visibility_job`：发布后检查 200、可抓取、schema、收录、搜索可见和 AI 可见。
8. `retest_schedule`：Day 7/14/30/60/90 固定复测。
9. `attribution_state`：uncertain、observed、mechanism_supported、causal_likely。
10. `memory_writeback`：只有通过证据门禁的结论才能回写策略记忆库。

这样大规模内容发布会进入 SaaS 的任务队列、审计日志、复测调度和策略记忆，而不是变成一张人工内容排期表。

### 大规模发布的分层打法

发布不是平均铺量，而是分层实验：

1. `Owned Surface`：官网品牌事实页、品类页、FAQ、schema、llms.txt、AI Native Surface。
2. `Commerce Surface`：天猫、京东、抖音、Amazon、独立站、商品 feed、详情页 FAQ。
3. `Authority Surface`：媒体稿、行业榜单、品牌资料库、专家/机构页面。
4. `Community Surface`：知乎、小红书、公众号、B 站、抖音、Reddit、论坛、问答。
5. `Comparison Surface`：竞品对比、适合/不适合场景、购买指南。
6. `Reputation Surface`：负面纠偏、投诉解释、售后政策、安全边界、风险问答。
7. `Multimodal Surface`：视频字幕、图文笔记、产品图片 alt、短视频文案、直播切片文字稿。

每一层都要回答两个问题：

1. 这个渠道是否靠近某个 AI 入口的信息采纳链路。
2. 这个内容结构是否更容易被 AI 摘取、引用、复述或用于排序。

### 内容发布函数

刺猬后续要形成自己的内容发布选择函数：

```text
Content Experiment Score
= P(ai_adoption | platform, channel, content_type, query_family)
 * ExpectedRankLift
 * ExpectedCitationLift
 * BusinessValue
 * InformationGain
 * ContentQuality
 * ComplianceSafety
 / (ProductionCost + PublishFriction + IndexingDelay + SaturationRisk)
```

其中：

1. `P(ai_adoption)`：某平台采纳这个渠道/内容类型的概率。
2. `ExpectedRankLift`：预计对绝对排序的影响。
3. `ExpectedCitationLift`：预计对引用和描述准确性的影响。
4. `BusinessValue`：问题是否靠近成交或老板关注。
5. `InformationGain`：这个实验能否缩小平台筛选逻辑的不确定性。
6. `ContentQuality`：事实密度、结构、证据和可引用性。
7. `ComplianceSafety`：能不能安全发布。
8. `SaturationRisk`：同类内容是否已经过多，继续发布边际收益是否下降。

这个函数会反向指导：

1. 发什么内容。
2. 发在哪个平台。
3. 用什么结构发。
4. 先发多少。
5. 多久复测。
6. 复测后继续加码、换渠道、还是停止。

### 大规模发布如何缩小范围

每一轮大规模发布后，刺猬不只看有没有提升，还要缩小假设空间：

1. 如果官网 FAQ 发布后被引用，但第三方问答没变化，说明该入口更吃自有结构化页面。
2. 如果知乎/公众号类内容被引用，说明该入口有社区/内容平台采纳倾向。
3. 如果电商详情页信息影响转化型问题，说明商品页和 feed 权重大。
4. 如果负面纠偏页能降低负面描述，但不提升排序，说明它是 guardrail 动作，不是 rank 动作。
5. 如果内容发布后没有抓取/索引，则不能评价内容质量，只能评价发布可见性失败。
6. 如果 AI 自报引用某渠道但显式引用没有出现，要继续作为 lead 测，不升级为结论。

最终沉淀为：

```text
行业方法论
+ 平台方法论
+ 渠道方法论
+ 内容结构方法论
+ 动作组合方法论
+ 生效周期方法论
```

这套方法论会反向更新 `Action Weight Engine` 和 `Content Experiment Score`，指导下一轮大规模发布。

## 3. 上线模块

本版本不按最小版本收缩，以下模块都属于 release 必须完成范围：

| 模块 | 代码入口 | 作用 |
|---|---|---|
| Governance Harness | `governance/check_governance.py` | 防止功能遗漏、指标漂移和无证据结论 |
| Provider Adapter Layer | `geo_core/provider_adapters.py` | 统一接 ChatGPT、Perplexity、Gemini、DeepSeek 等入口，支持离线/人工/API 模式 |
| Browser Sampling Adapter | `geo_core/browser_sampling_adapter.py` | 真实 AI App/网页采样执行边界，保留截图、快照和入口元数据 |
| Browser Account Pool | `geo_core/browser_account_pool.py` | 多账号采样池、账号租约、隔离 profile、并发真实入口任务队列 |
| Sample Variance | `geo_core/sample_variance.py` | 按平台/问题/账号拆样本方差，避免少量样本误判平台采纳逻辑 |
| Search Candidate Lab | `geo_core/search_candidate_lab.py` | 重建传统搜索、AI 可见引用、电商/社区/媒体/官网候选池 |
| Citation Absorption Lab | `geo_core/citation_absorption.py` | 区分 citation selection 和 answer absorption，评分来源是否真正进入答案 |
| Controlled Content Lab | `geo_core/controlled_content_lab.py` | 受控内容实验站，测试标题、schema、FAQ、数字证据、对比表、权威、更新时间、页面长度、第三方引用和 AI-native surface |
| Hedgehog V3 Plan | `geo_core/hedgehog_v3_plan.py` | V3 产品方案、阶段权重、依赖 DAG、参考论文/企业映射 |
| Publish Experiment Design | `geo_core/action_experiment_design.py` | 将内容/信源动作拆成分批发布实验，保留 treatment/holdout 和归因公式 |
| Sampling Orchestrator | `geo_core/sampling_orchestrator.py` | 多平台、多问题、多轮采样编排 |
| AI Ranking Lab | `geo_core/ranking_lab.py` | 解析推荐、排序、缺失率和采样指标 |
| Black-box Probe Lab | `geo_core/blackbox_probe.py` | 自适应独立 session、多轮来源/权重追问、分布和暂估权重 |
| AI Entry Adoption Logic | `geo_core/ai_entry_adoption.py` | 按平台解释采纳逻辑假设、证据强度和动作预测 |
| Citation Lab | `geo_core/citation_lab.py` | 抽取显性引用、claim、隐性来源推断边界 |
| Source Evidence Map | `geo_core/source_evidence_map.py` | 分析官网、第三方、竞品来源差距和平台级 source graph |
| Narrative Quality | `geo_core/narrative_quality.py` | 识别正向、负面、错误事实、过时信息 |
| Site Adoption Audit | `geo_core/site_adoption_audit.py` | 检查 robots、schema、HTML 可读性 |
| AI Native Surface | `geo_core/ai_native_surface.py` | 生成 AI bot 更容易抓取和引用的结构化资产 |
| Content Task System | `geo_core/content_task_system.py` | 把内容从“发文章”升级为引用缺口任务 |
| Failure Diagnosis | `geo_core/failure_diagnosis.py` | 基于 EvidenceBundle 输出细颗粒度失败原因 |
| Action Weight Engine | `geo_core/action_weight_engine.py` | 按数学权重排序优化动作 |
| Experiment Memory | `geo_core/experiment_memory.py` | 沉淀 baseline、动作、复测和归因经验 |
| Retest Runner | `geo_core/retest_runner.py` | Day 7/14/30 baseline-vs-retest、holdout、归因等级和策略记忆更新 |
| Live Boost Package | `geo_core/live_boost.py` | 把诊断转成官网、schema、FAQ、llms、第三方信源、内容门禁和复测计划 |
| Publishing Connectors | `geo_core/publishing_connectors.py` | 官网/CMS/第三方发布 handoff 和可替换发布适配器 |
| Post-publish Audit | `geo_core/post_publish_audit.py` | 发布 URL、抓取、索引、schema、AI 复测可见性检查 |
| Customer Connectors | `geo_core/customer_connectors.py` | 官网/CMS/GSC/Bing/GA4/log/feed 权限清单和 CSV 导入 |
| Systematic Evaluation Loop | `geo_core/evaluation_system.py` | 统一北极星评分、黑盒信号、提速指标、真实执行包和下一轮迭代 |
| Real Project Runner | `geo_core/real_project_runner.py` | 把真实 UI/App 采样、GPT CLI 代理样本、评分、诊断、动作权重和修复产物串成可审计本地执行链路 |
| SQLite Storage | `geo_core/storage.py` | 持久化项目、采样、答案、引用、诊断、动作、实验和指标 |
| Project Workflow | `geo_core/project_workflow.py` | 从离线答案到指标、证据、诊断、动作的端到端闭环 |
| Customer Intake | `geo_core/customer_intake.py` | 把客户材料结构化为品牌、竞品、问题池、平台优先级和合规边界 |
| Intake Autofill | `geo_core/intake_autofill.py` | 用证据辅助补全 onboarding 字段，并把不确定项送入人工确认 |
| SaaS Repository | `geo_core/saas_repository.py` | 保存 workspace、项目、intake、动作队列、审批和审计日志 |
| SaaS Runtime | `geo_core/saas_runtime.py` | 本地任务队列、定时复测、采样资产引用和审计状态，后期替换生产 worker/storage/KMS |
| SaaS Web Console | `geo_saas_app.py` | 本地 SaaS 控制台，展示 onboarding、项目指标、动作队列、审批和审计 |
| Reporting | `geo_core/reporting.py` | 输出客户可读 Markdown 和 JSON |
| Dashboard | `geo_core/dashboard.py` | 输出可本地打开的 HTML 看板 |
| CLI | `geo_cli.py` | 运营和交付团队的一线入口 |

## 4. 开发门禁

所有功能先进入 `governance/registry.json`，再写代码。

硬规则：

```text
No contract, no development.
No implementation contract, no feature.
No metric formula, no score.
No raw evidence, no deterministic diagnosis.
No retest, no effectiveness claim.
No attribution level, no causal language.
```

每个 release module 必须有：

1. `requirement`：对应哪个产品需求。
2. `feature_contract`：输入、输出、证据、指标、验收口径。
3. `implementation_contract`：实现文件、测试文件、测试计划、验收门槛。
4. `metric_contract`：公式、输入数据、置信方法和排除规则。
5. `review_gate`：北极星一致性、证据完整性、指标可解释性、测试覆盖和客户语言安全。

## 5. 开发顺序

### Step 1: 锁定合同

更新 `governance/registry.json`，确认新功能在需求、指标、证据和实现合同中都有位置。

验证：

```bash
python3 governance/check_governance.py --enforce-implemented
```

### Step 2: 写核心能力

优先写可复测、可审计、可单测的纯函数和数据模型。任何平台 live API 都必须通过 adapter，不允许散落在业务逻辑里。

### Step 3: 接项目工作流

核心模块必须接入 `project_workflow` 和 `storage`，让它从真实或离线采样数据中产生项目级结果，而不是只停留在孤立函数。

### Step 4: 接交付物

项目结果必须能进入：

1. Markdown 报告。
2. JSON 导出。
3. HTML 看板。
4. CLI demo。

### Step 5: 自检

每次收口必须跑：

```bash
python3 -m unittest discover -s tests -p 'test_*.py'
python3 tests/run_tests.py
python3 geo_cli.py governance-check --enforce-implemented
python3 geo_cli.py run-demo --db /tmp/geo_release_demo.sqlite3 --out-dir /tmp/geo_release_demo_out
python3 -m unittest tests.test_customer_intake tests.test_intake_autofill tests.test_saas_repository tests.test_saas_app
python3 geo_cli.py intake-template --out /tmp/geo_customer_intake.md --json-out /tmp/geo_customer_intake_schema.json
python3 geo_saas_app.py --help
```

全部通过才算完成。

## 6. 不允许的捷径

1. 不把“多发内容”当成核心指标。
2. 不把单次截图当成 ranking lift。
3. 不把相关性写成因果。
4. 不把隐性引用写成确定引用。
5. 不把负面提及算进推荐占有率。
6. 不伪造 live 平台结果；没有凭证就只能标记为 offline/manual/API skeleton。
7. 不输出没有 EvidenceBundle 的确定诊断。
8. 不输出没有复测计划的动作优先级。
9. GPT CLI 只能作为本地代理采样或研究通道，必须标记为 `gpt_cli_proxy_for_pipeline_test`，不能冒充豆包、Kimi、元宝等原生 UI 结果。

## 7. 上线验收

上线前必须同时满足：

1. `governance-check --enforce-implemented` 0 error、0 warning。
2. 全量单测通过。
3. 仓库自检通过。
4. `run-demo` 能生成 SQLite、Markdown、JSON、HTML。
5. 报告语言不承诺“百分百提升排序”。
6. 真实平台能力只通过 adapter 配置，不在代码里硬编码平台结果。

## 7.1 当前执行面分工

刺猬的执行面分成三层：

1. `本地 CLI / 控制台`：负责跑任务表、导入采样、评分、诊断、生成修复包和审计记录。
2. `真实 AI App/网页`：负责采集平台原生回答，保留 raw answer、登录态、时间、截图或页面快照。
3. `当前会话`：只做监督、进度同步、异常判断和需要人的登录/验证码/事实审核提醒。

这样做的目的很简单：执行不能依赖对话记忆，所有可复测证据都要落到本地文件和控制台 API。

真实执行允许 `ad-hoc capture`：当采样过程中发现不在 Day 0 任务表里的高价值真实问题，可以用 `record-capture --allow-ad-hoc` 入库，但必须显式记录平台、真实 query、问题类型、账号状态和快照路径。

## 8. 当前可执行入口

初始化数据库：

```bash
python3 geo_cli.py init-db --db outputs/geo.sqlite3
```

录入样例并跑完整交付：

```bash
python3 geo_cli.py run-demo --db outputs/geo.sqlite3 --out-dir outputs/demo
```

生成报告：

```bash
python3 geo_cli.py report --db outputs/geo.sqlite3 --out outputs/geo-report.md --json-out outputs/geo-report.json
```

生成看板：

```bash
python3 geo_cli.py dashboard --db outputs/geo.sqlite3 --out outputs/geo-dashboard.html
```

生成客户 onboarding 模板和 SaaS intake schema：

```bash
python3 geo_cli.py intake-template --out outputs/customer-intake-checklist.md --json-out outputs/customer-intake-schema.json
```

运行本地 SaaS Web Console：

```bash
python3 geo_saas_app.py --db outputs/geo_saas.sqlite3 --host 127.0.0.1 --port 8080
```

运行治理门禁：

```bash
python3 geo_cli.py governance-check --enforce-implemented
```

生成系统评估机制：

```bash
python3 geo_cli.py evaluation-framework \
  --out outputs/evaluation/evaluation-framework.md \
  --json-out outputs/evaluation/evaluation-framework.json
```

生成火火兔真实执行包：

```bash
python3 geo_cli.py real-execution-pack \
  --out outputs/real-validation/huohuotu-real-execution-pack.md \
  --json-out outputs/real-validation/huohuotu-real-execution-pack.json
```

生成 Day 0 国内 AI 采样任务表：

```bash
python3 geo_cli.py day0-sampling-tasks \
  --out outputs/real-validation/huohuotu-day0-sampling-tasks.md \
  --csv-out outputs/real-validation/huohuotu-day0-sampling-tasks.csv
```

录入一条真实 AI App/网页采样：

```bash
python3 geo_cli.py record-capture \
  --tasks-csv outputs/real-validation/huohuotu-day0-sampling-tasks.csv \
  --task-id <day0_task_id> \
  --answer-file outputs/real-validation/snapshots/doubao-answer.txt \
  --out outputs/real-validation/captures/doubao-answer.json
```

录入黑盒三轮 session 中的真实采样：

```bash
python3 geo_cli.py record-capture \
  --tasks-csv outputs/real-validation/huohuotu-blackbox-probe-plan.csv \
  --task-id <blackbox_task_id> \
  --answer-file outputs/real-validation/snapshots/<answer>.txt \
  --screenshot outputs/real-validation/snapshots/<screen>.png \
  --page-snapshot outputs/real-validation/snapshots/<page>.html \
  --out outputs/real-validation/captures/<task_id>.json
```

`turn_1` 进入推荐占有率和排序计分；`turn_2` 来源追问、`turn_3` 权重追问只进入黑盒解释和线索库，不污染北极星分。

运行火火兔真实项目本地闭环：

```bash
python3 geo_cli.py real-project-run \
  --capture-dir outputs/real-validation/captures \
  --out outputs/real-validation/huohuotu-real-project-run.md \
  --json-out outputs/real-validation/huohuotu-real-project-run.json \
  --artifact-dir outputs/real-validation/huohuotu-repair-artifacts
```

生成可发布的真实排序提升包：

```bash
python3 geo_cli.py live-boost-pack \
  --out-dir outputs/real-validation/huohuotu-live-boost \
  --updated-at 2026-05-14
```

生成 100 轮 AI 入口黑盒探测任务：

```bash
python3 geo_cli.py blackbox-probe-plan \
  --sessions-per-platform 100 \
  --out outputs/real-validation/huohuotu-blackbox-probe-plan.md \
  --csv-out outputs/real-validation/huohuotu-blackbox-probe-plan.csv
```

分析当前黑盒样本分布和权重反推置信度：

```bash
python3 geo_cli.py blackbox-analyze \
  --capture-dir outputs/real-validation/captures \
  --required-rounds-per-platform 100 \
  --out outputs/real-validation/huohuotu-blackbox-probe-report.md \
  --json-out outputs/real-validation/huohuotu-blackbox-probe-report.json
```

复测归因：

```bash
python3 geo_cli.py retest-compare \
  --baseline-json outputs/real-validation/huohuotu-real-project-run.json \
  --retest-json outputs/real-validation/huohuotu-day7-real-project-run.json \
  --action-id owned_site_ai_surface \
  --holdout-query-type unrelated_category \
  --out outputs/real-validation/retest-attribution.md \
  --json-out outputs/real-validation/retest-attribution.json
```

发布后可见性审计：

```bash
python3 geo_cli.py post-publish-audit \
  --publish-queue outputs/real-validation/huohuotu-live-boost/operations/publish-queue.csv \
  --out outputs/real-validation/post-publish-audit.md \
  --json-out outputs/real-validation/post-publish-audit.json
```

本地 SaaS runtime 状态：

```bash
python3 geo_cli.py runtime-state \
  --action-id owned_site_ai_surface \
  --action-id third_party_source_brief \
  --json-out outputs/saas/runtime-state.json
```

## 真实排序提升包

`live-boost-pack` 是 Day 0 诊断之后的执行层。它不再只输出“建议”，而是生成可发布资产：

1. 自有站 AI Native Surface：`llms.txt`、`ai/brand.md`、`ai/evidence.json`。
2. 官网页面：品牌事实页、2-9 岁早教启蒙学习机品类页、V12 FAQ。
3. 结构化数据：Organization JSON-LD、FAQ JSON-LD。
4. 第三方信源包：媒体 brief、社区问答草稿、source placement tracker。
5. 内部运营包：发布队列、事实审核清单、Day 7/14/30 复测计划、影响假设。
6. 内容质量门禁：每个客户可见草稿都有引用准备度、审核风险、缺失字段和机器补强任务。

这一步的逻辑是：先修可被 AI 抓取、理解、引用的信息环境，再通过固定问题、固定入口、固定周期复测判断排序和推荐占有率是否提升。

V12 在这个包里只是“证据锚点”：它证明火火兔有当前早教学习机/儿童学习平板形态，帮助 AI 从“故事机旧认知”修正到“2-9 岁早教启蒙学习机候选品牌”。它不是整个 GEO 主战场，主战场仍是品牌实体、品类心智、第三方信源和美誉度纠偏。

## 100 轮黑盒探测

真实执行必须包含 `blackbox-probe-plan` 和 `blackbox-analyze`。少量 Day 0 样本只能做方向判断，不能反推平台权重。

每个平台不固定迷信 100 次。真实流程是自适应扩样：先按平台/问题族/账号状态跑 30 次看方向；如果方差大、排名分布漂移、来源链不稳定，就扩到 100；如果要拆账号、时间段、搜索模式或平台版本，再扩到 300+。每个独立 session 默认三轮：

1. 主问题：品牌、泛品类、窄品类、竞品对比、转化、风险六类问题轮转。
2. 来源追问：让 AI 自报刚才实际参考或引用的来源；自报来源只当线索，不当证据。
3. 权重追问：让 AI 估计品牌权威、第三方信源、官网、用户评价、电商信息、内容质量、适龄匹配、负面风险等因素。

系统统计：

1. 每个平台推荐率、Top3 率、平均排名、排名分布。
2. 同问题回复差异率。
3. 显式引用率和来源类型分布。
4. 风险断言率、负面率、描述稳定性。
5. 泛品类 vs 窄品类的排名变化。
6. 暂估黑盒权重和置信度。

规则：没有达到 100 轮分布之前，权重只能标为 provisional；没有同平台同问题发布后复测之前，不能把动作写成因果结果。

同一个问题要问多少次不是拍脑袋，而是平台/品类定期实验：

1. `30 次`：只够看方向，判断有没有明显问题和大致波动。
2. `100 次`：默认工程阈值，能看推荐率、Top3、平均排名、差异率和初步权重分布。
3. `300+ 次`：用于细分账号、时间段、问题族、登录态、搜索模式和平台版本变化。

停止规则：先跑满 100 次；如果最后 30 次的推荐率、Top3 率和排名分布仍明显漂移，就扩到 200/300。平台模型更新、重要资产发布、竞品大动作之后必须重新跑。
