# Changelog

All notable changes to KK will be documented here.

## [1.1.0] - 2026-04-28

### 关键修订（基于 200+ 测试和深度研究）

**重大错误修订**：

1. **OpenAI Commerce Feed**（V1 漏掉的关键通道）
   - 新增 `templates/deploy/openai-commerce-feed.jsonl`
   - V1 错误地认为 ChatGPT Shopping 只用 Bing Merchant Center
   - 实际 OpenAI 有自己的 Commerce Feed 规范（JSONL/CSV/TSV/Parquet + SFTP push）
   - **关键利好**：Shopify 和 Etsy 商家自动接入，无需配置

2. **Anthropic 3 个爬虫**（V1 漏了 Claude-User 和 Claude-SearchBot）
   - Claude-User 是最重要的实时推荐信号
   - 已修订 robots.txt 模板和知识库

3. **Google-Extended 重大澄清**
   - V1 错误暗示 Google-Extended 影响 Gemini 排名
   - Google 官方明确：仅用于训练，不影响 Search 或 AI Overview
   - AI Overview 实际用普通 Googlebot 抓取

4. **Perplexity stealth crawler 警告**
   - Cloudflare 2026 报告 Perplexity 用未声明 crawler 绕过 robots.txt
   - 新增到知识库警告

5. **Bytespider 不遵守 robots.txt**
   - Cloudflare 2026 数据
   - 修订 robots.txt 注释说明

6. **llms.txt 现实检查**
   - 10% 站点采用，主流 AI 不读
   - "AI 引用与 llms.txt 之间无相关性"（SearchSignal 2026）
   - KK 仍生成（成本极低）但**不夸大效果**

**新增**：

- `knowledge/ranking-signals.md` - 各 AI 排序的实证规律（带数据来源）
- `templates/deploy/openai-commerce-feed.jsonl` - OpenAI Commerce Feed 模板
- `tests/scenarios.md` - 33 个品牌场景测试结果
- `tests/run_tests.py` - 静态测试套件（105 项检查）
- `tests/post-deploy-verification.md` - 部署后闭环验证 SOP
- `VERIFICATION.md` - 知识与功能验证清单（诚实声明）

**Phase 1（init）增强**：
- 高风险品类自动警告（医疗/医美/金融/K12/政治）
- 不适用场景拒绝逻辑（政党/军事/违禁品）

**Phase 4（strategy）增强**：
- 起点判断：内容资产为空的品牌应先做内容
- 多品牌引导：建议分别跑或选旗舰

**SKILL.md 增强**：
- 加 ranking-signals.md 引用
- 加不适用场景清单
- 加多品牌引导
- 加风险品类强制流程引用

**关键实证数据加入**：
- 空 schema 比无 schema 引用率 -18%
- 一致 H 标题 +40% 引用率
- FAQ/How-to/Comparison 格式 +42%
- 多模态 +156% AI 选中率
- Schema 标记 +73% Google AI Overview 选中率
- 品牌网络提及与 AI Overview 相关性 0.664（vs 反链 0.218）
- Wikipedia 是 ChatGPT 最大引用源（7.8%）
- Reddit 是 Perplexity 最大引用源（46.7%）
- 豆包实测案例：英语机构推荐率从 35% → 78%（+180% 转化）

### 静态测试通过率
**105/105 测试通过**，跑 `python3 tests/run_tests.py` 验证。

---

## [1.0.0] - 2026-04-27

### Added - Initial Release

**Core skill**:
- SKILL.md main entry with auto-trigger description
- 5-phase workflow (init / diagnose / deploy / strategy / compliance)

**Knowledge base** (the brain):
- 6 domestic AI entries (豆包/元宝/Kimi/文心/DeepSeek/通义)
- 5 overseas AI entries (ChatGPT/Perplexity/Claude/Gemini/Grok)
- 9 domestic publishing platforms with rules
- 8 overseas publishing platforms with rules
- China compliance rules (incl. 2026.2 小红书新规)
- Overseas compliance rules (incl. 2026.3 Reddit human verification, X TOS)

**Deploy templates** (auto-generate ready-to-deploy files):
- Schema: Organization, Product, FAQ, Article (JSON-LD)
- llms.txt with brand-customizable structure
- robots.txt with all major AI crawlers whitelisted
- /.well-known/ai.txt and ai-summary.json
- Bing Merchant Center feed (CSV)
- Google Merchant Center feed (CSV)
- Deployment README with verification steps

**Content templates** (per platform):
- 公众号 deep article
- 知乎 answer/column
- 抖音 script (3 patterns)
- 小红书 note (with 2026.2 compliance)
- 百家号 article
- Reddit discussion (with 9:1 rule)
- YouTube long-form review script
- X (Twitter) thread (3 formats)
- Wikipedia article strategy
- Medium article
- Owned-blog pillar article

**Report templates**:
- Diagnostic report
- Strategy map
- Compliance checklist

**Sample data**:
- 示例品牌 yaml (云栖咖啡)

### Notes

This is V1 — advisory + auto-deploy hybrid. KK does NOT auto-publish risky content.
V2 will add content generation. V3 will add automated publishing for safe channels.
