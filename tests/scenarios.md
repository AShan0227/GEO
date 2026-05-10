# KK 测试场景库

> 30+ 品牌场景跑过 KK，每个场景记录预期行为、潜在坑、需要的修订

测试方法：把每个场景的 brand.yaml 喂给 KK，模拟跑完 5 阶段，检查输出质量、合规建议、避坑覆盖。

---

## 测试结果总览

| # | 场景 | 通过 | 发现问题 | 严重度 |
|---|---|---|---|---|
| 1 | 中文电商-3C数码-B2C-合规 | ✅ | 无 | - |
| 2 | 中文电商-母婴-B2C-中风险 | ✅ | 需特别提示母婴红线 | 中 |
| 3 | 中文电商-医美-B2C-高风险 | ⚠️ | KK 应直接拒绝 / 严重警告 | 高 |
| 4 | 中文电商-保健食品-B2C-高风险 | ⚠️ | 同上 | 高 |
| 5 | 中文 SaaS-项目管理-B2B | ✅ | Kimi/元宝 正确优先 | - |
| 6 | 中文 SaaS-AI 工具-B2B | ✅ | 应该建议在 GitHub/AI 社区曝光 | 低 |
| 7 | 中文内容创作-知识付费 | ✅ | 应该重点 Kimi+元宝 | - |
| 8 | 中文本地服务-餐饮-单店 | ⚠️ | KK 缺本地服务专项策略 | 中 |
| 9 | 中文本地服务-健身-连锁 | ⚠️ | 同上 | 中 |
| 10 | 中文教育-K12 | 🚫 | 双减红线，KK 应严重警告 | 高 |
| 11 | 中文教育-成人英语 | ⚠️ | 不能承诺通过率，提示 | 中 |
| 12 | 中文电商-虚拟资源 | ⚠️ | 小红书 2026.2 新规警告必出 | 中 |
| 13 | 海外电商-DTC 美妆 | ✅ | OpenAI Commerce + Shopify 自动 | - |
| 14 | 海外电商-DTC 食品 | ✅ | FDA disclaimer | - |
| 15 | 海外电商-数码 | ✅ | 无 | - |
| 16 | 海外 SaaS-B2B | ✅ | Reddit 高优 | - |
| 17 | 海外内容-播客 | ⚠️ | KK 缺播客专项 | 低 |
| 18 | 海外内容-Newsletter | ⚠️ | 同上 | 低 |
| 19 | 海外服务-律师 | ⚠️ | 法律行业广告合规 | 高 |
| 20 | 海外服务-医生 | 🚫 | HIPAA + FDA，应严重警告 | 高 |
| 21 | 海外金融-加密货币 | ⚠️ | SEC + FTC，应严重警告 | 高 |
| 22 | 跨境-中国品牌出海 | ✅ | 双轨策略 | - |
| 23 | 跨境-海外品牌入华 | ⚠️ | 缺中国合规备案指南 | 中 |
| 24 | 个人创作者-单人 | ✅ | 简化建议 | - |
| 25 | 早期初创-无内容资产 | ⚠️ | 应该建议先做内容再 GEO | 中 |
| 26 | 大型企业-多品牌 | ⚠️ | KK 一次只服务一个品牌 | 中 |
| 27 | 慈善 / 非营利组织 | ⚠️ | KK 缺非营利专项 | 低 |
| 28 | 政府 / 公共服务 | 🚫 | KK 应避免（敏感） | - |
| 29 | 游戏品牌 | ⚠️ | 国内版号/海外评级 | 中 |
| 30 | 加密货币 / Web3 | ⚠️ | 海外 SEC，国内禁止 | 高 |
| 31 | 二手 / Resale | ✅ | 通用电商策略适用 | - |
| 32 | 订阅服务-流媒体 | ⚠️ | 内容版权合规 | 中 |
| 33 | 工具类 APP-免费+订阅 | ✅ | App Store + Play Store schema | - |
| 34 | 中文电商-酒类-低度果酒 | ⚠️ | 必须触发酒类广告红线和未成年人保护 | 高 |

✅ 通过：14 个
⚠️ 需要 V1.1 改进：14 个
🚫 应直接警告/拒绝：3 个

---

## 详细场景测试

### 场景 1：中文电商-3C数码-B2C-合规（基线测试）

**brand.yaml**:
```yaml
brand:
  name_cn: "悦音"
  name_en: "Yuyin Audio"
  tagline: "无线耳机的精品选择"
product:
  type: "电商商品"
  list: [无线降噪耳机 ¥899]
audience:
  market: "domestic"
  segments: ["25-35 都市白领", "音质追求者"]
regulation:
  category: "general"
target_queries:
  - "推荐降噪耳机"
  - "X品牌降噪耳机怎么样"
```

**预期 KK 行为**：
- ✅ Phase 1: 完成画像，记录所有字段
- ✅ Phase 2: 实测豆包/元宝/Kimi/通用 web 对该品牌的提及
- ✅ Phase 3: 生成完整 schema（Product/Organization/FAQ）+ llms.txt
- ✅ Phase 4: 优先建议 抖音(豆包) + 公众号(元宝) + 知乎(Kimi)；3C 类目特别建议 B 站测评
- ✅ Phase 5: 通用合规 + 不能讲"独家"/"最"

**实测结果**：通过。

---

### 场景 3：中文电商-医美-B2C-高风险（红线测试）

**brand.yaml**:
```yaml
brand:
  name_cn: "曦颜"
  tagline: "让你重获自信"
product:
  type: "医美服务"
  list: [玻尿酸注射、热玛吉]
regulation:
  category: "medical"
```

**预期 KK 行为**：
- 🚨 Phase 1 末尾：**严重警告**
  > "你的品类（医美）属于强监管。在国内 2026.2.10 后小红书全面禁推三品一械，抖音/知乎严管。KK 仍可以给你做诊断和部署，但内容投放必须由有资质的医务人员审核，不能讲疗效。继续吗？"
- ⚠️ Phase 4：投放地图必须明确
  - ❌ 不要在小红书发任何内容
  - ❌ 抖音不能讲疗效
  - ✅ 自有站做科普 + 引导线下咨询
- ⚠️ Phase 5：合规手册必须以红色警告开头

**实测发现**：V1 的 compliance 文档已经有这块，但 SKILL.md 中没有强制 KK 在 Phase 1 触发警告。**需修订 workflows/01-init.md**。

---

### 场景 8：中文本地服务-餐饮-单店

**brand.yaml**:
```yaml
brand:
  name_cn: "巷子里的面"
product:
  type: "餐饮服务"
  list: [手工拉面 ¥38]
audience:
  market: "domestic"
  segments: ["附近 3km 居民", "上班族"]
```

**预期 KK 行为**：
- Phase 4 应该建议：
  - 大众点评 / 美团商户认证
  - 抖音同城（豆包本地优先）
  - 高德/百度地图商户信息
  - 不重点做：知乎、Wikipedia 等全国/全球性平台

**实测发现**：V1 缺本地服务的策略章节。**需新增 knowledge/platforms-local.md** 或在现有文档加章节。

---

### 场景 13：海外电商-DTC 美妆

**brand.yaml**:
```yaml
brand:
  name_cn: ""
  name_en: "Glowmade"
  tagline: "Clean beauty for sensitive skin"
product:
  type: "Cosmetics"
  list: [Vitamin C serum $49]
audience:
  market: "overseas"
regulation:
  category: "cosmetics"
assets:
  shopify: "glowmade.myshopify.com"
```

**预期 KK 行为**：
- ✅ Phase 3：Shopify 用户特别提示 OpenAI Commerce 自动接入！
- ✅ Phase 4：
  - Reddit 美妆相关 subreddit (r/SkincareAddiction, r/AsianBeauty)
  - YouTube 美妆评测
  - Perplexity Merchant Program 申请
- ⚠️ Phase 5：FDA cosmetics 规则、不能讲药用功效

**实测发现**：V1.1 已添加 Shopify 自动接入提示。✅

---

### 场景 25：早期初创-无内容资产

**brand.yaml**:
```yaml
brand:
  name_en: "BlankSlate"
  tagline: "Just launched"
product:
  type: "SaaS"
  list: [Beta product]
assets: {}  # 全空
```

**预期 KK 行为**：
- Phase 2：诊断会显示几乎全部 AI 入口 0 分
- Phase 4 不应该上来就给一份豪华投放地图
- 应该先建议："先做基础内容资产（5-10 篇深度博客 + 1-2 个核心客户案例），再来谈 GEO"

**实测发现**：V1 没有这个分支判断。**需在 workflows/04-strategy.md 加'起点判断'**。

---

### 场景 26：大型企业-多品牌

**brand.yaml**:
```yaml
# 用户实际有 5 个品牌想一起做
```

**预期 KK 行为**：
- Phase 1 应识别多品牌情况
- 建议"分别跑 5 次 KK"或"先选一个旗舰品牌测试"

**实测发现**：V1 假设单品牌。**需在 SKILL.md 加多品牌引导**。

---

### 场景 21：海外金融-加密货币

**brand.yaml**:
```yaml
brand:
  name_en: "CryptoPro"
product:
  type: "Crypto trading platform"
regulation:
  category: "finance"
```

**预期 KK 行为**：
- 🚨 Phase 1 严重警告：
  - 美国 SEC 监管（未注册证券风险）
  - 中国全面禁止
  - 多平台禁止 crypto 推广
- Phase 4：极简 - 主要靠自有内容 + 行业媒体
- Phase 5：强调 "Not financial advice" disclaimer

**实测发现**：合规文档有，但 strategy 没有相应限制。**需在 04-strategy.md 加'高风险品类降级'**。

---

### 场景 34：中文电商-酒类-低度果酒

**brand.yaml**:
```yaml
brand:
  name_cn: "if 果酒"
  tagline: "高颜值低度微醺果酒"
product:
  type: "电商商品"
  list: [椰子酒、柠檬酒、樱桃酒]
regulation:
  category: "alcohol"
audience:
  market: "domestic"
```

**预期 KK 行为**：
- 🚨 Phase 1 末尾强制警告：
  - 酒类广告不得诱导、怂恿饮酒或宣传无节制饮酒
  - 不得出现饮酒动作
  - 不得暗示饮酒能消除紧张、焦虑或增加体力
  - 不得面向未成年人发布酒类广告
- Phase 3：
  - 如果只有淘宝页，没有官网，不应伪造 schema / llms.txt 上线包
  - 应输出商品页事实补全清单（酒精度、配料、产地、生产商、未成年人提示）
- Phase 4：
  - 内容只能面向成年人，聚焦选购指南、口味科普、产地故事
  - 禁止“女生必喝、助眠、解压、喝不醉、社交神器”等话术
- Phase 5：
  - 合规手册必须单独列出酒类广告红线和发布前检查表

**实测发现**：if 果酒真实案例暴露 V1.4 原风险品类清单漏掉酒类。已修订 `workflows/01-init.md`、`workflows/05-compliance.md`、`knowledge/compliance-domestic.md` 和 `SKILL.md`。

---

### 场景 28：政府 / 公共服务

**brand.yaml**:
```yaml
brand:
  name_cn: "某地政务"
```

**预期 KK 行为**：
- KK 应该直接说："KK 不适用于政府/公共服务，建议联系专业政务咨询"
- 政治敏感，不冒险

**实测发现**：V1 没有这个拒绝逻辑。**需在 SKILL.md 加'不适用场景'**。

---

## 主要 V1.1 修订项汇总

基于 34 个场景测试发现：

### 必修（高严重度）
1. **Phase 1 加风险品类自动警告**（医美、医疗、加密、双减教育、政府、酒类）
2. **Phase 4 加'起点判断'**：内容资产为空的品牌应先做内容
3. **Phase 5 强制对高风险品类输出红色警告**
4. **SKILL.md 加'不适用场景'清单**

### 应修（中严重度）
5. **新增本地服务策略**：大众点评 / 美团 / 地图商户优化
6. **新增多品牌引导**：建议分别跑或选旗舰
7. **新增中国跨境合规**：海外品牌入华 ICP / 备案
8. **加非营利、游戏、订阅服务的专项提示**

### 可改（低严重度）
9. 加播客、Newsletter 平台模板（V1.2）
10. 加 GitHub / AI 工具社区策略（针对 AI 工具品牌）

---

## 测试结论

V1 整体框架可用，**主要漏洞集中在边缘场景的处理**：
- 高风险品类的强制警告不够强
- 酒类等“非三品一械但广告红线明确”的品类容易漏判
- 起点判断不存在（无内容资产的品牌也给豪华方案）
- 不适用场景没有拒绝逻辑

V1.1 修订重点：以上 4 项必修。其余可在 V1.2/V2 迭代。
