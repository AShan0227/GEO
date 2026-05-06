# 各 AI 平台信息采集机制深度汇总（V2）

> **更新日期**：2026-04-28
> **V2 升级**：每个平台细到"如何快速被收录"、"具体 API 提交方式"、"实测时间窗口"
>
> 这份汇总是 KK 的核心知识资产 —— 不是泛泛而谈"做内容质量"，是**你今天就能动手的具体动作**。

---

## ⭐ 必看：IndexNow 一拳打四个 AI

**IndexNow 是 KK 给你的最大杠杆**：一个 API 调用，自动通知所有支持的搜索引擎。

```bash
# 一次调用 = 通知 Bing + ChatGPT + Yandex + Naver + Seznam + Yep
curl -X POST "https://api.indexnow.org/IndexNow" \
  -H "Content-Type: application/json" \
  -d '{
    "host": "your-site.com",
    "key": "abc123def456",
    "urlList": ["https://your-site.com/new-page"]
  }'
```

**生效时间**：24 小时内（Bing 官方，ChatGPT 间接受益）
**支持平台**：Microsoft Bing、ChatGPT (via Bing)、Yandex、Naver、Seznam、Yep
**官方文档**：https://www.bing.com/indexnow/getstarted
**KK 自动化**：V1.3 已生成 `templates/deploy/` 含 IndexNow setup 指南

---

## ⭐ 关键对应表（KK 用户该做什么）

| 你想被这个 AI 看见 | 最快路径 | 时间窗口 | 难度 |
|---|---|---|---|
| ChatGPT (OAI-SearchBot) | Bing Webmaster + IndexNow | 3-14 天 | ⭐ 超简单 |
| Perplexity | PerplexityBot 白名单 + 优质内容 + Perplexity Pages（如有 Pro）| 1-7 天 | ⭐⭐ 简单 |
| Claude | **Brave Search Web Discovery** + 自有站 schema + Wikipedia | 7-30 天 | ⭐⭐⭐ 中等 |
| Gemini / Google AI Overview | Google Search Console 提交 sitemap + IndexNow（Bing 间接）| 1-7 天 | ⭐⭐ 简单 |
| Grok | X 长帖发布 | 实时 | ⭐⭐ 简单 |
| 豆包 | IndexNow + 抖音号/头条号有内容 | 24-48 小时 | ⭐⭐⭐ 中等 |
| 元宝 | 公众号原创文章（关键词命中 + 阅读量 + 互动）| 7-14 天 | ⭐⭐⭐⭐ 较难 |
| Kimi | 知乎专栏发布 + 长博客自有站 | 7-30 天 | ⭐⭐⭐ 中等 |
| 文心 / 文小言 | 百度搜索资源平台 + 百家号 | 1-7 天 | ⭐⭐ 简单 |
| DeepSeek | 通用 SEO（百度/必应都做）| 7-30 天 | ⭐⭐⭐ 中等 |
| 通义千问 | 通用 SEO + 阿里生态可能加权 | 7-30 天 | ⭐⭐⭐ 中等 |
| 智谱清言 | 通用 web 检索 | 7-30 天 | ⭐⭐⭐ 中等 |

---

## 二、海外 AI 平台深度

### 1. ChatGPT（OpenAI）

#### 数据流入路径
```
你的内容 → Bing 索引 (主要)
        → 自有站爬取 (GPTBot 训练 / OAI-SearchBot 搜索)
        → 用户主动让 ChatGPT 访问 URL (ChatGPT-User)
                    ↓
        ChatGPT 答案合成（5-7 引用）
```

#### 三个爬虫的具体差别（KK 用户要懂）

| 爬虫 | 用途 | 你能控制吗 | 影响 |
|---|---|---|---|
| `GPTBot` | 训练未来模型 | ✅ robots.txt 可禁 | 长期影响 ChatGPT "记住"你 |
| `OAI-SearchBot` | ChatGPT Search 实时检索 | ✅ robots.txt 可禁 | **这才是被引用的关键** |
| `ChatGPT-User` | 用户让 ChatGPT 访问特定 URL | ✅ robots.txt 可禁 | 实时高质量信号 |

**KK 建议默认配置**：
- ✅ Allow OAI-SearchBot（必须 - 不允许就不会被引用）
- ✅ Allow ChatGPT-User（推荐 - 实时信号最强）
- ⚖️ GPTBot：你可以禁（不让训练但仍然被引用）

#### 收录速度（实测）
- 新内容首次收录：**3-14 天**
- 用 IndexNow 推送：**24 小时内**（最快）
- robots.txt 改动：24-48 小时生效

#### 必做基础设施
1. **Bing Webmaster Tools 注册** + 验证
2. **提交 sitemap.xml**
3. **启用 IndexNow**（生成 key + 上传 验证文件）
4. **每次新内容用 IndexNow API 推送**
5. ⚠️ 内容必须在 **初始 HTML** 中（Client-side 渲染的内容 OAI 看不见）

#### 商品 Shopping
- **Shopify / Etsy 自动接入**（无需配置）
- 其他：申请 [chatgpt.com/merchants](https://chatgpt.com/merchants)
- Feed 格式：JSONL/CSV/TSV/Parquet (gzip/zstd)
- 投递：SFTP push

#### 实证排序因子（2026）
- **80% 引用 URL 不在 Google 前 100**（SEO ≠ GEO）
- Listicles 占 43.8% 引用类型
- 120-180 词/小节标题 → +70% 引用率
- 30 天内更新 → +3.2x 引用
- 自发引用率 1%（ChatGPT 不主动标来源，需用户问"有什么参考"）

---

### 2. Perplexity

#### 数据流入路径
```
用户提问 → 实时 Web 检索 (Bing API + 自家爬虫)
                ↓
        PerplexityBot 抓取候选页
                ↓
        Hybrid Retrieval（关键词 + 语义嵌入）
                ↓
        ⚠️ 关键：抓首段 1-2 句作为答案
                ↓
        4-8 个引用源
```

#### 爬虫
- `PerplexityBot/1.0`（声明的，遵守 robots.txt）
- `Perplexity-User/1.0`（用户触发，一般忽略 robots.txt）
- ⚠️ **Stealth crawler**（Cloudflare 2026 实证 - 绕过禁令，无解决方案）

#### 收录速度
- robots.txt 变化：**24 小时**生效
- 新内容自然收录：**1-7 天**
- 通过 Perplexity Pages 提交：**即时**（Pro 用户独享）

#### 必做（按优先级）
1. ✅ robots.txt allow PerplexityBot
2. ✅ Schema 完整（Schema 占 Perplexity 排名 10%）
3. ✅ **答案前置**（首段 1-2 句直接答 - Perplexity 实测最强信号）
4. ✅ 内容**新鲜度**（Perplexity 算法 freshness 占 **40%**！每 2-3 天更新）
5. ⭐ **Perplexity Pages 提交**（Pro 用户能直接 inject 内容到索引）
6. ✅ Reddit 真实讨论（占 47% 引用源）
7. ✅ YouTube 评测（占 14% 引用源）

#### 实证排序因子（2026 算法）
- Freshness: **40%** ← 最高
- Citation Frequency: 35%
- Domain Authority: 15%
- Schema markup: 10%
- Security (HTTPS): 5%

#### 内容衰减曲线
- 前 30 分钟：需 1000+ 曝光 + 4.2% CTR 才能进顶端
- 2-3 天后：visibility 开始下降
- → **结论：Perplexity 是"持续更新"游戏，不是"一次发布"**

---

### 3. Claude（Anthropic）⭐ 重大新发现

#### Claude 的"秘密"：用 Brave Search 不是 Google/Bing

**这是 KK V1.3 重大新发现**：Claude 的主要 web 检索系统是 **Brave Search**（独立索引，不依赖 Google/Bing）。

#### 数据流入路径
```
你的内容 → Brave Web Discovery 索引 (主要！)
        → ClaudeBot 训练
        → Claude-SearchBot 索引
        → Claude-User 用户主动访问
                ↓
        Claude 答案合成（自发引用率 16%，最高）
```

#### 三个爬虫
| 爬虫 | 用途 | 重要性 |
|---|---|---|
| `ClaudeBot/1.0` | 训练 | 中 |
| `Claude-User/1.0` | **用户主动让 Claude 访问 URL** | **⭐ 最高 - 你的内容被 Claude 主动推荐了** |
| `Claude-SearchBot/1.0` | 搜索索引 | 高 |

⭐ 严格遵守 robots.txt，支持 Crawl-delay。

#### 必做
1. ✅ robots.txt allow 全部 3 个 Claude bot
2. ✅ **加入 Brave Search 生态**（重大新动作 - V1.3 新增建议）
   - 装 Brave Browser
   - 启用 Web Discovery Project（贡献匿名数据帮 Brave 索引）
   - 你的网站会通过 Brave Browser 用户访问被自然索引
3. ✅ Schema 完整（Article、FAQPage、HowTo）
4. ✅ Wikipedia 词条（Claude 重度依赖）
5. ✅ 权威媒体 PR（Reuters / NYT / BBC 等）
6. ✅ 长内容（Claude 偏好读全文，不只是 snippet）

#### 收录速度
- 7-30 天（比 ChatGPT 慢但更稳定）
- 通过 Brave Web Discovery：被动索引，需要 Brave 用户访问

#### 实证特点
- 自发引用率 16%（最高 of major AIs）
- Cloudflare 数据：每 20583 次爬取产生 1 次推荐流量（深度索引但流量不替代）

---

### 4. Gemini / Google AI Overview

#### 重要澄清（V1.3 修订）
- **Gemini 不是独立索引**，是 Google Search 加生成层
- AI Overview 用 **Googlebot**（普通爬虫）
- **Google-Extended 仅用于 Gemini APP / Vertex AI 训练**，**不影响 AI Overview 排名**
- 阻止 Google-Extended 不影响搜索/AI Overview 出现率

#### 必做
1. ✅ 经典 SEO（这是基础）
2. ✅ Google Search Console 提交 sitemap
3. ✅ IndexNow（间接通过 Bing - Google 没直接支持但 Bing 索引会被参考）
4. ✅ Schema.org 完整（+73% AI Overview 选中率）
5. ✅ E-E-A-T 信号（96% 引用品牌都有）
6. ✅ Knowledge Graph 实体关联（15+ 实体 = 4.8x boost）
7. ✅ YouTube 内容（视频元数据 = 最强相关因子，相关性 0.664）

#### 收录速度
- 经典 SEO：1-7 天
- IndexNow：24-48 小时

#### 实证排序因子（ALM Corp 2026）
- 语义完整度（r=0.87）
- 多模态内容（+156% 选中率）
- 实时事实校验（+89%）
- E-E-A-T（96% 引用品牌都有）
- Knowledge Graph 实体密度
- 结构化数据（+73%）

#### 反直觉发现
- 品牌网络提及与 AI Overview 相关性 **0.664**
- 反链相关性 **0.218**（差 3 倍）
- → **结论：被提到 > 被链接到。"提到"才是真正的 ranking signal**

---

### 5. Grok（xAI）

#### 数据流入
- **X/Twitter 独占**（xAI 收购后独家）
- X TOS（2025.6）禁止第三方拿 X 数据训练 AI
- Spaces 音频房间被索引

#### 必做
- 在 X 注册账号 + 实名
- 长帖（thread）格式（Premium+ 25,000 字）
- 数据 / 图表 / 截图加分
- 与行业 KOL 互动（进入他们的 context）
- 主持 / 参与 X Spaces

#### 收录速度
- 实时（你发推 30 秒内 Grok 就能引用）

#### 不要做
- AI 批量生成内容（2026.3 大封号事件）
- 买粉（X 主动检测）

---

## 三、国内 AI 平台深度

### 6. 豆包（字节跳动）

#### 数据流入路径
```
抖音视频/直播 (~40%)  ← 字节系生态优先
头条/西瓜 (~25%)
抖音百科 (~10%)
        +
新闻媒体 (~15%)
通用 web (~10%)
                ↓
        豆包答案合成
```

#### 爬虫
- `Bytespider`（⚠️ Cloudflare 实证：**不遵守 robots.txt**，无 IP 段公示）

#### 收录速度（实测）
- IndexNow 不直接支持豆包
- 但提交 sitemap 到 AI 站长工具 + IndexNow → **24 小时内被字节系发现**
- 抖音 / 头条号发布：实时被豆包索引

#### 2026 升级（V1.3 数据）
- GEO 权重提升到 35%（地理 + 来源 + 可验证性）
- 跨平台一致性验证：信息一致 +70% 收录率
- **新鲜度周期 24-48 小时**
- 实时内容 ×3 权重（vs 静态）

#### 必做
1. ✅ 抖音号注册 + 完成实名
2. ✅ 头条号注册 + 完成实名
3. ✅ 抖音百科创建品牌词条（重要 - 长期权重）
4. ✅ 自有站 IndexNow（Bing 索引也间接帮助）
5. ✅ 跨平台信息一致（官网/抖音/头条同步品牌资料）
6. ✅ 真人出镜（避免 AI 口播感）
7. ✅ PC 端页面 ≤ 3 秒加载，移动端 ≤ 1 秒

#### 新站门槛（实测警告）
- ✅ 备案（中国域名必须）
- ✅ 至少几条外链（哪怕来自抖音号 bio / 头条号 bio）
- ❌ 没备案 + 没外链的新站：豆包 RAG 阶段不会优先

---

### 7. 元宝（腾讯）

#### 数据流入路径
```
微信公众号 (~50%)  ← 元宝独家！
视频号 (~15%)
看一看 / 搜一搜 (~10%)
微信小程序内容
        +
新闻媒体 (~15%)
通用 web (~10%)
                ↓
        元宝答案合成（基于混元 + DeepSeek-R1）
```

#### 关键事实（2026.2）
- 5000 万日活、1.14 亿月活
- 全网**唯一**支持调用微信公众号内容的 AI 工具
- 微信 → 公众号文章 → 视频号也可 @元宝（双向集成）

#### 收录速度 + 引用条件（实测）
公众号文章被元宝引用的**实测条件**：
- ✅ 关键词命中（标题 + 首段含关键词）
- ✅ 阅读率（不只是阅读量，是"阅读 / 推送"）
- ✅ 读后关注率
- ✅ 阅读时长 / 完读率
- ✅ 互动率（点赞、在看、分享、评论）
- ✅ 账号活跃度（持续更新）
- ⏰ 通常 7-14 天内开始被引用

#### 必做
1. ✅ 公众号注册 + 个人 / 企业实名
2. ✅ 原创深度文（≥1500 字）
3. ✅ 标题 + 首段含核心关键词
4. ✅ 文末有"在看 / 转发 / 关注"自然引导（不要诱导）
5. ✅ 视频号同步关联（增加微信生态权重）
6. ✅ 持续更新（每周 1-2 篇）
7. ⭐ **新功能**：在公众号 / 视频号内容中可以**@元宝**（系统会自动关联）

#### 难点
元宝是收录门槛最高的国内 AI（实测）：
- 新公众号 0 阅读量 → 元宝不引用
- 普通文章（阅读 < 500） → 元宝偶尔引用
- 高赞文章（阅读 > 5000，互动率 > 5%） → 元宝高频引用

**KK 建议**：公众号是"长期投资"，不是"快速见效"。

---

### 8. Kimi（月之暗面）

#### 数据流入路径
```
知乎 (~30%)  ← 突出
通用 web SEO (~25%)
新闻媒体 (~20%)
公众号 (~10%)
学术 / 书籍 (~15%)
                ↓
        Kimi 答案合成（200 万字 context，不怕长内容）
```

#### 收录速度
- 通用 web：7-30 天
- 知乎专栏：发布后 1-7 天可被检索

#### 必做
1. ✅ 知乎账号 + 完成实名
2. ✅ 知乎专栏长文（≥800 字）
3. ✅ 利益相关声明（必须，否则降权）
4. ✅ 学术风深度内容
5. ✅ 自有站 SEO（百度 + 必应都做）
6. ⚠️ 不要刷赞（Kimi 关联检测知乎反作弊数据）

---

### 9. 文心一言 / 文小言（百度）

#### 数据流入路径
```
百度百科 (~25%)
百家号 (~25%)
百度知道 (~15%)
        +
百度搜索排名（传统 SEO）(~25%)
新闻媒体 (~10%)
                ↓
        文心答案合成
```

#### 收录速度
- 百度搜索资源平台提交：**1-7 天**（最快的国内 AI）
- 百度百科审核：1-3 天
- 百家号实时

#### 必做
1. ✅ **百度搜索资源平台**注册 + 提交（链接：ziyuan.baidu.com）
2. ✅ 百度百科创建品牌词条 + 创始人 + 产品
3. ✅ 百家号注册 + 垂类认证
4. ✅ 百度知道 Q&A（自然形态）
5. ✅ 自有站做经典百度 SEO（百度蜘蛛抓取频率）

---

### 10. DeepSeek（深度求索）

#### 数据流入
- 无生态绑定，纯 web 检索
- 联网搜索（V2.5 起支持）
- 多关键词并行检索

#### 必做
- 通用 SEO（百度 + 必应都做）
- IndexNow 推送
- 高质量原创内容
- 关键词密度均衡

#### 收录速度
- 7-30 天（依赖 Bing/百度索引）

---

### 11. 通义千问（阿里）

#### 数据流入
- 通用 web 检索为主
- 阿里生态可能加权（淘宝商品 / 1688）
- 引用源标准化（低幻觉）

#### 必做
- 通用 SEO
- 引用规范（参考链接格式严谨）
- 淘宝店铺优化（如电商）

---

### 12. 智谱清言（ChatGLM）

#### 数据流入
- 通用 web 检索
- 学术资源偏好

#### 必做
- 同 DeepSeek + 学术风内容

---

### 13. 混元（腾讯）

实际上是元宝的底层模型 - 走元宝路径即可。

---

## 四、跨平台一站式打法（KK V1.3 推荐）

### 第 0 层：必做基础（小白也能做，10 分钟）

```bash
# 1. IndexNow 设置
- 生成 key（任何 32 位字符串）
- 上传 key.txt 到网站根目录
- 配置 KK 自动每次新内容推送

# 2. robots.txt 设置（KK 自动生成）
- Allow GPTBot, OAI-SearchBot, ChatGPT-User
- Allow ClaudeBot, Claude-User, Claude-SearchBot
- Allow PerplexityBot, Perplexity-User
- Allow Googlebot, Google-Extended, bingbot
- Allow Baiduspider, Bytespider

# 3. Sitemap 提交
- Bing Webmaster Tools
- Google Search Console  
- 百度搜索资源平台（中国域名）

# 4. Schema.org（KK 自动生成）
- Organization
- Product (电商) 或 Article (内容)
- FAQPage
```

### 第 1 层：必做账号（小白 30 分钟）

**国内**（5 个核心）：
- 抖音号（喂豆包）
- 头条号（喂豆包）
- 公众号（喂元宝）
- 知乎（喂 Kimi）
- 百家号（喂文心 + DeepSeek）

**海外**（3 个核心）：
- X / Twitter（喂 Grok + 通用）
- LinkedIn（B2B 加分）
- 自有 GitHub / Medium（一份内容多平台分发）

### 第 2 层：内容铺设（持续运营）

只挑 2-3 个平台主攻，不要 9 个都做：
- 国内 C 端：抖音 + 公众号
- 国内 B2B：知乎 + 公众号  
- 海外 B2C：Reddit + YouTube
- 海外 B2B：LinkedIn + Medium / 自有 blog

### 第 3 层：进阶优化

- Wikipedia 词条（一处见效，所有 AI 受益）
- 主流媒体 PR（Reuters / NYT / 36 氪 / 界面 等）
- 行业奖项 / 认证

---

## 五、KK V1.3 给小白的"5 分钟可见性套餐"

如果你只能做 **1 件事**，做 IndexNow + robots.txt：

```bash
cd ~  # 假设你的网站在本地有备份
claude
> 用 KK 给我做"5 分钟可见性套餐"

KK：
1. 我会帮你生成 4 个文件：
   - key.txt（IndexNow 验证文件）
   - robots.txt（含 11 个 AI 爬虫白名单）
   - sitemap.xml（自动生成）
   - llms.txt（未来保险）
2. 给你 3 个提交链接：
   - Bing Webmaster Tools 注册（5 分钟）
   - Google Search Console（已有 Google 账号 1 分钟）
   - 百度搜索资源平台（中国域名 5 分钟）
3. 教你一句 curl 命令，每次发新内容时推送 IndexNow

完成后，30 天内 ChatGPT / Bing / 各 AI 至少能"看见你"。
排名第 100 也是"被看见"。这是 0 → 1。
```

---

## 六、原始来源（带链接）

主要参考：
- [OpenAI Crawler Documentation](https://platform.openai.com/docs/gptbot)
- [OpenAI Commerce Feed Spec](https://developers.openai.com/commerce/specs/feed/)
- [Anthropic Crawler Docs](https://privacy.claude.com/en/articles/8896518)
- [Perplexity Crawler Docs](https://docs.perplexity.ai/docs/resources/perplexity-crawlers)
- [Google Crawling Infrastructure](https://developers.google.com/crawling)
- [IndexNow Official](https://www.bing.com/indexnow/getstarted)
- [Brave Web Discovery](https://support.brave.app/hc/en-us/articles/4409406835469)
- [Profound AI Citation Patterns 2026](https://www.tryprofound.com/blog/ai-platform-citation-patterns)
- [ALM Corp Google AI Overview Data 2026](https://almcorp.com/)
- [SE Ranking llms.txt Study 2026](https://seranking.com/blog/llms-txt/)
- [Cloudflare AI Bot Report 2026](https://blog.cloudflare.com/control-content-use-for-ai-training/)
- [Cloudflare Perplexity Stealth Crawler 2026](https://blog.cloudflare.com/perplexity-is-using-stealth-undeclared-crawlers-to-evade-website-no-crawl-directives/)
- [白杨 SEO 国产 AI 来源分析](https://www.baiyangseo.com/blog/1112.html)
- [豆包 GEO 优化研究 2026](https://blog.csdn.net/alam123/article/details/159217678)
- [腾讯元宝公众号集成研究](https://blog.csdn.net/qq_43792385/article/details/145627862)
- [Bing Webmaster Tools](https://www.bing.com/webmasters/)
- [Google Search Console](https://search.google.com/search-console)
- [百度搜索资源平台](https://ziyuan.baidu.com)
