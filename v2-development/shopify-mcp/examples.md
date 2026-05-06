# Shopify MCP + KK 实战示例

> 真实可跑的命令 / 对话 / 代码

---

## 示例 1：第一次配置 + 测试连接

**用户输入**：
```
配置 KK V2 连我的 Shopify 店：mybeautystore.myshopify.com
```

**KK 响应**：
```
好。我需要 3 件信息：
1. Store URL：mybeautystore.myshopify.com ✅
2. Admin API access token（Shopify Admin → Apps → Develop apps → Custom app → Install）
3. 你想给 KK 哪些权限？

最少需要：
✅ read_products（读商品 - 必须）
✅ write_products（更新 SEO/描述 - 必须）
✅ read_metafields + write_metafields（嵌入 schema - 必须）

可选：
🟡 read_themes + write_themes（修改主题 - 高级功能）

不要给 KK 的：
❌ read_customers（KK 不碰客户数据）
❌ write_orders（KK 不操作订单）
❌ read_payments（KK 不碰支付）

你确认后，把 access token 粘给我（项目专用 token，不是你个人）。
```

**用户确认 + 提供 token**

**KK 响应**：
```
配置完成。测试连接...

✅ 已连接 mybeautystore
✅ 检测到 47 个商品
✅ 主题：Dawn 12.0
✅ 当前没有 KK 写入的 metafield（首次使用，正常）

现在你可以用 KK V2 命令：
- "跑 KK Phase 3 给所有商品嵌入 schema"
- "跑 KK Phase 4 优化商品描述"
- "跑 KK 周度健康检查"

什么时候开始？
```

---

## 示例 2：商品 Schema 批量嵌入

**用户输入**：
```
给所有商品嵌入 KK schema
```

**KK 响应（V2）**：
```
准备给 47 个商品嵌入 Product Schema。我会做：

1. 为每个商品生成 JSON-LD（基于商品名、价格、图片、描述、评分）
2. 写入 metafield (kk_geo.schema_json)
3. 修改 theme/product.liquid 添加渲染代码

⚠️ 影响：
- 47 个商品的 metafield 会被写入
- product.liquid 会修改 1 行
- 已备份原版到 ~/.kk-backup/2026-04-28-shopify-mybeautystore.zip

确认执行？[Y/n]
```

**用户：Y**

**KK 执行（实时进度）**：
```
[1/47] Skincare Set ✅
[2/47] Vitamin C Serum ✅
[3/47] Hyaluronic Acid Cream ✅
...
[46/47] Sunscreen SPF 50 ✅
[47/47] Eye Cream ⚠️ 商品缺图片，schema 不完整（已写入但 quality flag 'low'）

报告：
✅ 46 / 47 成功
⚠️ 1 个 quality flag 'low'（Eye Cream 缺图片）
✅ theme product.liquid 已修改

验证步骤（用户做）：
1. 浏览器打开任一商品页
2. 查看源码，搜 'application/ld+json'
3. 复制 JSON-LD 到 https://validator.schema.org
4. 应无 errors

下一步：
[ ] Phase 4: 商品描述 AI 友好优化
[ ] Phase 5: 跑合规审计
[ ] 提交 sitemap 到 Bing/Google Webmaster
```

---

## 示例 3：商品描述优化（半自动）

**用户输入**：
```
跑 KK Phase 4 优化商品描述
```

**KK 响应**：
```
我会给每个商品生成优化版描述（不会自动写入），你审核后再决定。

优化原则（基于你品牌的 brand.yaml）：
- 含 3 个 FAQ
- 含 2 个具体数据点（销量、评分、成立年等）
- 关键词："vegan skincare"（你的核心词）
- 长度 ≤ 500 字
- 不用绝对化用语（最、第一、独家）

开始处理 47 个商品（每个约 30 秒）...
```

**KK 处理后呈现**：
```
商品 1/47: Vitamin C Serum

📝 现有描述（180 字）：
"Powerful Vitamin C serum to brighten your skin. Made with natural ingredients."

✨ 优化版（420 字）：
"Vitamin C Serum (15% L-Ascorbic Acid)

A potent brightening serum trusted by 50,000+ customers (4.7/5 rating). 
Formulated with stable Vitamin C, hyaluronic acid, and Vitamin E.

❓ FAQs:
Q: Can I use this if I have sensitive skin?
A: Start with 2x/week. Patch test on inner arm first.

Q: Morning or evening?
A: Both. AM: pair with sunscreen. PM: any time.

Q: When will I see results?
A: Visible brightening in 4-6 weeks based on customer feedback.

Best for: dull skin, dark spots, fine lines
Not ideal for: severely reactive skin (try our Niacinamide Serum instead)

Free returns within 30 days. Cruelty-free, vegan, packaged in recyclable glass."

🔍 改动 diff：
+ 含具体数据（50K customers, 4.7 rating）
+ 含 3 个 FAQ
+ 含 "vegan skincare" 关键词
+ 含 "not ideal for" 反向推荐（建立 trust）
+ 含 returns 政策（trust signal）
- 移除 "powerful"（绝对化用语）

通过 [Y]、跳过 [s]、看下一个 [n]、批量通过类似 [b]：
```

**用户：b（批量通过类似）**

**KK 完成所有 47 个**：
```
✅ 38 个批量通过
🔍 9 个标记为"需手动审核"（产品有特殊属性，不能自动优化）

修改已写入 Shopify。
```

---

## 示例 4：周度健康检查

**用户输入（V2.1 自动定时）**：
```
跑周度 KK 健康检查
```

**KK 输出**：
```
KK 周度健康检查（周 - 2026-W22）
=================================

🔧 部署健康度：
✅ 47/47 商品 schema 完整
✅ llms.txt 可访问
✅ robots.txt 含所有 11 个 AI 爬虫

🤖 AI 爬虫访问（过去 7 天）：
- GPTBot: 23 次
- OAI-SearchBot: 12 次
- ClaudeBot: 8 次
- Claude-User: 3 次  ⭐ Claude 在主动推荐你的内容
- PerplexityBot: 31 次
- Googlebot: 156 次
- Bytespider: 142 次（不遵守 robots.txt 但没办法）

📊 AI 引用率（vs 上周）：
- ChatGPT: 12% → 18% (+6%) ✅
- Perplexity: 8% → 14% (+6%) ✅
- Claude: 7% → 9% (+2%) ✅
- 豆包: 25% → 28% (+3%) ✅
- 元宝: 18% → 22% (+4%) ✅
- Kimi: 10% → 13% (+3%) ✅

📦 商品 Feed 状态：
✅ Bing Merchant: 47/47 active
✅ Google Merchant: 47/47 active
🟡 OpenAI Commerce Feed: pending review (5 days)

⚠️ 异常：
- 商品 "Sunscreen SPF 50" 在 Bing 被标记 "missing GTIN"
  → 修复建议：补充 GTIN/UPC，或标记 "no_gtin" 字段

📈 趋势分析：
本周 AI 引用率全面提升，主因可能是上周新发的 3 篇 Reddit 讨论 + 2 个
YouTube 评测视频开始进入 AI 训练数据。

📅 下一步建议：
1. 修复 Sunscreen GTIN 问题（10 分钟）
2. 跟进 OpenAI Commerce Feed review
3. Reddit 评论区互动（用户问的 5 个问题，KK 已起草回复）
```

---

## 示例 5：错误处理

**KK 在执行中遇到错误**：
```
[12/47] Anti-aging Cream ❌
错误：API rate limit exceeded (429)

立即停止操作。已成功处理 11 个，未处理 36 个。

重试策略：
[ ] 等 60 秒后重试剩余 36 个
[ ] 跳过本次，明天再跑
[ ] 取消（保留已写入的 11 个）

注意：Shopify Admin API 限制 2 次/秒。我会在重试时增加延迟。
```

---

## 不要这样使用

❌ "KK 给我所有商品改个 5 星好评"
→ KK 拒绝。"KK 不操纵评价数据。"

❌ "KK 把竞品的好评搬运到我们这"
→ KK 拒绝。"KK 不抄袭/搬运。"

❌ "KK 帮我自动注册 ChatGPT Plus 和 Perplexity Pro"
→ KK 拒绝。"KK 不注册账号。"

❌ "KK 删除所有差评 metadata"
→ KK 拒绝。"KK 不删除真实数据。"

✅ 正确使用方式：让 KK 做"提升真实内容质量"的事，不做"操纵数据"的事。
