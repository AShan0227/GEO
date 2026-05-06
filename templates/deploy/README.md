# 部署说明 / Deployment Guide

> KK 给你的部署文件包。按以下步骤上线。

## 文件清单

```
deploy/
├── schema-organization.json       ← 嵌入网站根页面
├── schema-product.json            ← 嵌入每个商品页
├── schema-faq.json                ← 嵌入 FAQ 页
├── schema-article.json            ← 嵌入文章模板
├── llms.txt                       ← 上传到根目录
├── robots.txt                     ← 上传到根目录（注意合并已有）
├── ai.txt                         ← 上传到 /.well-known/
├── ai-summary.json                ← 上传到 /.well-known/
├── openai-commerce-feed.jsonl     ← 申请后通过 SFTP 推送给 OpenAI
├── bing-merchant-feed.csv         ← 上传到 Bing Merchant Center
└── google-merchant-feed.csv       ← 上传到 Google Merchant Center
```

⚠️ **Shopify / Etsy 商家特别提示**：
你们的商品**自动接入** OpenAI Commerce（ChatGPT Shopping），不需要单独申请！
但仍建议生成 Bing 和 Google Merchant Feed 作为补充通道。

---

## 一、Schema 嵌入

### Organization Schema (主页)

把 `schema-organization.json` 的内容（去掉 `_kk_instructions` 字段）放在主页的 `<head>` 里：

```html
<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@type": "Organization",
  ...
}
</script>
```

### Product Schema (每个商品页)

每个商品一份 schema，对应嵌入。WordPress / Shopify / 自建站均可。

### FAQ Schema (FAQ 页)

放在 FAQ 页面的 `<head>`。

### Article Schema (博客文章)

模板复制到博客文章模板里，每篇文章自动填充。

### 验证

- [Schema.org Validator](https://validator.schema.org/)
- [Google Rich Results Test](https://search.google.com/test/rich-results)

---

## 二、llms.txt

直接上传到网站根目录：

```
https://your-site.com/llms.txt
```

验证：浏览器直接访问该 URL 应能看到内容。

---

## 三、robots.txt

⚠️ **重要**：如果你网站已有 `robots.txt`，**不要直接覆盖**。手动合并：

1. 打开你现有的 `robots.txt`
2. 把 KK 生成的 AI 爬虫部分追加进去
3. 保留原有的 Disallow 规则

最终文件位于：
```
https://your-site.com/robots.txt
```

验证：浏览器访问应能看到内容。

---

## 四、.well-known/ 文件

许多服务器默认不开放 `/.well-known/` 路径。需要确保以下两个文件可被访问：

```
https://your-site.com/.well-known/ai.txt
https://your-site.com/.well-known/ai-summary.json
```

### Nginx 配置示例

```nginx
location /.well-known/ {
    root /var/www/html;
    try_files $uri =404;
    
    # 设置正确的 MIME types
    location ~ \.json$ {
        default_type application/json;
    }
    location ~ \.txt$ {
        default_type text/plain;
    }
}
```

### Apache .htaccess

```apache
<Directory "/.well-known">
    Allow from all
    Require all granted
</Directory>
```

---

## 五、OpenAI Commerce Feed（ChatGPT 专用）

### 重要前提

**Shopify 和 Etsy 商家**：你的商品已经自动接入 OpenAI Commerce，跳过这一步即可。

**其他商家**：

### 步骤

1. 访问 [chatgpt.com/merchants](https://chatgpt.com/merchants)
2. 提交申请（OpenAI 滚动审核）
3. 审核通过后 OpenAI 给你 **SFTP 端点 + 凭证**
4. 把 `openai-commerce-feed.jsonl` 用 gzip 压缩后通过 SFTP 推送
5. 起始建议：~100 个代表性商品

### 格式说明

OpenAI 接受：JSONL / CSV / TSV / Parquet（gzip 或 zstd 压缩）

完整 spec：[developers.openai.com/commerce/specs/feed/](https://developers.openai.com/commerce/specs/feed/)

### ⚠️ 注意

- 这是与 Bing Merchant Center **不同的通道**（V1 文档曾混淆）
- ChatGPT Shopping 优先级：OpenAI Commerce Feed > Bing Merchant Center > Web crawl
- 数据要真实，AI 会校验

---

## 六、Bing Merchant Center Feed

### 步骤

1. 访问 [Bing Merchant Center](https://about.ads.microsoft.com/en/solutions/merchant-center)
2. 注册 / 登录
3. 创建 Store
4. 上传 `bing-merchant-feed.csv`
5. 等待审核（通常 24h）

### ⚠️ 注意

- 即使你有 OpenAI Commerce Feed，仍建议做 Bing Merchant Center
- ChatGPT 的 web crawl 路径会从 Bing index 拉
- 数据要真实（价格、库存、图片有效）

---

## 七、Google Merchant Center Feed

### 步骤

1. 访问 [Google Merchant Center](https://merchants.google.com/)
2. 注册 / 验证网站所有权
3. 创建商品 Feed
4. 上传 `google-merchant-feed.csv`
5. 解决 Diagnostics 警告
6. 等待审核

### ⚠️ 注意

- Google AI Overview / Gemini 通过 Shopping Graph 推荐商品
- 需要保持 Feed 实时更新（每日）
- 库存/价格不准 = 直接停用

---

## 八、验证全套部署

### 30 分钟检查清单

```bash
# Schema
curl https://your-site.com/ | grep "application/ld+json"

# llms.txt
curl https://your-site.com/llms.txt

# robots.txt
curl https://your-site.com/robots.txt

# .well-known
curl https://your-site.com/.well-known/ai.txt
curl https://your-site.com/.well-known/ai-summary.json

# Sitemap
curl https://your-site.com/sitemap.xml
```

每个都应返回 200 状态码 + 正确内容。

### 24 小时后检查

- [Google Search Console](https://search.google.com/search-console) - 提交 sitemap
- [Bing Webmaster Tools](https://www.bing.com/webmasters/) - 提交 sitemap
- 监控 robots.txt 是否被各 AI 爬虫访问（看服务器日志的 user-agent）

### 7 天后检查

- 在 ChatGPT 问关于品牌的问题，看引用是否更新
- 在 Perplexity 同上
- 如果是电商，问"推荐 [品类]" 看品牌是否被推荐

---

## 常见问题

### Q1: Schema 改了多久生效？
- Google: 几小时到几天
- Bing: 一周左右
- AI 引用：1-4 周

### Q2: llms.txt 真有用吗？
- 当前主流 AI 没把 llms.txt 当一等公民
- 但成本极低（几分钟），且未来标准化趋势明确
- 建议做

### Q3: 部署完为什么 AI 还不推荐我？
- 部署是基础，不是充分条件
- 还需要 Phase 4 的内容投放
- 给 30-60 天时间

### Q4: Schema 数据要真实吗？
- 必须真实
- AI 会校验（评分、价格、库存）
- 造假被识别后降权

---

## 出问题怎么办

跑回 KK：

```
> /kk debug deploy
```

或者把错误信息描述给 KK，让它帮你定位问题。
