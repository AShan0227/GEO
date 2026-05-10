# 普渡机器人 Phase 3 部署可行性检查

> 日期：2026-05-06
> 结论：普渡具备最完整的标准 GEO 技术部署条件；官网事实强、双语站完整，但需要网站编辑权限和具体产品页维护权限。
> 公开事实底稿：`public-fact-sheet.md`

---

## 一、当前资产状态

| 资产 | 状态 | 处理方式 |
|---|---|---|
| 中文官网 | 已有 `pudutech.com/zh-CN` | 可做中文 llms / FAQ / Schema |
| 英文官网 | 已有 `pudurobotics.com` | 可做英文 llms / 产品页 / Article Schema |
| 产品页 | D9、BellaBot、清洁、配送等产品线完整 | 优先维护 Product Schema 和 FAQ |
| 新闻页 | 有官方新闻更新 | 可做 Article Schema 和时间线 |
| 渠道页 | 软银 / 京东等公开线索 | 需要渠道授权与截图补证 |

---

## 二、建议生成的部署资产

中文：

- `/llms.txt`
- `/robots.txt`
- `/.well-known/ai.txt`
- `/brand/pudu-robotics`
- `/products/bellabot`
- `/products/pudu-d9`
- `/solutions/restaurant-service-robots`
- `/solutions/commercial-cleaning-robots`
- `/faq`

英文：

- `/llms.txt`
- `/about/ai-summary`
- `/products/d9`
- `/solutions/restaurant-service-robots`
- `/solutions/commercial-cleaning`
- `/blog/pudu-robotics-vs-keenon-service-robots`

结构化数据：

- `Organization`
- `Product`
- `FAQPage`
- `Article`
- `SoftwareApplication` 或 `TechArticle`（如 PUDU OS / API 有公开资料）
- `BreadcrumbList`

---

## 三、必填事实

- [x] 主体：深圳市普渡科技股份有限公司。
- [x] 品牌名：普渡机器人 / Pudu Robotics。
- [x] 官网：中文站与英文站。
- [x] 全球覆盖：80+ 国家。
- [x] 出货量：截至 2025 年底超 12 万台。
- [x] 产品线：配送、清洁、工业、通用具身智能。
- [x] D9 公开参数：170cm、65kg、42 DOF、352 N·m、20kg、2m/s。
- [ ] 具体产品价格：以销售合同或官方商城为准。
- [ ] 认证：按型号确认 CE / FCC / CCC / 本地认证。
- [ ] 客户案例授权：逐个案例确认可公开。

---

## 四、禁止写法

- 不写“全球第一 / 中国第一 / 唯一第一”，除非有明确第三方报告和来源。
- 不写“替代 X 名员工”“节省 X% 成本”，除非有客户授权案例。
- 不把演示视频中的能力写成所有客户已可用能力。
- 不把单一地区渠道合作写成全球独家。
- 不写固定价格，除非来自官方商城且标注时间。

---

## 五、当前 Phase 3 结论

普渡是三条 seed 中最适合做标准 GEO 技术样板的案例。优先做：

1. 中文 / 英文 `llms.txt` 和 AI 摘要页。
2. D9、BellaBot、清洁机器人产品页 Schema。
3. “普渡 vs 擎朗”客观对比页。
4. 餐饮 / 酒店 / 清洁 / 工业四个解决方案 FAQ。
5. LinkedIn / Medium / YouTube / 中文公众号双语内容同步。

2026-05-07 AI APP 文本补测后的补充判断：普渡不是“AI 不知道”，而是“AI 会写过头”。部署包必须先做可核验事实约束，尤其是市场份额、ROI、替代人工、融资、专利、海外营收和认证。
