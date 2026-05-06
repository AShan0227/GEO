# {{brand_name}} · GEO 曝光诊断报告

> 生成时间：{{generation_date}}
> 测试方法：实测 + Web 搜索推测
> KK 版本：v1.0

---

## 一、TL;DR（一分钟读完）

**当前曝光分数**：{{overall_score}} / 100

**最大机会**：{{biggest_opportunity}}

**最大风险**：{{biggest_risk}}

**建议优先做**：
1. {{priority_action_1}}
2. {{priority_action_2}}
3. {{priority_action_3}}

---

## 二、各 AI 入口曝光现状

### 海外（如适用）

| AI 入口 | 分数 | 出现率 | 平均位置 | 情感 | 优先级 |
|---|---|---|---|---|---|
| ChatGPT | {{chatgpt_score}} | {{chatgpt_rate}} | {{chatgpt_position}} | {{chatgpt_sentiment}} | {{chatgpt_priority}} |
| Perplexity | {{perplexity_score}} | {{perplexity_rate}} | {{perplexity_position}} | {{perplexity_sentiment}} | {{perplexity_priority}} |
| Claude | {{claude_score}} | {{claude_rate}} | {{claude_position}} | {{claude_sentiment}} | {{claude_priority}} |
| Gemini | {{gemini_score}} | {{gemini_rate}} | {{gemini_position}} | {{gemini_sentiment}} | {{gemini_priority}} |
| Grok | {{grok_score}} | {{grok_rate}} | {{grok_position}} | {{grok_sentiment}} | {{grok_priority}} |

### 国内（如适用）

| AI 入口 | 分数 | 出现率 | 平均位置 | 情感 | 优先级 |
|---|---|---|---|---|---|
| 豆包 | {{doubao_score}} | {{doubao_rate}} | {{doubao_position}} | {{doubao_sentiment}} | {{doubao_priority}} |
| 腾讯元宝 | {{yuanbao_score}} | {{yuanbao_rate}} | {{yuanbao_position}} | {{yuanbao_sentiment}} | {{yuanbao_priority}} |
| Kimi | {{kimi_score}} | {{kimi_rate}} | {{kimi_position}} | {{kimi_sentiment}} | {{kimi_priority}} |
| 文心一言 | {{wenxin_score}} | {{wenxin_rate}} | {{wenxin_position}} | {{wenxin_sentiment}} | {{wenxin_priority}} |
| DeepSeek | {{deepseek_score}} | {{deepseek_rate}} | {{deepseek_position}} | {{deepseek_sentiment}} | {{deepseek_priority}} |
| 通义千问 | {{tongyi_score}} | {{tongyi_rate}} | {{tongyi_position}} | {{tongyi_sentiment}} | {{tongyi_priority}} |

**评分说明**：
- 80-100: 优秀（已有显著曝光）
- 60-79: 良好（有曝光但有提升空间）
- 40-59: 一般（部分曝光，需要发力）
- 20-39: 较差（极少曝光，需要建设）
- 0-19: 缺失（基本无曝光，重点建设）

---

## 三、详细测试记录

### 测试 Query 列表

我们用以下 query 测试了你的品牌曝光：

{{#each tested_queries}}
{{@index}}. "{{this}}"
{{/each}}

### 实测结果（每个 query 的发现）

#### Query 1: "{{query_1}}"

**ChatGPT 测试结果**：
- 你品牌出现：{{q1_chatgpt_appeared}}
- 引用源：{{q1_chatgpt_sources}}
- 推荐了哪些品牌：{{q1_chatgpt_recommended_brands}}

**Perplexity 测试结果**：
- 你品牌出现：{{q1_perplexity_appeared}}
- 引用源：{{q1_perplexity_sources}}
- 推荐了哪些品牌：{{q1_perplexity_recommended_brands}}

[...其他 AI 入口]

#### Query 2: "{{query_2}}"

[同上结构]

[...其他 query]

---

## 四、竞品分析

### 谁占了你想要的位置

| 竞品 | 出现频次 | 主要被推荐场景 | 主要引用源 |
|---|---|---|---|
| {{competitor_1}} | {{c1_freq}} | {{c1_scenario}} | {{c1_sources}} |
| {{competitor_2}} | {{c2_freq}} | {{c2_scenario}} | {{c2_sources}} |
| {{competitor_3}} | {{c3_freq}} | {{c3_scenario}} | {{c3_sources}} |

### 竞品做对了什么

{{competitor_insights_paragraph}}

---

## 五、核心发现

### 🔥 关键发现 1: {{finding_1_title}}

{{finding_1_detail}}

**意味着**：{{finding_1_implication}}

**怎么办**：{{finding_1_action}}

### 🔥 关键发现 2: {{finding_2_title}}

{{finding_2_detail}}

**意味着**：{{finding_2_implication}}

**怎么办**：{{finding_2_action}}

### 🔥 关键发现 3: {{finding_3_title}}

{{finding_3_detail}}

**意味着**：{{finding_3_implication}}

**怎么办**：{{finding_3_action}}

---

## 六、优先级建议

### 你应该把 80% 的精力放在这几个入口

#### 优先入口 1: {{priority_ai_1}}

**为什么**：{{priority_ai_1_reason}}

**预期效果**：{{priority_ai_1_expected_result}}

**关联模块**：Phase 4 投放地图会详细告诉你怎么打这个入口。

#### 优先入口 2: {{priority_ai_2}}

[同上结构]

#### 优先入口 3: {{priority_ai_3}}

[同上结构]

### 暂缓的入口

{{deprioritized_explanation}}

---

## 七、下一步动作

✅ **已完成（Phase 1 + 2）**:
- 品牌画像 (`output/brand.yaml`)
- 曝光诊断（本报告）

🔜 **接下来**:
- **Phase 3 部署包**：生成自有站可直接上线的 AI 友好文件（30 分钟搞定）
- **Phase 4 投放地图**：告诉你内容投到哪、投什么
- **Phase 5 合规手册**：避免被封号

跟 KK 说"继续"开始 Phase 3。

---

## 八、数据来源说明

⚠️ **诚实告知**：

- ✅ **实测**：我们通过 WebSearch / WebFetch 实际查询了部分搜索结果
- ⚠️ **推测**：部分 AI 入口（特别是国内 APP）我们无法直接 API 调用，使用其内容来源代理（如搜索抖音/公众号反推豆包/元宝可能的回答）
- ⚠️ **建议**：最准确的方法是用户自己打开各 AI APP 实测，把截图给 KK 复盘

### 推荐的人工验证方法

1. 打开 ChatGPT，问：{{verify_query_1}}
2. 打开 Perplexity，问：{{verify_query_2}}
3. 打开豆包 APP（如适用），问：{{verify_query_3}}
4. 打开元宝 APP（如适用），问：{{verify_query_4}}
5. 把结果反馈给 KK，让我们更新这份报告

---

## 附录：完整测试日志

[详细的每个查询、每个 AI 的原始数据]

---

> **免责声明**：本报告基于 {{generation_date}} 的测试。AI 模型持续更新，结果可能在数周内变化。建议每月跑一次 KK diagnose 跟踪变化。
