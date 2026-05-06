# Phase 2: Diagnose · 曝光诊断

## 目的

实测品牌在各 AI 入口的曝光现状，给出"现在被推荐了吗、谁被推荐了、差距在哪"。

## 输入

- `output/brand.yaml`（来自 Phase 1）

## 操作步骤

### 1. 准备测试 query

从 `brand.yaml` 的 `target_queries` 里取，不够的话基于品类自动补：

**电商品牌测试模板**：
- "推荐 [品类] 推荐"
- "[品类] 哪个牌子好"
- "best [category] under [价格]"
- "[品牌名] 怎么样"
- "[品牌名] vs [竞品]"

**SaaS/工具测试模板**：
- "[场景] 用什么工具好"
- "best [tool category] for [use case]"
- "[品牌] alternatives"

**内容/服务测试模板**：
- "[领域] 有哪些 [人/机构] 值得关注"
- "[问题] 怎么解决"

### 2. 实测各 AI 入口

#### 国内（如果用户目标市场含国内）

可以直接用 WebSearch 模拟搜索结果（因为国内 AI 大多是从这些数据源喂的）：

| AI | 检测方法 | WebSearch 替代 |
|---|---|---|
| 豆包 | 抖音 + 今日头条 | `site:douyin.com OR site:toutiao.com [query]` |
| 元宝 | 微信公众号 + 视频号 | `site:mp.weixin.qq.com [query]` |
| Kimi | 知乎 + 通用 web | `site:zhihu.com [query]` |
| 文心 | 百家号 + 百度百科 | `site:baijiahao.baidu.com OR site:baike.baidu.com [query]` |
| DeepSeek | 通用 web（百度内核） | 普通搜索 |
| 通义 | 通用 web + 阿里生态 | 普通搜索 |

**也告诉用户**：最准的方法是他自己打开各 AI APP 实测，把截图贴回来给 KK 分析。提供一份手动测试清单。

#### 海外

| AI | 检测方法 |
|---|---|
| ChatGPT | 用 WebSearch 搜 Wikipedia + 主流媒体 |
| Perplexity | 用 WebSearch 搜 `site:reddit.com` + `site:youtube.com` |
| Claude | 类似 ChatGPT，看媒体覆盖 |
| Gemini | 看 Google 排名 + Shopping Graph |
| Grok | `site:x.com [品牌]` |

### 3. 分析每个 query 的结果

对每个 query 的搜索结果，问自己：

1. **品牌出现了吗？** Yes/No/Sometimes
2. **第几个被提到？** 1st / 2-5 / 6+ / 没出现
3. **是被推荐还是被吐槽？** Positive / Neutral / Negative
4. **引用源是哪些？** 列出 top 3 引用源
5. **竞品出现了吗？** 哪些竞品频繁出现

### 4. 计算曝光分数（每个 AI 入口）

简单 0-100 分制：

```
基础分 = 品牌出现率 × 50
位置分 = (1 / 平均位置) × 30
情感分 = 正面占比 × 20
```

例如：5 个 query 中 3 个出现品牌、平均位置 3、全部正面：
`(3/5)*50 + (1/3)*30 + 1.0*20 = 30 + 10 + 20 = 60 分`

### 5. 生成诊断报告

按 `templates/reports/diagnostic-report.md` 模板生成 `output/diagnostic-report.md`。

报告必须包含：

1. **现状概览表**（每个 AI 入口一行：分数、出现率、平均位置、情感）
2. **优先级建议**（哪个入口投入产出比最高）
3. **竞品分析**（谁占了你想要的位置）
4. **数据来源说明**（实测了什么、推测了什么 —— 不要伪造）
5. **下一步动作**（直接关联 Phase 3-5）

### 6. 完成确认

> 诊断报告好了，存在 `output/diagnostic-report.md`。
>
> 关键发现（举 1-2 个最重要的）。
>
> 下一步我帮你生成自有站的 AI 部署文件（Schema、llms.txt 等）。这部分都能直接用，跑完你下载就能上线。继续吗？

## 重要原则

- **诚实**：实测就是实测，推测就标推测，不要造数据
- **可验证**：报告里贴搜索 query 和结果链接，让用户能复现
- **行动导向**：每个发现都要对应一个"那要怎么办"
- **别吓唬人**：现状差也不要写得像世界末日，告诉他可优化空间
