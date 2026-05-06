# {{brand_name}} · GEO 合规手册

> 生成时间：{{generation_date}}
> 适用品类：{{regulation_category}}
> 适用市场：{{target_market}}
> KK 版本：v1.0

---

## ⚠️ 重要提示

本手册基于 {{generation_date}} 的公开法规和平台规则。**法规和平台规则会变化**。重大商业决策请咨询专业法律顾问。

---

## 一、品类风险评估

### 你的品类风险等级：{{risk_level}}

{{#if high_risk}}
🔴 **高风险品类警告**

你的品类（{{regulation_category}}）属于强监管领域。在内容运营前必须：
1. 确认资质齐全（{{required_qualifications}}）
2. 内容必须经法务审核
3. 部分平台可能完全无法投放
{{/if}}

{{#if medium_risk}}
🟡 **中风险品类**

你的品类需要注意：{{medium_risk_notes}}
{{/if}}

{{#if low_risk}}
🟢 **常规品类**

无特殊监管风险，但仍需遵守通用规则。
{{/if}}

### 你品类的特殊监管规则

{{category_specific_rules}}

---

## 二、各平台合规清单（你要用的）

{{#each used_platforms}}

### {{platform_name}}

#### 🚫 红线（违反 = 封号）

{{#each red_lines}}
- ❌ {{this}}
{{/each}}

#### ⚠️ 黄线（违反 = 限流）

{{#each yellow_lines}}
- ⚠️ {{this}}
{{/each}}

#### ✅ 绿线（鼓励的做法）

{{#each green_lines}}
- ✅ {{this}}
{{/each}}

#### 频次建议

{{frequency_recommendation}}

#### 标注模板

```
{{disclosure_template}}
```

#### 万一违规怎么办

{{recovery_sop}}

---

{{/each}}

## 三、跨平台通用合规清单

### 标识

- [ ] 商业内容统一加"广告" / "赞助" / "利益相关"
- [ ] AI 生成内容统一加标注
- [ ] 引用他人内容标来源
- [ ] 所有员工 / 顾问发关于品牌的内容时声明利益相关

### 资质

- [ ] 营业执照在主要平台备案
- [ ] 特殊行业资质齐全
- [ ] 商标注册证（保护品牌名）
- [ ] 数据合规备案（如适用）

### 内容（绝对避免）

- [ ] 不用绝对化用语（最、第一、独家、唯一）
- [ ] 不抄袭、不洗稿
- [ ] 不贬低竞争对手
- [ ] 数据真实可验证
- [ ] 图片有授权
- [ ] 引用名人 / 客户案例有授权

### 数据

- [ ] 用户隐私保护（GDPR / 个保法）
- [ ] Cookie 提示
- [ ] 数据出境合规（跨境品牌）

---

## 四、月度合规自查清单

每月 1 号跑一遍：

- [ ] 各平台规则有更新吗？
- [ ] 上月发布内容是否都加了必要标识？
- [ ] 有没有违规警告？
- [ ] 矩阵号是否被关联标记？
- [ ] 商业资质年检过期？
- [ ] AI 生成内容标注完整？
- [ ] 用户投诉处理及时？
- [ ] 用户数据请求处理及时？

---

## 五、应急 SOP

### 收到平台违规警告

1. **立即停止**：暂停该平台同类内容发布
2. **复盘**：哪条具体规则触发？保留截图
3. **沟通**：必要时联系平台客服（不投机申诉）
4. **整改**：调整内容方向，等限流期过
5. **重启**：限流过后小心试水，1-2 篇先观察

### 账号被封

1. **冷静**：不要立刻开新号（关联检测）
2. **申诉**：通过官方渠道，提供资质证明
3. **冷静期**：等申诉结果，期间不开新号
4. **复盘**：哪条内容触发？哪条规则？
5. **新号策略**：1-3 个月后再考虑新号 + 调整内容

### 收到用户投诉 / 监管咨询

1. **24 小时内回复**（监管要求）
2. **保留所有沟通记录**
3. **必要时联系法务**
4. **整改并报告处理结果**

---

## 六、紧急联系方式

### 国内
- 12321 网络不良与垃圾信息举报：12321.cn
- 国家市场监督管理总局：samr.gov.cn

### 海外
- FTC（美国）: ftc.gov/contact
- ICO（英国）: ico.org.uk
- DPC（爱尔兰，GDPR 主管）: dataprotection.ie

### 平台客服

{{#each platform_contacts}}
- **{{platform}}**: {{support_url}}
{{/each}}

---

## 七、标准免责模板库

### 通用商业内容（公众号 / 微博等）
```
本文为商业推广内容，含品牌合作。
```

### 知乎利益相关
```
利益相关：本人为 {{brand_name}} {{role}}，以下内容含主观体验。
```

### YouTube / X / Instagram (FTC compliant)
```
This post is sponsored by {{brand_name}}. All opinions are my own.
```
or
```
#ad #sponsored
```

### Affiliate 链接
```
This post contains affiliate links. We may earn a commission from qualifying purchases.
```

### 健康类（中国）
```
本品为普通{{产品类型}}，无医疗功效。
```

### 健康类（海外）
```
This information is for educational purposes only and is not intended as medical advice. 
Consult your doctor before making changes.
```

### 财务类
```
This is not financial advice. Past performance does not guarantee future results.
```

### AI 生成内容
```
本内容由 AI 辅助创作，已经人工审核。
This content was generated with AI assistance and reviewed for accuracy.
```

### 食品（中国）
```
本品不能代替药物。
```

### 化妆品（普通）
```
本品为普通化妆品，无医疗功效。
```

---

## 八、特殊场景处理

### 直播带货（中国）

- [ ] 主播实名认证
- [ ] 商品资质齐全
- [ ] 直播过程不能讲：最、第一、独家、保证
- [ ] 不能擅自降价（商家库存管理）
- [ ] 直播话术不能宣称医疗效果（特殊品类）

### 海外网红营销

- [ ] FTC 合规披露（"#ad" 或明示）
- [ ] 合同明确所有权 / 使用期
- [ ] 国别合规（欧盟有 GDPR / DSA 额外要求）

### 跨境数据

- [ ] 用户数据跨境传输需评估（中国出境评估）
- [ ] 欧盟用户数据需 SCC 或 BCR
- [ ] 加州用户需 CCPA 合规

---

## 九、违规成本参考

### 中国

- 《广告法》违规：罚款 10万 - 100万 +
- 《互联网广告管理办法》：罚款 1万 - 10万 +
- 平台封号：直接损失流量 + 重建成本（通常 6-12 个月）
- 严重违规：纳入信用记录

### 海外

- FTC 违规：单次罚款最高 $51,744
- GDPR：最高营收的 4% 或 2000 万欧元（取大）
- 平台封号：失去渠道 + 影响 AI 引用（如 Reddit 封域名）

---

## 十、当我们说"合规"时，到底在说什么

合规的本质不是规避惩罚，而是：

1. **品牌可持续**：不被封号 = 长期可见 = 长期 AI 引用
2. **用户信任**：透明披露 = 高质量受众 = 转化更好
3. **AI 引用**：合规内容质量更高 = 更可能被 AI 选中

**短期看似限制，长期是护城河。**

---

## 十一、KK 的合规建议（基于你的品牌）

{{kk_personalized_advice}}

---

## 十二、什么时候回来更新

- 平台规则变化（如小红书 2026.2 三品一械新规）
- 你的品类有新法规
- 你扩展到新平台
- 每季度自查一次

跟 KK 说：
- "更新合规手册" → 重新跑 Phase 5
- "[平台]规则变了" → KK 帮你查最新规则
- "这条内容能发吗" → KK 帮你过合规检查

---

## ⚠️ 最终免责声明

本文档由 KK（开源 GEO Skill）自动生成，基于 {{generation_date}} 公开可获得的法规和平台规则。

**KK 不构成法律建议。** 重大商业决策、特殊品类、跨境业务、争议处理必须咨询持牌专业人士。KK 不对依据本文档采取的行动承担责任。

法规和平台规则持续变化，建议每月自查、每季度全面更新。

---

🎉 **KK 流程到此完成！**

你现在拥有完整的 GEO 部署套件：
1. ✅ `output/brand.yaml` - 品牌画像
2. ✅ `output/diagnostic-report.md` - 曝光诊断
3. ✅ `output/deploy/` - 自有站可直接部署
4. ✅ `output/strategy-map.md` - 内容投放地图
5. ✅ `output/compliance-checklist.md` - 合规手册（本文件）

**建议下一步**：
- (a) 30 分钟内把 `output/deploy/` 的文件部署上线
- (b) 排第一周的内容生产计划（参考 strategy-map.md）
- (c) 把本手册分享给你的市场团队
- (d) 30 天后跑一次 `KK diagnose` 看效果

有任何具体问题，随时找 KK 聊。
