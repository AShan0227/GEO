# {{brand_name}} · GEO 内容投放地图

> 生成时间：{{generation_date}}
> 基于：曝光诊断报告 + 品牌画像
> KK 版本：v1.0

---

## 一、战略概览

### 你的目标市场

{{target_market_summary}}

### 你的优势 AI 入口

基于诊断+品牌特点，KK 建议你重点投入：

🥇 **第一优先**：{{tier_1_ai_list}}
🥈 **第二优先**：{{tier_2_ai_list}}
🥉 **暂缓**：{{tier_3_ai_list}}

### 30/60/90 天预期

| 时间 | 阶段 | 预期效果 |
|---|---|---|
| 30 天 | 内容铺设 | 完成基础内容投放，{{30day_metric}} |
| 60 天 | 数据反馈 | 部分 AI 开始引用，{{60day_metric}} |
| 90 天 | 复利效应 | 显著曝光提升，{{90day_metric}} |

---

## 二、各 AI 入口具体打法

{{#each ai_entries}}

### 🎯 {{name}} （优先级：{{priority}}）

#### 为什么这个优先级
{{priority_reason}}

#### {{name}} 的"老巢"
- 主要内容来源：{{main_sources}}
- 引用占比：{{citation_share}}

#### 给你的具体投放方案

| 平台 | 内容形式 | 频次 | 自动化 | 模板 |
|---|---|---|---|---|
{{#each platforms}}
| {{platform}} | {{content_type}} | {{frequency}} | {{automation_level}} | [{{template}}]({{template_path}}) |
{{/each}}

#### 首批必做（前 30 天）
1. {{first_30_days_task_1}}
2. {{first_30_days_task_2}}
3. {{first_30_days_task_3}}

#### 内容选题建议
基于你的 target_queries：
{{#each query_based_topics}}
- {{topic}}（适合：{{platform}}）
{{/each}}

#### 合规要点
{{compliance_summary}}

详见 `output/compliance-checklist.md`。

---

{{/each}}

## 三、内容生产清单（30 天版本）

### 必做内容

{{#each required_content}}
- [ ] **{{type}}** × {{count}}（喂 {{target_ai}}）
  - 主题：{{topics}}
  - 模板：[{{template}}]({{template_path}})
  - 工作量：{{effort}}
{{/each}}

### 加分项（有余力做）

{{#each bonus_content}}
- [ ] {{type}} × {{count}}
{{/each}}

### 总工作量预估

- 文字内容：约 {{total_words}} 字
- 视频脚本：约 {{total_videos}} 条
- 建议团队配置：{{team_config}}

---

## 四、发布日历模板（30 天）

```
              | 周一 | 周二 | 周三 | 周四 | 周五 | 周六 | 周日 |
|--------------|------|------|------|------|------|------|------|
| Week 1       | {{w1_mon}} | {{w1_tue}} | {{w1_wed}} | {{w1_thu}} | {{w1_fri}} | {{w1_sat}} | {{w1_sun}} |
| Week 2       | ... |
| Week 3       | ... |
| Week 4       | ... |
```

---

## 五、内容选题库

KK 基于你的品牌特点 + target_queries，建议以下选题：

### 教育型选题（适合 SEO + AI 引用）
{{#each educational_topics}}
1. **{{title}}**
   - 适合平台：{{best_platforms}}
   - 关键词：{{keywords}}
   - 预期效果：{{expected_outcome}}
{{/each}}

### 对比型选题（购买决策类）
{{#each comparison_topics}}
1. **{{title}}**
   - 适合平台：{{best_platforms}}
   - 提到的竞品：{{competitors_mentioned}}
{{/each}}

### 经验型选题（建立专业度）
{{#each experience_topics}}
1. **{{title}}**
   - 适合平台：{{best_platforms}}
   - 角度：{{angle}}
{{/each}}

### 数据型选题（最容易被 AI 引用）
{{#each data_topics}}
1. **{{title}}**
   - 数据来源：{{data_source}}
   - 适合平台：{{best_platforms}}
{{/each}}

---

## 六、避坑警告

⚠️ 根据你的品牌特点（品类：{{regulation_category}}，市场：{{market}}），重点提醒：

{{#each risk_warnings}}
### {{risk_title}}
- ❌ 不要：{{forbidden_action}}
- ✅ 可以：{{allowed_alternative}}
- 详见：`output/compliance-checklist.md` 第 {{section_ref}} 节
{{/each}}

---

## 七、效果追踪指标

### 每周追踪

- [ ] 各平台发布完成率
- [ ] 各平台互动数据
- [ ] 内容质量自评

### 每月追踪

- [ ] 重新跑 KK diagnose（看 AI 入口分数变化）
- [ ] 关键词搜索结果变化
- [ ] 自有站流量来源（看 AI 爬虫访问）
- [ ] 品牌搜索量变化

### 每季度追踪

- [ ] 完整曝光诊断对比
- [ ] ROI 评估（投入时间 vs 流量 / 转化）
- [ ] 调整下一季度策略

---

## 八、什么时候回来跑 KK

- ⏰ 30 天后：跑 Phase 2 diagnose 看变化
- ⏰ 60 天后：跑 Phase 4 strategy 调整方向
- ⏰ 平台规则变化：跑 Phase 5 compliance 更新避坑

或者随时跟 KK 说：
- "帮我看看现在曝光怎么样" → 跑 diagnose
- "我要新加一个产品" → 跑 deploy 更新 schema
- "我担心这条内容能不能发" → 跑 compliance 单点检查

---

## 九、下一步

🔜 **接下来 Phase 5**：根据这份投放地图，KK 给你出一份配套的合规手册。包括：
- 你要用的每个平台的具体红线
- 你的品类专属避坑清单
- 应急 SOP

跟 KK 说"继续"开始 Phase 5。

---

> 这份地图是建议，不是教条。根据你的实际资源、团队能力做取舍。少而精比贪多嚼不烂强。
