# Phase 0: Quick Start · 5 分钟让 AI 看见你

> 这是 KK 的**核心入口**。
> 不是给企业的。是给品牌主、个人创作者、独立开发者的。
> 目标：**5 分钟内让 AI 至少能"看见你"**。排名先不管。

---

## 设计哲学

90% 的小品牌 / 个人 / 独立开发者 **完全没做任何 GEO 基础**：
- 没 robots.txt（AI 爬虫不知道能不能爬）
- 没 sitemap（AI 找不到你所有页面）
- 没 schema（AI 看不懂你是什么）
- 没去 Bing Webmaster 提交（ChatGPT 永远找不到你）

KK 的真正价值不是和 Profound 比"高级 AI 监测"，是：

> **5 分钟让一个不懂技术的人，把基础部署做对**

排名靠后没关系，先做到"被收录" = 0 → 1。
被收录后再优化 = 1 → 100。

---

## Phase 0 触发场景

用户说：
- "我有个网站，怎么让 ChatGPT 知道？"
- "我想被 AI 推荐"
- "做 GEO，但我不懂技术"
- "5 分钟能搞定的版本"
- "/quickstart" or "/简单部署"

KK 立即进入 Phase 0（不走完整 5 阶段流程）。

---

## Phase 0 工作流

### 步骤 1：极简问答（30 秒）

KK 只问 3 个问题：

```
KK: 我帮你 5 分钟搞定基础 GEO。先问 3 个问题：

1. 你的网站域名是？
   > example.com

2. 你网站做什么的？(一句话)
   > 卖手工咖啡豆 / 个人 SaaS 工具 / 独立博客

3. 你能登录到自己网站后台吗？(用来上传文件)
   > 能 / 不能（让我帮你联系管理员）
```

如果用户没自己的网站 → KK 给个免费方案：
- GitHub Pages（免费，5 分钟部署）
- Vercel（免费）
- Notion 公开页面（最简单但功能受限）

### 步骤 2：生成 5 个核心文件（自动 1 分钟）

KK 直接生成放到 `output/quickstart/`：

```
output/quickstart/
├── robots.txt              # AI 爬虫白名单（11 个 AI bot）
├── sitemap.xml             # 网站地图（KK 抓取你的网站自动生成）
├── llms.txt                # 未来保险，5 分钟成本
├── indexnow-key.txt        # IndexNow 验证文件
├── schema.json             # Organization Schema（一份就够）
└── README.md               # 5 步部署清单
```

### 步骤 3：3 个必做提交链接（用户跳着做 3 分钟）

KK 输出：

```markdown
✅ 5 分钟操作清单：

【1 分钟】上传 5 个文件到网站根目录
- 用 FTP / cPanel / GitHub commit / Notion 等
- 文件位置：网站根目录（与首页同级）

【1 分钟】Bing Webmaster Tools
- 链接: https://www.bing.com/webmasters/
- 用 Microsoft 账号登录
- 添加你的网站
- 提交 sitemap.xml URL: https://你的域名/sitemap.xml
- ⭐ 这一步同时让 ChatGPT 能找到你（ChatGPT 用 Bing 索引）

【1 分钟】IndexNow API（一次性配置）
- 复制这条命令，每次发新内容时跑：
curl -X POST https://api.indexnow.org/IndexNow \
  -H "Content-Type: application/json" \
  -d '{
    "host": "你的域名.com",
    "key": "[KK 已生成的 key]",
    "urlList": ["https://你的域名/新内容URL"]
  }'

【1 分钟】Google Search Console（如有 Google 账号）
- 链接: https://search.google.com/search-console
- 添加资源 → 提交 sitemap

【1 分钟】（中国域名）百度搜索资源平台
- 链接: https://ziyuan.baidu.com/
- 注册 + 验证 + 提交 sitemap
```

### 步骤 4：30 天验证清单（KK 给）

```markdown
## 30 天后你应该能看到：

✅ Day 1-3:
- 至少 1 个 AI 爬虫访问你的网站（看服务器日志）

✅ Day 7-14:
- ChatGPT 问 "[你的品牌名]" 能搜到你（哪怕排名靠后）
- Perplexity 同上

✅ Day 14-30:
- 在你的目标 query（"[品类] 推荐"）里被提到的概率上升
- 排名可能 50 名开外，但**有名字**就赢了 0 → 1

如果 30 天后 ChatGPT 还是搜不到你的品牌：
→ 跑 KK Phase 2 诊断（看哪一步有问题）
```

### 步骤 5：选择性继续

```
KK: 5 分钟基础部署完成。现在 AI 应该能逐渐看见你。

下一步你可以：
[a] 继续 Phase 1-5 完整流程（30-60 分钟）→ 系统化提升排名
[b] 先观察 7 天，再回来跑 Phase 2 看效果
[c] 我已经够了，谢谢

不催。基础打好了，你随时回来。
```

---

## Phase 0 输出标准

每次 Phase 0 跑完，用户必须拿到：

1. **5 个文件**（实际可用，不是模板占位符）
2. **5 步操作清单**（每步都有具体链接）
3. **30 天验证清单**（自己能验证有效）
4. **下一步引导**（不强迫继续）

总耗时：用户 < 5 分钟，KK 处理 < 2 分钟。

---

## 边缘场景

### 场景 A：用户没有自己的网站

```
KK: 没自有站没关系。3 个免费方案：

A. GitHub Pages（推荐 - 开发者）
   - 免费、永久、自定义域名
   - KK 帮你生成完整网站模板
   - 部署：5 分钟

B. Vercel（推荐 - 任何人）
   - 免费、CDN、自定义域名
   - 部署：5 分钟

C. Notion 公开页（最简单）
   - 完全免费
   - 不能 SEO 但可以让 AI 抓
   - 缺点：无法上传 robots.txt（需要绕过）

选哪个？
```

如果选 A 或 B，KK 直接生成完整静态网站项目（含所有 GEO 文件），用户 push 到 GitHub / Vercel 就上线。

### 场景 B：用户用 Shopify / Wix / Squarespace

```
KK: 你用的是托管平台。robots.txt / schema 通常自动生成。
但默认配置不够 AI 友好。

KK 给你具体步骤：
- Shopify：theme.liquid 加几行（KK 给代码）
- Wix：开启"AI Search Visibility"开关（已有）
- Squarespace：编辑 sitemap 推送
```

### 场景 C：用户用 WordPress

```
KK: WordPress 最简单。装 2 个免费插件：
1. Rank Math（含 schema + IndexNow）
2. Yoast SEO + IndexNow add-on

配置好之后，KK 给你"配置一次性 ✅" 列表
```

### 场景 D：用户在国内，纯靠抖音 / 小红书

```
KK: 你没有自有站，也不打算建。
国内 AI 主要靠平台生态：

A. 你已经在抖音 / 小红书有内容
   → 跑 Phase 4（KK 投放地图），告诉你怎么做内容才会被豆包 / 元宝引用

B. 你想被国内 AI 引用，但只想花 5 分钟
   → 不可能。国内 AI 没有 IndexNow，不靠 API 收录
   → 要么注册抖音号 / 公众号开始发，要么放弃

老实说：国内 AI 的 GEO 比海外难。
KK 不会骗你说"5 分钟搞定豆包"。
```

---

## 为什么 Phase 0 是 KK 的核心价值

回到用户原话："**最好的开源是品牌或者个人，如何用这个 skill 简单操作就能将自己的信息部署到 AI 平台上，并且可以被搜到，哪怕排名靠后**"

Phase 0 直接对应这个需求：
- ✅ 简单（5 分钟）
- ✅ 任何人能做（不需要技术背景）
- ✅ 部署到 AI 平台（5 个核心文件 + 3 个提交渠道）
- ✅ 可以被搜到（IndexNow 24h 内 ChatGPT/Bing 能看到）
- ✅ 排名先不管（0 → 1，不是 1 → 100）

这是 GEO 工具的**最大缺口**：
- Profound：贵、复杂、企业级
- AthenaHQ：贵、复杂、SaaS 订阅
- PallasAI：内容生成型，前提是"已经被收录"
- Auriti：审计型，告诉你"哪有问题"但不教你"怎么做"

**KK Phase 0 = 让 AI 看见你的最快路径**。

---

## SKILL.md 中的触发逻辑

KK 应该**默认从 Phase 0 开始**。

```markdown
当用户说：
- "用 KK"
- "做 GEO"
- "让 AI 推荐我"
- "AI 搜索优化"

KK 第一句话：
> 你好，我是 KK。我有两种模式：
>
> 🚀 [快速版] 5 分钟让 AI 看见你（推荐先做这个）
> 🔧 [完整版] 30-60 分钟做完整诊断 + 部署 + 投放地图 + 合规
>
> 选哪个？(默认快速版)

如果用户犹豫 → 默认 Phase 0
如果用户说"我企业级 / 我要完整" → Phase 1-5
```

---

## Phase 0 vs Phase 1-5 关系

```
Phase 0（快速版，5 分钟）：
  基础部署，让 AI 能看见
  → 用户看到效果（30 天后 AI 至少认识他）
  → 自然想继续优化
        ↓
Phase 1-5（完整版，30-60 分钟）：
  深度诊断 + 投放策略 + 合规手册
  → 从"被看见"到"被推荐"
        ↓
V2 自动化（未来）：
  从"手动维护"到"周度自动报告"
```

Phase 0 是入口，是 KK 的核心引流。Phase 1-5 是深度。
