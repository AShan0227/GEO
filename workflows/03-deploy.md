# Phase 3: Deploy · 自有站部署包

## 目的

生成所有可以直接部署到品牌官网的 AI 友好文件。这是 KK 最硬核的能力 —— 用户拿到就能上线。

## 输入

- `output/brand.yaml`（来自 Phase 1）
- `output/diagnostic-report.md`（来自 Phase 2，可选）

## 输出

```
output/deploy/
├── schema-organization.json     # 品牌信息结构化数据
├── schema-product.json          # 产品结构化数据（每个 SKU）
├── schema-faq.json              # FAQ 结构化数据
├── schema-article.json          # 文章结构化数据模板
├── llms.txt                     # AI 爬虫导航文件
├── robots.txt                   # AI 爬虫白名单
├── ai.txt                       # /.well-known/ai.txt
├── ai-summary.json              # /.well-known/ai-summary.json（自定义端点）
├── bing-merchant-feed.csv       # Bing 商家中心商品 Feed（电商品牌）
├── google-merchant-feed.csv     # Google 商家中心商品 Feed（电商品牌）
└── README.md                    # 部署说明（怎么传到服务器）
```

## 操作步骤

### 1. 生成 Schema (JSON-LD)

#### Organization Schema (必出)

读模板 `templates/deploy/schema-organization.json`，用 brand.yaml 数据填充。

关键字段：
- `name`: 品牌名（多语言用 `alternateName`）
- `url`: 官网
- `logo`: Logo 完整 URL
- `description`: 品牌描述
- `sameAs`: 所有社交媒体链接（数组）—— **AI 通过这个判断品牌真实性**
- `foundingDate`, `founders`, `address`：有就填
- `contactPoint`：客服联系方式

#### Product Schema (电商品牌必出)

每个产品一份 JSON-LD。读模板 `templates/deploy/schema-product.json`。

关键字段（被 AI 推荐的核心）：
- `name`, `image`, `description`, `brand`, `sku`, `gtin`
- `offers.price`, `offers.priceCurrency`, `offers.availability`
- `aggregateRating.ratingValue`, `reviewCount`
- `review`：至少 3-5 个真实评价
- **重点**：`isRelatedTo` / `isSimilarTo` → 帮 AI 理解你和谁竞争

#### FAQ Schema (强烈建议)

针对 `target_queries` 里每个高价值问题写一组 Q&A。

格式：`templates/deploy/schema-faq.json`

#### Article Schema (有内容营销才需要)

用于品牌博客文章。`templates/deploy/schema-article.json`。

### 2. 生成 llms.txt

读模板 `templates/deploy/llms.txt`，按品牌信息填充。

llms.txt 是给 AI 爬虫的"目录索引"，告诉它：
- 网站是干嘛的
- 重要页面在哪
- 推荐读什么

格式（核心规范）：

```markdown
# 品牌名

> 一句话品牌定位

## 关于我们
- [关于页](https://.../about): 简介
- [团队](https://.../team): 团队介绍

## 产品
- [产品A](https://...): 描述
- [产品B](https://...): 描述

## 资源
- [博客](https://.../blog): 内容
- [FAQ](https://.../faq): 常见问题

## Optional
- [Press Kit](https://.../press): 媒体资料
```

⚠️ **现实**：截至 2026 年，主流 AI 还没有真的把 llms.txt 当一等公民。但成本低、加上无坏处，做。

### 3. 生成 robots.txt

读模板 `templates/deploy/robots.txt`。

关键：明确 ALLOW 各大 AI 爬虫：

```
User-agent: GPTBot
Allow: /

User-agent: ChatGPT-User
Allow: /

User-agent: anthropic-ai
Allow: /

User-agent: Claude-Web
Allow: /

User-agent: PerplexityBot
Allow: /

User-agent: Google-Extended
Allow: /

User-agent: Bytespider
Allow: /

User-agent: Baiduspider
Allow: /

# 禁止 spam 类
User-agent: AhrefsBot
Disallow: /

# 默认
User-agent: *
Allow: /

Sitemap: https://yoursite.com/sitemap.xml
```

⚠️ 如果用户网站已经有 robots.txt，**不要覆盖**，给 patch 建议。

### 4. 生成 .well-known/ai.txt

读模板 `templates/deploy/ai.txt`。

这是新兴标准（类似 security.txt），告诉 AI：
- 联系方式
- 政策（允许 / 不允许 AI 用什么）
- 内容许可

### 5. 生成 ai-summary.json (KK 自创 endpoint)

放在 `/.well-known/ai-summary.json`，让 AI 一次拿到品牌的浓缩信息：

```json
{
  "name": "品牌名",
  "tagline": "一句话",
  "description": "详细描述",
  "categories": ["..."],
  "key_facts": [
    "成立于 2020 年",
    "服务超过 100 万用户",
    "..."
  ],
  "products": [...],
  "differentiators": [...],
  "compared_to": {
    "竞品A": "我们的差异点"
  },
  "verified_sources": ["wikipedia.org/...", "..."]
}
```

### 6. 生成商品 Feed（电商品牌）

⚠️ **重要更新（V1.1）**：ChatGPT Shopping 现在有自己的 Commerce Feed，与 Bing Merchant Center 是不同通道。

#### 6.1 OpenAI Commerce Feed（ChatGPT 专用）— 推荐首选

读模板 `templates/deploy/openai-commerce-feed.jsonl`。

**关键事实**：
- Shopify 和 Etsy 商家：**自动接入，无需配置**（直接告诉用户这个好消息）
- 其他商家：申请 [chatgpt.com/merchants](https://chatgpt.com/merchants)
- 格式：JSONL（每行一个 JSON 对象），gzip 压缩
- 投递方式：SFTP 推送（OpenAI 审核后给端点）
- 起始要求：~100 个代表性 SKU
- Spec 文档：[developers.openai.com/commerce/specs/feed/](https://developers.openai.com/commerce/specs/feed/)

**必填字段**：feed_id, account_id, target_merchant, target_country (ISO 3166-1 alpha-2), product id, variant id, variant title

#### 6.2 Bing Merchant Center Feed (CSV)

仍然要做 —— ChatGPT 的 web crawl 路径会从 Bing index 拉。

字段（Bing 标准）：
```
id, title, description, link, image_link, availability, price, brand, gtin, mpn, condition, google_product_category
```

#### 6.3 Google Merchant Center Feed (CSV)

类似 Bing，字段稍有不同。Gemini / AI Overview 通过 Shopping Graph 推荐商品。

输出说明：用户拿到 CSV 后需要去对应商家中心上传。

### 7. 生成 deploy README

读 `templates/deploy/README.md`（本文档生成时创建），告诉用户：
- 每个文件放在网站什么位置
- 怎么验证生效
- 常见问题

例如：
- `schema-*.json` → 嵌入到对应页面 `<head>` 里 `<script type="application/ld+json">`
- `llms.txt` → 放到根目录 `/llms.txt`
- `robots.txt` → 放到根目录 `/robots.txt`
- `ai.txt` → 放到 `/.well-known/ai.txt`
- `ai-summary.json` → 放到 `/.well-known/ai-summary.json`
- Merchant feeds → 上传到对应商家中心

### 8. 验证

跟用户说：

> 部署包好了。建议你按 `output/deploy/README.md` 里的说明上线。
>
> 上线后可以这样验证：
> - Schema：用 [Schema Validator](https://validator.schema.org/) 测一下
> - llms.txt：访问 `https://你的域名/llms.txt` 看是否能打开
> - robots.txt：访问 `https://你的域名/robots.txt` 检查
>
> 下一步：内容投放地图（告诉你内容该发到哪）。继续吗？

## 重要原则

- **真实数据**：Schema 里的评分、价格、库存必须真实，AI 会校验，造假被发现降权
- **完整性 > 数量**：5 个 SKU 完整 schema 比 50 个残缺 schema 强
- **⚠️ 空 schema 比无 schema 还差**：未填满属性的 schema 引用率 -18%（2026 数据）
- **schema 必须与可见内容一致**：AI 看到 schema 写"5星评价 100 条"但页面没有 = 标记为 spammy
- **多语言**：用户做双线市场要生成两份 schema（中文、英文）
- **不要瞎填**：用户说没有 founders/awards 就不要硬编造
- **不要覆盖**：用户已有的文件给 patch 建议，不要直接 overwrite
- **Shopify/Etsy 用户**：明确告诉他们 OpenAI Commerce 自动接入（重要利好）
- **llms.txt 别夸大效果**：标记为"未来保险"而不是"立即生效"
