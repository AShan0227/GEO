# Shopify MCP 集成 · 安装指南

> 基于 Shopify 官方 AI Toolkit (2026.4.9 发布)
> https://shopify.dev/docs/apps/build/devmcp

---

## 一、为什么 Shopify MCP 是 KK V2 的 P0

1. **官方支持**：Shopify 自己开发的 MCP server，稳定性高
2. **覆盖广**：电商品牌占 KK 用户大头
3. **直通 ChatGPT**：Shopify 商品**自动**接入 ChatGPT Commerce + Perplexity
4. **生态成熟**：社区版（GeLi2001/shopify-mcp）也可选

---

## 二、安装（用户视角）

### 前提
- Node.js 18+
- Claude Code 或 Codex CLI
- Shopify Store + Admin API 访问

### 步骤 1：安装 Shopify Dev MCP

```bash
# 方法 A：官方版
npm install -g @shopify/dev-mcp

# 方法 B：社区版
git clone https://github.com/GeLi2001/shopify-mcp
cd shopify-mcp && npm install
```

### 步骤 2：在 Shopify Admin 创建 API access

```
Shopify Admin
→ Apps
→ App and sales channel settings
→ Develop apps
→ Create custom app
→ 配置 API scopes:
  ✅ read_products
  ✅ write_products  
  ✅ read_metafields
  ✅ write_metafields
  ✅ read_themes
  ✅ write_themes
→ Install app
→ 复制 Admin API access token
```

### 步骤 3：配置 KK 调用 Shopify MCP

在 `~/.claude/settings.json` 添加：

```json
{
  "mcpServers": {
    "shopify": {
      "command": "npx",
      "args": ["@shopify/dev-mcp"],
      "env": {
        "SHOPIFY_STORE_URL": "your-store.myshopify.com",
        "SHOPIFY_ADMIN_API_KEY": "shpat_xxxxxxxxxxxx"
      }
    }
  }
}
```

### 步骤 4：测试连接

```bash
claude
> 跑 KK，连一下我的 Shopify
KK V2 -> [shopify-mcp 调用] -> 显示商品列表 -> 确认连接成功
```

---

## 三、Shopify MCP 提供的能力（KK 可调用）

基于 Shopify Dev MCP（官方），有 7 个工具：

1. `search_dev_docs`：查 Shopify 开发文档
2. `validate_graphql_query`：校验 GraphQL 查询
3. `execute_admin_query`：执行 Admin API 查询
4. `execute_admin_mutation`：执行 Admin API 修改
5. `get_metafield_definitions`：拿 metafield 定义
6. `search_codebase`：搜代码（开发用）
7. `get_extension_docs`：UI 扩展文档

**KK V2 用得上的**：
- 商品列表查询
- 商品 metadata 更新（嵌入 schema、SEO meta）
- 主题 liquid 修改（添加 schema 到 product 页）
- metafield 设置（保存 KK 优化标记）

---

## 四、KK 工作流（V2 集成后）

详见 `workflows.md`。

---

## 五、安全检查清单

每次 KK 调用 Shopify MCP 前必须：

- [ ] 显示即将执行的操作
- [ ] 显示影响的商品/数量
- [ ] 用户确认 [Y/n]
- [ ] 失败时立即停止
- [ ] 备份原数据（如修改 metafield）

KK 永远不会自动：
- ❌ 删除商品 / 商品系列
- ❌ 修改账户设置
- ❌ 修改付款 / 物流配置
- ❌ 修改员工权限
