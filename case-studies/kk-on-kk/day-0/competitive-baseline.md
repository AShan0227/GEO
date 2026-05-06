# 竞品 Day 0 基线（用作 30 天对照组）

> 这是对照实验的核心。30 天后用同样的 query 跑，看 KK 提升 vs 竞品维持。

测试日期：2026-04-28
测试方法：WebSearch 同期诊断

---

## 对照组项目

我们追踪以下"非 KK 用户"的 GEO 开源项目：

### 海外
1. **Auriti-Labs/geo-optimizer-skill** —— 当前最强
2. **aaron-he-zhu/seo-geo-claude-skills** —— 多 skill 套装
3. **zubair-trabzada/geo-seo-claude** —— 新起 PDF 报告
4. **AI2HU/gego** —— 跟踪器
5. **cxcscmu/AutoGEO** —— 学术派
6. **GetCito** —— SaaS 全栈

### 国内
7. **SheepGeo** —— 国内 SaaS 主导

---

## 对照组 Day 0 出现频次

### Query: "open source GEO tool github"
| 项目 | 是否被 AI 引用 | 排名 |
|---|---|---|
| Auriti-Labs | ✅ | 5 |
| AutoGEO | ✅ | 4 |
| Gego | ✅ | 3 |
| GetCito | ✅ | 9 |
| GEO (Princeton) | ✅ | 8 |
| aaron-he-zhu | ❌ | - |
| zubair-trabzada | ❌ | - |
| **KK** | ❌ | - |

### Query: "Claude Code GEO skill"
| 项目 | 是否被 AI 引用 | 排名 |
|---|---|---|
| zubair-trabzada/geo-seo-claude | ✅ | 1 |
| aaron-he-zhu/seo-geo-claude-skills | ✅ | 5 |
| AgriciDaniel/claude-seo | ✅ | 7 |
| Auriti-Labs | ✅ | 4 |
| **KK** | ❌ | - |

### Query: "best open source AI visibility tool"
| 项目 | 是否被 AI 引用 | 排名 |
|---|---|---|
| GetCito | ✅ | 2 |
| OpenLens | ✅ | 3 |
| Auriti-Labs | ✅ | 间接（GEO topic page） |
| **KK** | ❌ | - |

### Query: "开源 GEO 工具 中文"
| 项目 | 是否被 AI 引用 | 排名 |
|---|---|---|
| SheepGeo | ✅ | 1（国内市场主导） |
| Semrush（海外） | ✅ | 2 |
| Auriti-Labs | ❌ | - |
| **KK** | ❌ | - |

---

## 30 天对照实验设计

### 假设
H1：用 KK 给 KK 自己做 GEO，30 天后 KK 在以上 query 中的提及率 > 0%
H2：未做 GEO 的对照项目（保持现状），30 天后排名相对稳定（±20% 内）
H3：如果 KK 提及率提升 + 对照组稳定 = KK 方法论有效

### 测量频率
- Day 7：手动跑同样 query，记录变化
- Day 14：同上
- Day 30：完整对照报告
- Day 60、90：里程碑对照

### 控制变量
- 同样的 query 列表（不动）
- 同样的 AI 工具（ChatGPT/Perplexity/Claude/豆包/元宝/Kimi）
- 同样的搜索方式（WebSearch）
- 同一时间段（避免 AI 索引时差）

### 干扰因素（提前承认）
- 各竞品也可能在做自己的推广 → 排名可能浮动
- AI 模型版本可能更新 → 引用偏好会变
- 季节性 query 趋势变化

为什么仍然有意义：**相对变化** > 绝对变化。如果 KK 从 0 升到 N，对照组没怎么动，相对效应就成立。

---

## 对照组项目监测脚本（V1.1 新增）

```bash
# 这个脚本可以每周跑一次，自动追踪对照组数据
# 位置：tests/competitive-monitor.py（待开发，V1.2）

QUERIES=(
    "open source GEO tool github"
    "Claude Code GEO skill"
    "best open source AI visibility tool"
    "开源 GEO 工具 中文"
    "free generative engine optimization tool"
)

PROJECTS=(
    "Auriti-Labs/geo-optimizer-skill"
    "aaron-he-zhu/seo-geo-claude-skills"
    "zubair-trabzada/geo-seo-claude"
    "AI2HU/gego"
    "cxcscmu/AutoGEO"
    "GetCito"
    "SheepGeo"
    "KK"
)

# Pseudo-code: for each query × project, record:
# - 是否被引用
# - 引用位置
# - 引用片段（snippet）
```

---

## 给读者的呼吁

如果你也在做 GEO 工具开源项目（即使是上述对照组的维护者），欢迎参与对照实验：

- 提交你项目的"30 天 baseline" 到 `case-studies/competitive-data/`
- 我们集中追踪整个赛道的 AI 引用变化
- 数据公开，对所有人有用

这不是零和博弈。整个 GEO 开源赛道做大，对每个项目都好。

---

## 对照基线的诚实声明

✅ 我们承认：
- Auriti-Labs 当前数据更好（这是事实）
- 我们后发，需要追赶
- 30 天后如果 KK 仍 0% → 我们方法论有问题，公开承认

❌ 我们不会：
- 故意低估对照组数据（数据可被任何人复现）
- 删除不利于 KK 的对照项
- 通过黑帽手段攻击对照组

诚实数据 > 漂亮数据。
