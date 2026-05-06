# AI 模型对比 · 事实底稿
> 采集日期：2026-04-30
> 来源：OpenAI 官网、Anthropic 官网、Google blog、TechCrunch、Vellum、Wikipedia、Releasebot
> 用途：本 Demo 中所有数字、版本号、日期都从此处取，不靠记忆

## OpenAI · GPT-5.5 / GPT-5.5 Pro
- 发布日期：2026-04-23（API 4-24 上线）
- 定位：OpenAI 当前最聪明、最直觉的旗舰模型
- 核心基准：
  - Terminal-Bench 2.0 · **82.7%**（领先 Claude Opus 4.7 超 13 分）
  - FrontierMath (Tier 1-3) · **51.7%**（vs Claude 43.8%）
  - Artificial Analysis Coding Index · SOTA，价格只需对手一半
- 卖点关键词：智能体 / 工具使用 / 跨软件操作 / 编码 / 数据分析
- 可用渠道：ChatGPT (Plus/Pro/Business/Enterprise)、Codex、API

## Anthropic · Claude Opus 4.7
- 发布日期：2026-04-16（14 天前）
- 定位：Claude 旗舰，编程 + 视觉双突破
- 核心基准：
  - CursorBench · **70%**（vs Opus 4.6 的 58%）
  - 视觉理解 · **98.5%**（vs Opus 4.6 的 54.5% — 代际跃升）
  - SWE-bench Verified · ~80.8%（参考 Opus 4.6 数据）
- 价格：$5 / $25 per M tokens（与 4.6 保持一致）
- 卖点关键词：编码 / 视觉 / 严格指令遵循 / 长上下文
- 同一品类还有：Sonnet 4.6（$3/$15）、Haiku 4.5（$1/$5）

## Google · Gemini 3.1 Pro
- 发布日期：2026-02-19 Preview，2026-04 全球 Gemini App 推送
- 定位：Google 旗舰推理模型，月活 750M
- 核心基准：
  - ARC-AGI-2 · **77.1%**（解新逻辑模式）
  - SWE-bench Verified · **80.6%**（生产相关）
  - Flash Live · ComplexFuncBench Audio 90.8%（多步函数调用 SOTA）
- 卖点关键词：推理 / 多模态 / 数据综合 / 跨产品集成
- 可用渠道：Gemini App、AI Studio、Vertex AI、Antigravity、Gemini CLI、Android Studio

## 三家共同对比维度（Demo 用）
| 维度 | GPT-5.5 | Claude Opus 4.7 | Gemini 3.1 Pro |
|------|---------|-----------------|----------------|
| 发布日 | 2026-04-23 | 2026-04-16 | 2026-02-19 |
| 旗舰基准 | Terminal-Bench 82.7% | Visual 98.5% | ARC-AGI-2 77.1% |
| 性格标签 | "AI 超级 App" | "编码 + 视觉" | "推理 + 集成" |
| 主色 | 黑（OpenAI 单色）| Cordovan 锈红 #CC785C | 蓝紫粉渐变 |

## Demo 设计选择
本 Demo 标题：**"4 月 AI 三国杀 · 谁是真旗舰？"**
副标题：**"OpenAI GPT-5.5 vs Claude Opus 4.7 vs Gemini 3.1 Pro"**

## 来源链接
- [Introducing GPT-5.5 | OpenAI](https://openai.com/index/introducing-gpt-5-5/)
- [Introducing Claude Opus 4.7 | Anthropic](https://www.anthropic.com/news/claude-opus-4-7)
- [Gemini 3.1 Pro | Google blog](https://blog.google/innovation-and-ai/models-and-research/gemini-models/gemini-3-1-pro/)
- [GPT-5.5 release coverage | TechCrunch](https://techcrunch.com/2026/04/23/openai-chatgpt-gpt-5-5-ai-model-superapp/)
- [Claude API Pricing 2026 | BenchLM](https://benchlm.ai/blog/posts/claude-api-pricing)
