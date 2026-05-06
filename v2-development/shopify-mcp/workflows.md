# KK + Shopify MCP 工作流

> KK V2 通过 Shopify Dev MCP 自动化电商品牌的 GEO 部署

---

## 工作流 1：商品 Schema 批量嵌入（最高频）

### 用户场景
品牌有 100 个 SKU，要给每个商品页嵌入 Product Schema (JSON-LD)，让 AI 能正确理解商品。

### V1 痛点
- 用户要手动编辑 100 个商品页的 theme.liquid
- 或者一个个用 metafield 添加 schema
- 极其繁琐

### V2 解决方案

```
1. KK Phase 3：生成 product-schema 模板（已有）
2. KK 调用 Shopify MCP:
   for each product in products:
     a. 拉取商品基础信息（name, price, image, description, etc.）
     b. 填充 schema 模板
     c. 写入商品 metafield (namespace: 'kk_geo', key: 'schema_json')
3. KK 修改 theme product.liquid 模板:
   - 添加一行: {{ product.metafields.kk_geo.schema_json }}
   - 这样所有商品页自动渲染 schema
4. KK 校验：
   - curl 一个商品页，看 schema 是否正确嵌入
   - 跑 schema validator
5. KK 报告："已为 N 个商品嵌入 schema，1 个失败（详情：...）"
```

### 实际 GraphQL 调用示例

```graphql
# 1. 拉取商品列表
query {
  products(first: 50) {
    edges {
      node {
        id
        title
        description
        productType
        priceRangeV2 {
          maxVariantPrice {
            amount
            currencyCode
          }
        }
        featuredImage {
          url
        }
        metafields(first: 5, namespace: "kk_geo") {
          edges {
            node {
              key
              value
            }
          }
        }
      }
    }
  }
}

# 2. 写入 metafield
mutation {
  metafieldsSet(metafields: [
    {
      ownerId: "gid://shopify/Product/123456789"
      namespace: "kk_geo"
      key: "schema_json"
      value: "{\"@context\":\"https://schema.org\",\"@type\":\"Product\",...}"
      type: "json"
    }
  ]) {
    metafields {
      id
    }
    userErrors {
      field
      message
    }
  }
}

# 3. 修改 theme template
mutation {
  themeUpdate(
    id: "gid://shopify/OnlineStoreTheme/123"
    files: [
      {
        filename: "templates/product.liquid"
        body: { value: "{{theme}}\n{{ product.metafields.kk_geo.schema_json }}" }
      }
    ]
  ) {
    theme { id }
    userErrors { field message }
  }
}
```

---

## 工作流 2：商品描述 AI 友好优化（按 KK Phase 4）

### 场景
KK 投放地图建议"商品描述要含 FAQ + 数据点"，但商家有 100 个 SKU 不能手动改。

### V2 方案

```
1. KK Phase 4：定义"商品描述优化规范"
   - 含 3-5 个 FAQ
   - 含具体数据点（销量、评分、成立年）
   - 关键词布局
   - 不超 500 字

2. KK 调用 Shopify MCP for each product:
   a. 读现有 description
   b. 用 KK 内容生成模型重写（保留事实，加 FAQ + 数据）
   c. 显示 diff 给用户：
      "商品 A 描述将变化：[diff]"
   d. 用户审核 [Y/n]
   e. 写回 Shopify

3. KK 跟踪指标：
   - 修改后 7 天的 Bing/Google AI 引用变化
   - 修改后 30 天的转化率变化
```

---

## 工作流 3：OpenAI Commerce Feed 生成 + 提交

### 场景
品牌想接入 ChatGPT Commerce（不是通过 Shopify 自动接入，而是自己上 chatgpt.com/merchants）。

### V2 方案

```
1. KK 调用 Shopify MCP 拉所有商品
2. KK 转换成 OpenAI Commerce Feed JSONL 格式（已有模板）
3. KK 压缩 gzip
4. KK 调用 SFTP（用户提供 OpenAI 给的端点）
5. KK 推送
6. KK 验证响应
```

注：这一步需要用户先在 chatgpt.com/merchants 申请通过，得到 SFTP 凭证。

---

## 工作流 4：Bing/Google Merchant Feed 自动同步

```
1. KK 调用 Shopify MCP 拉商品
2. KK 转换格式：
   - bing-merchant-feed.csv
   - google-merchant-feed.csv
3. KK 调用 Bing Webmaster API / Google Merchant Center API 上传
4. KK 监测 feed 状态
5. KK 报告 errors/warnings
```

---

## 工作流 5：周度 GEO 健康检查

```
1. 周一定时：
   a. KK 调用 Shopify MCP 拉商品列表
   b. 抽样 5 个商品页跑 schema validator
   c. 调用 Bing/Google API 拉过去 7 天爬虫日志
   d. KK 调用 browser MCP（V2.2）跑 Phase 2 重诊断
2. KK 输出周报：
   - 部署健康度
   - 爬虫访问频次
   - AI 引用变化
   - 异常预警
```

---

## 工作流 6：合规审计

```
1. KK 调用 Shopify MCP 拉所有商品 description + meta
2. KK 跑合规检查（用 knowledge/compliance-*.md 规则）
3. KK 报告问题：
   - 商品 A 描述含"最优秀"（绝对化用语）
   - 商品 B 缺少 FTC disclosure（如果是赞助商品）
   - 商品 C 评价数据可能造假
4. 用户决定要不要批量修复
```

---

## 实施优先级

P0（V2.0 必做）：
- 工作流 1（schema 批量嵌入）
- 工作流 2（描述优化）

P1（V2.1）：
- 工作流 3（OpenAI Commerce Feed）
- 工作流 4（Bing/Google Merchant）

P2（V2.2）：
- 工作流 5（周度健康检查 - 需 Bing/Google API + browser MCP）
- 工作流 6（合规审计）

---

## 给开发者的实现提示

```javascript
// 简化伪代码
class ShopifyKKWorkflows {
  constructor(shopifyMcp) {
    this.shopify = shopifyMcp;
  }

  async embedProductSchema(productIds) {
    const results = [];
    for (const id of productIds) {
      const product = await this.shopify.getProduct(id);
      const schema = this.kk.generateProductSchema(product);
      const ok = await this.shopify.setMetafield(id, 'kk_geo', 'schema_json', schema);
      results.push({ id, ok });
    }
    return results;
  }

  async optimizeDescription(productId, userConfirm) {
    const product = await this.shopify.getProduct(productId);
    const optimized = this.kk.optimizeDescription(product.description, kk.brandProfile);
    const diff = this.makeDiff(product.description, optimized);
    
    if (await userConfirm(diff)) {
      return await this.shopify.updateProduct(productId, { description: optimized });
    }
    return { skipped: true };
  }
  
  // ... etc
}
```

---

## 测试方法

V2 开发完后，在测试 Shopify store 跑：

```bash
# 1. 验证连接
claude > 连一下我的测试 Shopify
# 期望：列出商品，无 error

# 2. 验证 schema 嵌入
claude > 跑 KK V2 给 5 个商品嵌入 schema
# 期望：5 个 metafield 写入成功

# 3. 验证 schema 渲染
curl https://test-store.myshopify.com/products/test-product
# 期望：HTML 中含 <script type="application/ld+json">

# 4. 验证 schema 正确性
# 把上面的 JSON-LD 拷到 validator.schema.org
# 期望：0 errors
```
