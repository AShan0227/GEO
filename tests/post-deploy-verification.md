# 部署后验证协议（闭环验证）

> 这是 KK 闭环的"后半段"。KK 帮你部署 + 投放 → **本协议帮你验证 AI 是否真的引用你**。

由于实际"被 AI 引用"需要时间（通常 2-12 周），这是一份**用户自助**的验证手册。

---

## 验证时间线

| 时间点 | 验证内容 | 工具 |
|---|---|---|
| **Day 0**（部署完成） | 静态检查所有文件 | `python3 tests/run_tests.py` |
| **Day 1** | 上线后基础设施验证 | Schema validator + curl |
| **Day 7** | 各 AI 爬虫访问日志 | 服务器日志分析 |
| **Day 14** | 首次 AI 引用调查 | 手动测试各 AI |
| **Day 30** | 引用率初步对比 | 跑 KK Phase 2 重诊断 |
| **Day 60** | 调整策略 | 跑 KK Phase 4 重出策略 |
| **Day 90** | 完整 ROI 评估 | 流量分析 + 转化跟踪 |

---

## Day 1：基础设施验证

### 1.1 Schema 校验

每个 schema 嵌入的页面跑一遍：

- [Google Rich Results Test](https://search.google.com/test/rich-results)
- [Schema.org Validator](https://validator.schema.org/)

**通过标准**：
- 0 errors
- 0 warnings（可接受）
- 所有字段被识别

### 1.2 文件可访问性

```bash
# 替换 yoursite.com 为你的域名
DOMAIN="yoursite.com"

curl -I https://$DOMAIN/llms.txt
curl -I https://$DOMAIN/robots.txt
curl -I https://$DOMAIN/.well-known/ai.txt
curl -I https://$DOMAIN/.well-known/ai-summary.json
curl -I https://$DOMAIN/sitemap.xml
```

**通过标准**：每个返回 200 OK + 正确 Content-Type

### 1.3 Sitemap 提交

- [Bing Webmaster Tools](https://www.bing.com/webmasters/) → 提交 sitemap
- [Google Search Console](https://search.google.com/search-console) → 提交 sitemap

---

## Day 7：爬虫访问验证

### 服务器日志分析

```bash
# 看哪些 AI 爬虫访问了你的网站
grep -E "GPTBot|ClaudeBot|Claude-User|Claude-SearchBot|PerplexityBot|Bytespider|Baiduspider|Google-Extended|bingbot" /var/log/nginx/access.log | awk '{print $1, $7, $9, $12}' | head -50
```

**通过标准**：

| AI 爬虫 | 期望频率（Day 1-7） |
|---|---|
| Googlebot | 每天 1+ 次 |
| bingbot | 每天 1+ 次 |
| GPTBot | 每周 1+ 次 |
| ClaudeBot | 每周 1+ 次 |
| PerplexityBot | 每周 1+ 次 |
| Bytespider | 每天 1+ 次（不遵守 robots.txt） |
| Baiduspider | 每天 1+ 次（中文站） |

如果 7 天后某个爬虫零访问：
- 检查 robots.txt 是否误 Disallow
- 检查 IP 是否被防火墙拦截
- 通过 [verify IP](perplexity.com/perplexitybot.json) 确认

### 重点观察 Claude-User 访问

如果你看到 `Claude-User` 请求 → **Claude 正在主动给真实用户推荐你的内容**。这是最强的早期信号。

---

## Day 14：首次 AI 引用调查

### 手动测试清单

打开每个 AI（用品牌目标市场对应的）：

#### 海外
1. **ChatGPT**: 问 5 个 brand.target_queries 中的问题
   - 你品牌出现了吗？第几个？
   - 引用源是哪些？
2. **Perplexity**: 同上
3. **Claude**: 同上（注意 Claude 自发引用率 16%）
4. **Gemini**: 同上 + 看 Google AI Overview
5. **Grok**（如果有 X 战略）：同上

#### 国内
1. **豆包**: 5 个 query
2. **元宝**: 5 个 query
3. **Kimi**: 5 个 query
4. **文心**: 5 个 query
5. **DeepSeek**: 5 个 query

### 记录模板

```markdown
## Day 14 - {{date}} - 首次引用调查

### ChatGPT
| Query | 你品牌出现 | 位置 | 情感 | 引用源 |
|---|---|---|---|---|
| Q1 | Yes/No | 第几 | 正/中/负 | 网址 |
| Q2 | ... | ... | ... | ... |

[每个 AI 一份]
```

把结果给 KK 看，让 KK 重新出 Phase 2 报告。

---

## Day 30：跑重诊断

```bash
cd /Users/sylvan/GEO  # 或者你的 KK 安装目录
claude
> 跑 KK 重新诊断我品牌
```

KK 会：
- 拉一遍最新数据
- 对比 Day 0 报告（你应保留 Day 0 的 `output/` 备份）
- 输出"哪个 AI 入口分数提升 / 持平 / 下降"

### 通过标准

- 至少 1 个 AI 入口分数提升 ≥ 10 分
- 总体不应有任何入口下降 ≥ 10 分（如果有，说明做了反作用的事）

---

## Day 60：策略调整

如果 Day 30 数据显示某些方向有效、某些无效：

```
> 根据 Day 30 数据，调整我的 KK strategy
```

KK 会：
- 重新出 Phase 4 投放地图
- 把无效平台优先级降低
- 把有效平台加倍投入

---

## Day 90：完整 ROI 评估

### 量化指标

| 指标 | Day 0 基线 | Day 90 现在 | 变化 |
|---|---|---|---|
| AI 直接推荐率（实测） | x% | y% | +Z% |
| 自有站流量来源分析（看 referer） | - | - | - |
| 品牌词搜索量 | x | y | +Z% |
| 品牌词 AI 提及频率 | x/月 | y/月 | +Z% |
| 直接转化数（标注 utm_source=ai 的） | x | y | +Z% |

### 工具

- 自有站：Google Analytics / 百度统计
- 品牌词：Google Trends / 百度指数 / 微信指数
- AI 引用监测：Profound / OtterlyAI（付费），或继续用 KK 手动诊断

---

## 验证失败（AI 还是不引用我）的故障排查

### 情况 1：完全没引用

可能原因：
- 内容资产不足 → 回 Phase 4 起点判断 A
- 部署有误 → 跑 `python3 tests/run_tests.py`
- 时间不够 → 等到 60-90 天再判断
- 行业竞品太强 → 调整 query 策略，不要打"推荐 X 类目"，打"推荐 X 类目给 Y 人群"

### 情况 2：被 AI 引用但是负面

可能原因：
- 早期负面评价被 AI 抓到
- 某竞品在某平台主动黑你

应对：
- 不要批量删评（公关灾难）
- 主动产出正面优质内容覆盖
- 严重情况：法务介入（明显诽谤）

### 情况 3：被 AI 引用但是错误信息

例如 ChatGPT 说你"成立于 2015"实际 2018。

应对：
- 更新 schema 和 ai-summary.json
- 主流媒体报道纠正
- Wikipedia 更新（如有）
- 时间会自然修正

---

## 给 KK 的反馈

每个验证周期发现的问题，跟 KK 说：

```
> KK 我跑了 Day 30 验证，发现 [具体问题]
> 帮我分析原因 + 给调整方案
```

KK 应该：
- 复盘历史输出（output/ 目录）
- 结合最新诊断
- 给出具体调整 SOP

---

## 重要：KK 不能保证什么

KK 是**显著提升**你被 AI 引用的概率，但不能保证：

- 100% 被某个 query 推荐（AI 有自己判断）
- 立即生效（典型周期 30-90 天）
- 排名第一（AI 推荐通常 3-5 个，你是其中之一就赢了）
- 永久领先（竞品也在做 GEO，需要持续）

**核心心智**：GEO 是马拉松不是冲刺。
