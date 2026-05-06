# AI 排序与引用的实证规律

> 最后更新：2026-04
> 本文档汇总各平台公开实证数据，**所有数据带引用**

这是 KK 区别于其他工具的核心知识资产 —— 不是猜的，是有数据的。

---

## 一、跨平台共通规律

### 1. 内容结构 > 内容长度

| 内容形式 | 引用率提升 | 来源 |
|---|---|---|
| 一致的标题层级（H1→H2→H3） | +40% | SE Ranking 2026 study |
| How-to / FAQ / Comparison 格式 | +42% | Multiple 2026 studies |
| 结构化数据标记（schema） | +73% Google AI Overview 选中率 | ALM Corp 2026 |
| 多模态内容（含图/视频/图表） | +156% AI 选中率 | 2026 综合研究 |

### 2. 答案要前置（Answer-first 原则）

**Perplexity 官方文档**：
> "Perplexity 提取它找到的最直接的片段。当页面以 1-2 句直接回答开头时，它最容易被引用。"

**ChatGPT 经验法则**：
- 段落首句即应包含核心结论
- 然后展开论证

实操：
- ❌ "在讨论 X 之前，让我们先回顾历史..."
- ✅ "X 的最佳选择是 Y，因为... 历史背景如下..."

### 3. 品牌"提及"比"反链"更重要（Google AI Overview）

ALM Corp 2026 数据：
- 品牌网络提及 vs AI Overview 可见性相关系数：**0.664**
- 反链 vs AI Overview 可见性相关系数：**0.218**

YouTube 视频标题/转录/描述里提到品牌 = 与 Google AI Overview 可见性最强相关因子。

### 4. AI ≠ 传统 SEO

ALM Corp 2026：
- Google AI Overview 引用 URL 中只有 **38%** 在 SERP 前 10
- 7 个月前这个数字是 **76%**
- 趋势：AI 越来越独立判断，不依赖搜索排名

### 5. 具体数据 > 模糊主张

可被引用：
- ✅ "减少入职时间 40%"
- ✅ "服务 12,000 家中小企业"
- ✅ "2026 Q1 完成 3 轮迭代"

不可被引用：
- ❌ "我们的解决方案带来增长"
- ❌ "行业领先"
- ❌ "广受好评"

### 6. 通用警告：⚠️ 空 schema 反而降权

**关键发现**：通用、未填充属性的 schema 比"无 schema"更糟糕 —— 引用率 **-18 个百分点**。

实操：
- 要么不加 schema
- 要么填充完整 + 与页面可见内容一致
- ❌ 不要套个空模板就走

来源：2026 multiple schema validation studies

---

## 二、ChatGPT 实证规律

### 引用源占比（Profound 2026 数据）
- Wikipedia: 7.8%（最高单一源）
- 主流媒体: 大头
- Reddit: 5%（在降）
- 自有站: 视权威度

### 数据来源
- 训练数据：通过 GPTBot 爬取
- 实时搜索：通过 OAI-SearchBot
- 用户访问：通过 ChatGPT-User
- **商品推荐：OpenAI 自己的 Product Feed（不是 Bing Merchant Center！）**

### Shopping 通道
- 应用入口：[chatgpt.com/merchants](https://chatgpt.com/merchants)
- Feed 格式：JSONL/CSV/TSV/Parquet（gzip/zstd 压缩）
- 投递方式：SFTP push（OpenAI 给端点）
- **Shopify 和 Etsy 商品自动接入**，无需额外配置
- 起始要求：~100 个代表性商品
- 必填字段：feed_id, account_id, target_merchant, target_country, product id, variant id, variant title

### 实战建议
1. **第一步**：自有站结构化（Wikipedia + schema + topic cluster）
2. **第二步**：Bing Webmaster Tools 提交（双保险）
3. **第三步**：Shopify/Etsy 用户自动接入；其他申请 chatgpt.com/merchants
4. **第四步**：媒体PR（Wikipedia 必备依据）

---

## 三、Perplexity 实证规律

### 引用源占比（Profound 2026 数据）
- **Reddit: 46.7%** of top-10 citations
- YouTube: 13.9%
- News media: ~15%
- Wikipedia: ~10%
- Owned: ~10%
- 平均每答案引用：4-8 个

### 关键技术细节
- **答案前置**：首段 1-2 句直接答 = 最高引用率
- **新鲜度**：比其他平台权重更高，时效性 query 优先抓最新
- **域名权威度**：核心因子（确认）
- **Schema**：完整的 schema 显著提升排名
- **Shopify**：直接集成（自动）
- **Merchant Program**：申请获额外加权

### ⚠️ 风险警告
Cloudflare 2026 报告：Perplexity 使用未声明的 stealth crawler 绕过 no-crawl 指令。如果你 robots.txt 禁止 Perplexity，它仍可能抓取。无解决方案。

---

## 四、Claude (Anthropic) 实证规律

### 3 个爬虫（V1 漏了！）

| 爬虫 | 用途 | 触发 | 重要性 |
|---|---|---|---|
| ClaudeBot | 训练 | 持续爬 | 中 |
| **Claude-User** | **用户主动让 Claude 访问 URL** | **实时** | **⭐ 最高（说明 Claude 在主动推荐你的内容）** |
| Claude-SearchBot | 搜索索引 | 周期 | 中-高 |

### 关键发现
- Claude 在引用率上是诚实的（16% 自发引用，最高）
- 但偏好权威媒体 / 学术 > 社区讨论
- robots.txt 严格遵守（与 Bytespider 相反）
- 支持 Crawl-delay（少有 AI 爬虫支持）

### Crawl 性价比
Cloudflare 2026 数据：Claude 每 20,583 次爬取产生 1 次推荐流量（最差）—— 但**这是从用户角度看**，对品牌方反而是好事：你的内容被深度索引但不被替代搜索引擎。

---

## 五、Google AI Overview / Gemini 实证规律

### Google-Extended 重大澄清
**V1 错误**：曾说 Google-Extended 关系到 Gemini 排名。
**实际**：Google-Extended 仅用于 Gemini APP / Vertex AI 的**训练**。
- 阻止 Google-Extended **不影响 Google 搜索/AI Overview 排名**
- AI Overview 用普通 Googlebot 抓取

### 7 大排序因子（ALM Corp 2026）
1. 语义完整度（r=0.87）
2. 多模态内容（+156% 选中率）
3. 实时事实校验（+89%）
4. 向量嵌入对齐（r=0.84）
5. E-E-A-T 权威信号（96% 引用）
6. 实体知识图谱密度（15+ 关联实体 = 4.8x boost）
7. 结构化数据（+73%）

### AI Overview 数据
- 60%+ 搜索现在显示 AI Overview（2025）
- 88% 答案引用 3+ 来源
- 清单文章主导商业 query
- **YouTube 视频元数据 = 最强相关因子**
- 38% 引用 URL 在 SERP top 10（趋势走低）

### 商品（Shopping Graph）
- Google Merchant Center Feed 必备
- 库存/价格实时更新（不准 = 直接停用）
- Reviews 集成（Yotpo/Trustpilot 等）

---

## 六、Grok (X/Twitter) 实证规律

### 内容来源
- X/Twitter 实时数据（独占）
- 长帖（threads）权重高
- Spaces 音频房间被索引
- 引用频次低（X TOS 阻止外部 AI 训练 X 数据，xAI 独家）

### 关键技巧
- 长帖 > 短推
- 数据 / 图表 / 截图加分
- 与行业 KOL 互动 = 进入他们 context
- 不要 AI 批量生成（2026.3 大封号事件）

---

## 七、国内 AI 实证规律

### 豆包（字节）
**实证案例**：
- 某英语培训机构在官网+自媒体展示资质（教育部认证、清华合作）后，豆包推荐率从 **35% → 78%**，转化率 +180%
- 关键："准确、结构化、可验证的信息资产"

**数据流**：
- 抖音视频/直播 → 豆包优先索引
- 今日头条 → 同上
- 抖音百科 → 长期权重
- 通用 web → 次级
- 特殊：内容必须可被字节系搜索找到

### 元宝（腾讯）
**关键事实**：
- 微信公众号被深度索引（独家）
- 视频号联动加权
- 看一看 / 搜一搜次级

**实战**：
- 一篇高质量公众号深度文 > 10 篇普通博客

### Kimi（月之暗面）
**关键事实**：
- 知乎引用占比突出
- 长文本理解能力（200万字）→ 长内容更易被深度引用
- 通用 web 联网搜索

**实战**：
- 知乎专栏文章 > 单回答
- 有数据的研究类内容最强

### 文心一言 / 文小言（百度）
**核心**：百度生态全套
- 百度百科：权威源
- 百家号：垂直认证后大幅加权
- 百度知道：长尾 query
- 百度搜索 SEO：传统玩法仍有效

### DeepSeek
- 无生态绑定
- 联网搜索为主
- 等同于做必应/百度的传统 SEO + schema

### 通义千问
- 阿里生态可能加权（淘宝/天猫）
- 主要靠通用 web

---

## 八、爬虫合规光谱

Cloudflare 2026 数据：哪些 AI 爬虫**真**遵守 robots.txt：

### 🟢 良好遵守
- **GPTBot**（OpenAI 训练）
- **OAI-SearchBot**（OpenAI 搜索）
- **ClaudeBot / Claude-SearchBot**（Anthropic）
- **PerplexityBot**（已声明的）
- **Google-Extended**
- **Googlebot**

### 🟡 部分遵守 / 用户触发例外
- **ChatGPT-User**（用户主动请求时不遵守）
- **Claude-User**（同上）
- **Perplexity-User**（同上）

### 🔴 不遵守 / 有问题
- **Bytespider**（字节）：Cloudflare 报告完全无视 robots.txt，不公开 IP 段
- **Perplexity stealth crawlers**（未声明）：Cloudflare 报告绕过禁令
- 各种 SEO 工具爬虫（AhrefsBot 等）

### 给 KK 的部署建议
- 可以放心 ALLOW 良好遵守的爬虫
- 部分遵守的：用户触发就让它过
- Bytespider 和 stealth crawler：写 Disallow 也无效，就别浪费规则

---

## 九、llms.txt 现实检查（必须看）

### 数据
- 采用率：10.13%（30万域名样本，SE Ranking 2026）
- **没有任何主流 AI 平台官方使用 llms.txt 作为排序信号**
- Google 公开声明：不使用
- Anthropic / OpenAI / Perplexity 未承诺

### 哪些工具会读？
- 开发者工具：Cursor、Continue、Aider、各种 RAG 框架
- 主流 AI 助手：基本不读

### 实测影响
- "AI 引用与 llms.txt 之间无相关性" —— 多个 2026 研究

### KK 的立场
- 仍然生成 llms.txt（成本极低、未来可能标准化）
- **不要承诺它能提升 AI 引用**
- 标记为"低成本未来保险"，不是"立即生效优化"

---

## 十、给 KK 的核心准则更新

基于以上实证：

1. **schema 必须填满 + 与可见内容一致**（空 schema 反而扣 18 分）
2. **首段写答案**（Perplexity 直接抓首段）
3. **YouTube 内容是被 Google AI Overview 引用的最强信号**
4. **品牌网络提及 > 反链**（搞内容营销不是搞 SEO）
5. **结构化格式（FAQ/How-to/Comparison）+42% 引用**
6. **OpenAI 自有 Commerce Feed 单独申请**（不是 Bing Merchant Center）
7. **Shopify/Etsy 用户自动接入 ChatGPT**（提示用户优势）
8. **国内品牌：内容生态绑定 > 通用 SEO**
9. **品类合规第一**（小红书 2026.2 三品一械、抖音同步）
10. **llms.txt 是保险不是利剑**

---

## 引用来源

- [SE Ranking llms.txt 研究](https://seranking.com/blog/llms-txt/)
- [Profound AI Citation Patterns](https://www.tryprofound.com/blog/ai-platform-citation-patterns)
- [ALM Corp Google AI Overview 数据](https://almcorp.com/blog/google-ai-overview-citations-drop-top-ranking-pages-2026/)
- [OpenAI Commerce Feed Spec](https://developers.openai.com/commerce/specs/feed/)
- [OpenAI Crawler Docs](https://platform.openai.com/docs/gptbot)
- [Anthropic Crawler Docs](https://privacy.claude.com/en/articles/8896518)
- [Perplexity Crawler Docs](https://docs.perplexity.ai/docs/resources/perplexity-crawlers)
- [Google-Extended Docs](https://developers.google.com/crawling)
- [Cloudflare AI Bot 报告 2026](https://blog.cloudflare.com/control-content-use-for-ai-training/)
- [Otterly llms.txt 实验](https://otterly.ai/blog/the-llms-txt-experiment/)
- [豆包推广案例数据](https://zhuanlan.zhihu.com/p/2012637963197108978)
