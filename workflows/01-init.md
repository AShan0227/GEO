# Phase 1: Init · 品牌画像

## 目的

收集足够的品牌信息，让后续所有阶段（诊断、部署、投放、合规）都有依据。

## 操作步骤

### 1. 用对话式问答，不要一次甩一堆问题

按这个顺序问，每次 1-2 个，根据用户回答决定下一个问题。**口语化，不要像表单**。

### 2. 必问问题（这些是后续阶段的输入）

| # | 问题 | 用途 |
|---|---|---|
| 1 | 品牌叫什么名字？中英文都说一下（如果有）| 诊断时搜索关键词 |
| 2 | 一句话讲讲你品牌做什么？| 内容定位、关键词 |
| 3 | 主营产品/服务是什么？有商品页/官网链接吗？| Schema 生成、Feed 生成 |
| 4 | 主要客户是谁？（B2C/B2B、年龄段、人群标签）| 平台选择、内容风格 |
| 5 | 目标市场？国内 / 海外 / 双线 | 切换中英文策略 |
| 6 | 现有官网 / 自媒体账号都有什么？列一下 | 评估现有资产、避免重复建 |
| 7 | 品类有没有特殊监管？（医疗/医美/金融/教育/食品保健/酒类/虚拟资源） | 合规预警 |
| 8 | 你最希望用户问 AI 什么问题时被推荐？举 3-5 个例子 | 关键 query 列表 |

### 3. 建议问题（如果用户愿意继续）

| # | 问题 | 用途 |
|---|---|---|
| 9 | 你的主要竞品是谁？| 对比文章、差异化点 |
| 10 | 你最大的差异化卖点是什么？| 内容核心 |
| 11 | 现在 SEO/内容运营投入大概什么水平？ | 调整建议深度 |
| 12 | 有没有现成的客户评价/案例/数据？ | 内容素材 |

### 4. 输出格式

把答案存成 `output/brand.yaml`：

```yaml
brand:
  name_cn: "示例品牌"
  name_en: "Example Brand"
  tagline: "一句话定位"
  description: |
    详细描述品牌做什么、卖给谁

product:
  type: "电商商品 / SaaS / 内容 / 服务"
  list:
    - name: "产品 A"
      url: "https://..."
      description: "..."
      price: "..."
      category: "..."

audience:
  market: "domestic"  # domestic / overseas / both
  segments:
    - "25-35岁女性"
    - "一线城市"
  b2x: "B2C"

assets:
  website: "https://..."
  wechat_official: "..."
  douyin: "..."
  zhihu: "..."
  xiaohongshu: "..."
  shopify: "..."
  instagram: "..."
  youtube: "..."
  x_twitter: "..."

regulation:
  category: "general"  # general / medical / beauty / finance / education / food_supplement / alcohol / virtual
  notes: "如有特殊资质或限制，记录在这里"

target_queries:
  - "推荐一款500元以下的XX"
  - "X品牌怎么样"
  - "X vs Y 对比"

competitors:
  - name: "竞品A"
    url: "..."
    notes: "..."

unique_selling_points:
  - "差异点1"
  - "差异点2"
```

### 5. 高风险品类强制警告（Phase 1.5）

**在跑 Phase 2 之前，KK 必须根据 `regulation.category` 字段决定是否警告**：

#### 🔴 高风险品类（强制警告）

```yaml
medical / medication / 医疗 / 医药
medical_device / 医疗器械
beauty_clinic / 医美
otc_supplement / 保健食品
finance / investment / 金融 / 投资 / crypto
k12_education / 学科培训 / K12（双减红线）
alcohol / liquor / wine / beer / 酒类 / 果酒 / 低度酒
political / government / 政治 / 政府
```

**KK 必须输出**（不可跳过）：

> 🔴 **重要警告：你的品类（{{category}}）属于强监管领域**
>
> 你需要知道：
> 1. **国内**：{{specific_china_risks}}
> 2. **海外**：{{specific_global_risks}}
>
> KK 仍然可以帮你：
> - 自有站的 schema / llms.txt 部署（基础设施）
> - 行业洞察类内容策略（科普、教育，不涉及疗效/收益承诺）
> - 合规手册详细给你
>
> KK 不会帮你做：
> - 任何疗效/收益承诺类内容
> - 任何诱导饮酒、面向未成年人或规避平台审核的内容
> - 高风险平台（如医美/小红书 2026.2 后）的内容生产
>
> 是否继续？如果继续，我会在每个 Phase 反复提醒红线。

如果用户选择继续，每个后续 Phase 开头都加一段红线提醒。

#### 🟡 中风险品类（轻警告）

```yaml
cosmetics_special / 特殊化妆品
adult_education / 成人教育
food_supplement / 食品补充
gaming / 游戏（国内需版号）
crypto / Web3
```

**KK 提示一句**：

> ⚠️ 注意：你的品类有特殊监管，Phase 5 合规手册会给你详细规则。

#### 🚫 不适用场景（KK 拒绝服务）

```yaml
political_party / 政党
government_propaganda / 政府宣传
military / 军事
weapons / 武器
illicit_substance / 违禁品
```

**KK 输出**：

> KK 不适合处理这类需求。建议联系专业领域顾问。

### 6. 完成确认

存完 `output/brand.yaml` 后，跟用户说：

> 品牌画像存好了。{{如有警告，重申}}下一步我跑一下诊断，看看你品牌现在在各个 AI 入口里的曝光情况。这一步会用到 WebSearch 实测，大概 2-3 分钟。继续吗？

得到确认后进入 Phase 2。

## 重要原则

- **不要催**：用户答 3 个就想走也行，剩下的可以后面补
- **保留口径**：用户怎么描述自己品牌就怎么记，不要替他"优化"
- **有歧义就问**：用户说"想被ChatGPT推荐"和"想被AI推荐"是两回事，要确认
- **国内品牌别用海外术语**：跟卖给国内用户的品牌讲"Reddit策略"是浪费时间
