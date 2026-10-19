# 刺猬 V3 产品方案

## 北极星

- AI 推荐占有率提升
- 绝对 AI 排序提升
- 品牌描述准确度和美誉度提升

## V3 定义

刺猬 V3 = AI 入口采样 + 来源披露解码 + 搜索候选池重建 + 引用选择/吸收 + 受控内容实验 + 因果动作归因 + 策略记忆。

商业目标不是交付建议，而是真实推动客户的 AI 推荐占有率、绝对排序和品牌美誉度。所有付费承诺必须绑定可复测指标、归因等级和事实红线。

## 阶段、权重和依赖

| order | stage | weight | depends_on | implemented_by | success_gate |
|---:|---|---:|---|---|---|
| 1 | 问题池、品效权重、事实红线 | 0.05 | - | geo_core/query_strategy.py, geo_core/real_validation_readiness.py, geo_core/sensitive_data.py, geo_core/customer_connectors.py | 每个问题必须有 query_family、商业权重、风险等级、复测用途和 prompt demand 权重。 |
| 2 | Prompt Demand、AI crawler 和商业信号层 | 0.08 | query_and_guardrail_layer | geo_core/customer_connectors.py, geo_core/free_data_sources.py, geo_core/site_adoption_audit.py, geo_core/ai_native_surface.py | 没有 prompt demand / 搜索需求 / AI crawler 或 GA4/GSC 证据时，问题权重只能标记为人工假设。 |
| 3 | 大量真实 AI 入口采样、同会话追问和来源披露解码 | 0.17 | query_and_guardrail_layer, enterprise_signal_layer | geo_core/mechanism_discovery.py, geo_core/browser_account_pool.py, geo_core/browser_ui_executor.py, geo_core/platform_function_ops.py, geo_core/sample_variance.py, geo_core/source_disclosure_lab.py | 同平台/同问题/多账号样本进入方差报告和置信区间；主问题、来源追问、权重追问必须绑定同账号、同 profile、同 conversation；同时记录 visible links、参考资料数、已阅读网页数、搜索结果卡片，低样本只标记方向线索。 |
| 4 | 搜索候选池重建 | 0.14 | query_and_guardrail_layer, enterprise_signal_layer | geo_core/search_candidate_lab.py, geo_core/source_evidence_map.py | 每个高价值问题必须有候选池；没有候选池不能解释 AI 为什么可能看不到品牌。 |
| 5 | 引用选择 + 引用吸收 | 0.18 | ai_entry_probe_lab, search_candidate_lab | geo_core/citation_lab.py, geo_core/citation_absorption.py, geo_core/platform_preference.py | 平台权重只能由 visible/verified/absorbed 证据更新，自报来源只能做线索。 |
| 6 | 受控内容实验站和内容质量函数 | 0.12 | search_candidate_lab, citation_trace_absorption_lab | geo_core/controlled_content_lab.py, geo_core/ai_native_surface.py, geo_core/content_methodology.py | 先在受控变量里证明结构/证据/渠道有效，再扩大到客户大规模发布。 |
| 7 | Action Center、动作实验库和分批发布 | 0.10 | controlled_content_lab, citation_trace_absorption_lab | geo_core/content_experiment.py, geo_core/action_experiment_loop.py, geo_core/action_experiment_design.py, geo_core/auto_execution_engine.py | 每个动作必须绑定真实来源结构、平台采纳函数候选、机制假设、目标指标、影响问题族、holdout 和复测日。 |
| 8 | 因果归因、AI traffic 和同题复测 | 0.08 | action_experiment_library, ai_entry_probe_lab, enterprise_signal_layer | geo_core/retest_runner.py, geo_core/experiment_memory.py, geo_core/customer_connectors.py | 没有 treatment/holdout/同题复测，不允许写成排序提升因果；没有 traffic/log 证据，不把成交转化说死。 |
| 9 | 平台分层采纳函数和策略记忆 | 0.04 | causal_attribution_engine, citation_trace_absorption_lab | geo_core/platform_preference.py, geo_core/experiment_memory.py, geo_core/action_weight_engine.py | 只有机制证据 + 复测归因支持，才能小步更新平台策略函数。 |
| 10 | 商业包装、客户工作台和效果付费边界 | 0.04 | causal_attribution_engine, strategy_memory_engine | geo_core/saas_runtime.py, geo_core/saas_models.py, geo_core/saas_app.py, geo_core/saas_production.py | 客户可见承诺只绑定已验证北极星和归因等级；效果付费只按可复测的占有率、排序、美誉度指标结算。 |

## 参考如何融入

- GEO: Generative Engine Optimization: GEO is black-box visibility optimization for generative engines, not classic SEO. (https://arxiv.org/abs/2311.09735)
- From Citation Selection to Citation Absorption: Separate citation selection from answer absorption; citation count alone is insufficient. (https://arxiv.org/abs/2604.25707)
- geo-citation-lab: Public dataset/pipeline pattern for selection and absorption features. (https://github.com/yaojingang/geo-citation-lab)
- Don't Measure Once: AI visibility must be treated as a repeated-sample distribution. (https://arxiv.org/abs/2604.07585)
- Quantifying Uncertainty in AI Visibility: Use confidence/uncertainty rather than one-off rank claims. (https://arxiv.org/abs/2603.08924)
- MAGEO: Reusable strategy learning and memory-driven optimization. (https://github.com/Wu-beining/MAGEO)
- AgenticGEO: Self-evolving loop for GEO actions and feedback. (https://github.com/AIcling/agentic_geo)
- SAGEO Arena: Search-augmented GEO depends on search, retrieval, reranking, and generation layers. (https://arxiv.org/abs/2602.12187)
- Profound: Reference for real front-end sampling, prompt volumes, AI crawler/server-log analytics, and AI referral attribution. (https://www.tryprofound.com/)
- Scrunch AI: Reference for AXP / AI-native surface and agent-readable website experience. (https://scrunch.com/)
- AthenaHQ: Reference for citation intelligence, GA4/GSC integrations, enterprise workflow, and action operations. (https://athenahq.ai/)
- LLMSight: Reference for confidence intervals, repeated sampling, and adaptive sample sizing. (https://llmsight.ai/)
- Rankscale: Reference for query fan-out, source analysis, shopping AI, and multi-engine credit systems. (https://rankscale.ai/)
- Writesonic GEO: Reference for Action Center and workflow packaging; Hedgehog adds causal attribution. (https://writesonic.com/geo)
- Ahrefs Brand Radar / Semrush AI Visibility: Reference for search data, prompt demand data, and SEO-data-backed AI visibility. (https://ahrefs.com/brand-radar)
- OtterlyAI / Peec AI: Reference for self-serve AI visibility monitoring and prompt/model quota packaging. (https://otterly.ai/)

## 竞品定位补充

全球竞品多集中在 AI visibility monitoring、citation tracking、page audit、content recommendation 和 enterprise reporting。刺猬不应定位成低价监控工具，而应定位为 AI 搜索排序增长托管系统：监控 + 诊断 + 黑盒实验 + 执行动作 + 复测归因 + 策略记忆。

竞品能力已拆进功能层：Profound 对应真实前端采样、Prompt Demand、AI crawler/server log；Scrunch 对应 AI-native surface/AXP；Athena 对应 Citation Intelligence、GA4/GSC 和企业工作流；LLMSight 对应置信区间和自适应采样；Rankscale 对应 query fan-out 和 shopping AI；Writesonic 对应 Action Center，但刺猬额外要求因果归因；Ahrefs/Semrush 对应搜索数据和 prompt demand 数据。

V3 额外补四层：Market/Competitor Intelligence、Prompt Demand、AI Traffic Attribution、Commercial Packaging。

## 不可越过的 Truth Gates

- 没有重复采样和方差报告，不判断稳定排序。
- 没有同会话三轮绑定，不把来源追问和权重追问当成主回答的引用逻辑解释。
- 没有来源披露层，不把“AI 看过什么/搜索过什么/引用过什么”混成一个指标。
- 没有候选池，不解释 AI 为什么可能看不到品牌。
- 没有 absorption，不把 citation count 当影响力。
- 没有 treatment/holdout/同题复测，不写因果提升。
- 没有事实红线审核，不放大规模发布。

## 来源披露层

AI 入口会以不同方式暴露信息来源：DeepSeek 常见“已阅读 N 个网页 + 外链”，Kimi 会展示搜索过程、结果数和部分链接，豆包可能展示“参考 N 篇资料”但不一定把 URL 暴露在可抓取 DOM 中，元宝在部分回答里能抓到 visible links。刺猬把这些统一进 `Source Disclosure Lab`，作为 Citation Trace Lab 的前置证据层。

数学上不能把这些混为一谈：`C_pqar` 是平台 p、问题 q、账号 a、轮次 r 的潜在候选池；`D_pqar` 是平台实际披露出来的搜索/参考线索；`S_pqar` 是可见引用或链接；`A_pqar` 是内容是否被吸收到答案；`Y_pqar` 才是品牌推荐、排序、美誉度结果。刺猬要通过大规模重复采样估计 `P(Y | D, S, A, X)`，而不是根据单次来源展示做因果判断。

## 同会话三轮追问

每个黑盒实验 session 固定为三轮：turn 1 主问题用于北极星排序、美誉度和推荐占有率评分；turn 2 来源追问只问“刚才实际参考/引用了什么”，用于拆 `D/S`；turn 3 权重追问只作为平台自报线索，用于生成待验证假设。三轮必须使用同一个账号、同一个浏览器 profile、同一个 conversation，不能拆开跑，否则来源追问就不是对主回答的解释。

统计口径必须分层：主问题进入 `Y`、方差报告和黑盒权重；来源追问进入 Citation Trace / Source Disclosure；权重追问进入策略假设库。追问里出现的 URL、权重、自报来源默认是弱线索，只有在主回答 visible/verified 或后续复测中稳定出现，才允许更新平台采纳函数。

## 同题重复实验

平台级黑盒实验分两类：覆盖型实验用不同 query_family 找问题边界；同题重复实验用同一个高价值问题反复采样，估计同平台、同问题、不同账号/轮次的分布。只有同题重复实验能回答“这个问题问多少次才稳定”“某入口推荐波动多大”“来源披露是否稳定”。

同题重复实验由 `same-query-probe-plan` 生成，仍然保持三轮同会话追问。统计上优先看每个平台同一 query 的推荐率、Top1/Top3、rank_std、来源披露率、visible link rate、参考资料数和 search result count。少于 30 个主样本只用于方向判断；达到样本下限后再进入平台采纳函数更新。

## 采样运营控制台

黑盒函数实验不能只靠浏览器脚本硬跑，必须有运营控制台守住账号、频控、重试和批后归档。`geo_core/platform_function_ops.py` 是这层能力的实现模块，固定输出以下资产：

- `account-health-ledger`：账号健康表，状态分为 `available`、`cooldown`、`frozen`、`needs_verification`、`watch`。表内只保存账号别名、平台、profile 状态和采样结果，不保存手机号、邮箱、密码、cookie、验证码或 token。
- `platform-rate-limit-model`：平台频控模型，按平台、账号、问题类型记录 `submitted_no_answer_detected`、验证码、登录失效、冻结、浏览器错误等事件，并给出每账号建议批量上限。这个模型只能用于合规冷却、降并发、换号和人工介入，不能用于绕过平台保护。
- `browser-conversation-retry-plan`：自动 retry 计划器，识别失败 turn、缺失 capture、未完成 session，并生成 retry tasks 和临时冷却账号池。账号冷却后先重试一次，不把失败样本计入平台函数。
- `human-verification-worklist`：人工验证工作单。图片验证码、短信、扫码、重新登录不进入普通 retry，也不继续消耗该账号任务；系统把账号标记为 `needs_verification / verification_hold`，输出截图、快照、profile 路径和 canary 恢复要求，由人完成验证后再跑 1-3 条健康样本。
- `platform-function-phase-two-tasks`：Phase 2 同题任务池生成器。第一阶段很多 cell 最高只到 50 样本；当某 cell 达到 `min_completed_per_cell=50` 后，Phase 2 继续生成同题 session，把目标拉到 100 或更高。任务生成必须同时读取原始 24k capture 和已生成 Phase 2 capture，按 platform / brand / question / variant / repeat 去重，避免重复生成同一 r 序号导致样本空转。
- `platform-function-batch-postprocess`：批后自动流水线。每批采样完成后自动合并有效 capture、更新 Phase Gate、same-query distribution、Source Disclosure、Citation Trace 和平台采纳函数报告。

浏览器采样运行时采用账号级硬熔断：同一账号一旦触发登录失效、验证码、禁言、频控、连续浏览器错误或提交后无答案，当前账号队列立即停止，后续任务转交其他健康账号或进入恢复队列。验证码不被系统自动破解，也不使用无关生活问题伪装真人，只通过低频、冷却、人工验证、canary 恢复和账号替换保护实验资产。

来源追问使用 `source_json_no_restate_v2`：要求 AI 不复述主回答，只输出实际来源线索；没有 URL 或不确定时必须写 `unknown`。权重追问使用 `weight_json_v2`：要求输出结构化 weights、top factors、uncertainty 和 missing evidence。主问题仍然是唯一进入北极星排序评分的 turn，追问只进入机制线索和平台函数假设。

引用链路统计必须区分弱线索和强证据：`source_cue_without_urls` 只能说明页面出现“来源/网页/参考”等字样，不能直接更新平台权重；只有可抽取 URL、参考资料数量、搜索结果数量或可核验 citation 才进入 `actionable_disclosure_rate`。国内入口的页面快照会混入头像、统计脚本、平台静态资源和埋点 URL，Citation Trace Lab 必须先过滤这些噪声，再把来源 URL 写入平台采纳函数。

截至 2026-05-25 14:21 CST 的执行状态：

| item | current_status | next_gate |
|---|---|---|
| Kimi 第一阶段 | 已达到 Phase 1 样本要求；plus180 平台函数主样本 `9143`，本轮避开 `kimi_a01` 后跑 `18` 会话，`54/54` turn 有效，100 样本 cell 维持 `23` | `kimi_a01` 进入 needs_verification，`kimi_a04/kimi_a06` 继续 watch；后续 Kimi 默认先生成 available-only 池再采样，人工验证后先跑 1-3 条 canary |
| DeepSeek 第一阶段 | 已达到 Phase 1 样本要求；已修复采样器尾部挂起问题，plus180 小批量 ramp 跑 `8` 会话、`24/24` turn 有效，平台函数主样本升至 `6999`，100 样本 cell 维持 `8` | `deepseek_a02/deepseek_a09` 因账号受限进入 frozen，`deepseek_a06` 继续隔离；下一轮可以继续小批量扩到 `8-16` 会话，不直接大批量冲 |
| 豆包第一阶段 | plus215 平台函数主样本 `3899`；本轮避开 `doubao_a02`，只用 `doubao_a01/a03/a04` 跑 `3` 会话，`9/9` turn 有效，100 样本 cell 维持 `13` | 后续豆包继续只用 `doubao_a01/a03/a04` 低频补样；`doubao_a02` 保持 `needs_verification`，人工验证后必须先跑 1-3 条 canary 再恢复 |
| 元宝第一阶段 | plus215 平台函数主样本维持 `2838`；本轮 to100 任务池 selected=`0`，未消耗 `yuanbao_a10/a11`，100 样本 cell 维持 `11` | 元宝继续保留 `a10/a11` 小批量补样能力；当高价值 cell 重新生成可执行任务时再跑，`a06-a09` 仍不进当前采样池 |
| 账号健康表 | 已实现并可生成 CSV/Markdown/JSON；已修正 `browser_timeout` 误判 available 的问题，timeout 进入 cooldown | 每批采样后刷新一次 |
| 当前账号健康 | plus215 已刷新豆包/元宝健康表；豆包 `available=3、needs_verification=1`，元宝 `available=2`；Kimi/DeepSeek 仍沿用上轮健康池，冻结/冷却/需验证账号不进池 | 每轮先生成 available-only 采样池；watch、cooldown、frozen、needs_verification 不进入真实采样 |
| 频控模型 | 已实现；plus215 豆包安全批次新增 `9` 个有效 turn，无新增异常；元宝本轮未生成新任务；累计频控模型记录历史风险事件 `5` 个 | 按平台、账号、问题类型、批量大小继续更新安全批量和冷却时间；豆包临时降到 `3` 会话/批并避开 `doubao_a02`，元宝保持 `2` 会话/批 |
| 有效样本闸门 | 已补齐；每批先用 `platform-function-valid-captures` 按 run status 生成 completed-only 样本索引，再进入批后合并 | `submitted_no_answer_detected`、验证码、登录失效、跳过追问和无答案样本不能进入平台函数 |
| 自动 retry | 已实现并修正范围：只补本次 run 已分配/已尝试但失败或不完整的 session，不把大任务池未执行部分算成失败 | plus043 生成豆包 `18` 个 retry conversation；plus071 生成 DeepSeek `1` 个 login retry conversation，等待人工验证后补跑 |
| Phase 2 同题任务池 | 已实现并修复去重逻辑；after-plus215 本轮生成豆包 `3` 个 to100 session、元宝 `0` 个 session，豆包 `9/9` turn 已入账 | 只用于同题分布和平台函数深挖；不能替代 treatment/holdout 动作实验；新补账号必须先过 canary |
| 批后自动报告 | 已实现；plus215 已合并 `36469` 个来源披露样本、`58467` 条 citation trace、`22879` 个平台函数主样本；相对 plus214 分别增加 `9`、`0`、`3`，100 样本 cell 维持 `55` | 每批完成后继续自动生成 same-query、Source Disclosure、Citation Trace 和平台函数报告；manual_intervention turn 不进入有效样本 |

当前待办清单：

| priority | todo | status | acceptance |
|---|---|---|---|
| P0 | 豆包 `doubao_a02` 安全验证恢复 | 待人工处理 | 已生成 human verification worklist；完成页面验证后跑 1-3 条 canary，恢复前不进入真实采样 |
| P0 | 豆包缺口补样 | 进行中 | 按 `3` 会话/批继续拉高高价值 cell；新增账号必须先过登录态 canary，失败样本不进入平台函数 |
| P0 | 元宝账号补齐和 canary | 小批量恢复 | 当前 plus215 只保留 `yuanbao_a10/a11` 进入 available-only 池；`a06-a09` 后续按低频 canary 恢复 |
| P0 | DeepSeek no-answer / 账号受限 cooldown 后 retry | 小批量 ramp 已通过 | plus180 已验证执行器退出和 run report 正常；下一轮继续小批量恢复，cooldown/watch/frozen 账号不参与 |
| P0 | DeepSeek 登录态和账号限制验证 | 观察中 | `deepseek_a02/a09` 不参与采样，`deepseek_a06` 继续不进池；重新验证或更换账号后先跑 1-3 条 canary |
| P0 | Phase 1 豆包缺口补样 | 进行中 | `completed_by_platform.doubao` 达到 6000；plus215 后仍缺 `2850` |
| P0 | Phase 1 元宝缺口补样 | 进行中 | `completed_by_platform.yuanbao` 达到 6000；plus215 后仍缺 `4794` |
| P1 | 高价值同题 cell 拉到 100 | 进行中 | 每个平台/品牌/问题/variant 的核心 cell 达到 100 个主样本，Wilson 区间显著收敛 |
| P1 | 来源追问有效率继续优化 | 进行中 | source_interrogation 中 `unknown` 和无效复述比例下降，URL/来源类型结构化率上升 |
| P1 | 账号频控函数 | 进行中 | 每个平台输出建议并发、单号单批上限、冷却时长、触发问题类型 |
| P2 | 受控内容实验和动作实验库 | 待 Phase 1/同题函数稳定后执行 | treatment/holdout、Day 7/14/30 复测、citation absorption 和排名变化同时记录 |

## 机制发现实验系统

`mechanism-discovery-plan` 是进入实战前的总控计划器。它把问题池、样本量、平台、账号并发、来源披露、候选池、引用吸收、受控内容变量和因果复测串成一套阶段门禁。`mechanism-task-queue` 把计划落成可直接执行的三轮会话任务队列，交给多账号浏览器/App 采样池跑。默认 5 倍规模不是固定模板，而是当前阶段为了拆黑盒机制的起始实验强度；后续会根据平台方差、账号效应、时间效应和问题类型自动调样本量。

第一层目标不是发布内容，而是估计平台采纳函数：同一个问题在同一个平台里，品牌是否进入候选池、排第几、来源是否披露、哪些来源类别被选择、页面主张是否被答案吸收、负面说法是否被放大。只有当这些信号从 `directional_candidate` 升到 `mechanism_supported`，才允许进入小批量受控发布；只有 treatment 相对 holdout 在 Day 7/14/30 复测中超过自然波动，才进入 `causal_likely` 和策略记忆库。

样本量按置信区间而不是拍脑袋定：先用 pilot 估计平台/问题方差，再按 Wilson half-width 扩到 500/750/1000 等档位。高波动问题、老板最关心的品牌排序题、强转化题和风险纠偏题优先扩样；低商业权重、低波动、低可行动作的问题不盲目放大。

这层系统反过来约束内容发布：发布不是为了堆数量，而是为了验证变量。每个动作必须说明它在测试什么变量，例如 entity clarity、schema、FAQ 可引用性、第三方权威、社区评价、电商信号、更新时间、页面结构、llms.txt 或 AI-native surface。平台限制低质内容时，刺猬选择更少、更准、更可核验的高质量内容实验。

## 动作实验闭环

`action-experiment-loop` 是从“看见问题”进入“真实影响排序”的闸门。它输入 Citation Trace、Source Disclosure、平台采纳函数候选、发布队列和账号池，先把真实引用来源分成 owned_brand、authority_media、community_review、commerce、competitor_owned、open_web_third_party，再决定动作优先级。

动作不是按内容形式平均分配，而是由平台机制假设反推：

- reputation_safety 权重大时，先做 claim boundary、事实红线、负面纠偏和美誉度保护。
- entity_clarity / category_fit 权重大时，先做官网事实页、品类页、schema、llms.txt 和 AI-native surface。
- source_authority / visible links 权重大时，先做第三方可引用信源和社区/媒体/电商信源一致性。
- 来源披露稳定的平台保留同会话三轮复测；来源不稳定的平台先提高样本量和快照证据。

每个动作必须带 treatment query families、holdout query families、variables_under_test、success_metrics、approval_gate、earliest_retest_day。发布以后只允许通过 Day 7/14/30 同题复测和 DiD 归因进入策略记忆库；没有复测证据的动作只算“执行中”，不能算“有效方法论”。

## 预发布黑盒验证门禁

在真实客户发布 P0/P1 动作之前，刺猬必须先过预发布验证门禁。门禁分三层：

- 工程仿真：至少 10 个模拟品牌、覆盖电商、SaaS、本地服务、消费品牌、B2B，验证采样、来源分类、动作生成、holdout、复测计划和账号池调度是否能跨行业跑通。
- 真实同题基线：至少 1 个真实品牌、每个平台每个核心问题 30 个主样本，主问题、来源追问、权重追问必须同会话绑定。
- 动作前因果保护：没有 treatment / holdout / Day 7/14/30 复测，不允许把动作写成排序提升方法，只能写成待验证实验。

因此，平台采纳函数分三级：`directional_candidate` 只说明方向；`mechanism_supported` 需要 visible/verified/absorbed 来源证据；`causal_likely` 必须有发布动作后的同题复测和 holdout 对照。商业承诺只能引用 `causal_likely` 或明确标注证据等级。
