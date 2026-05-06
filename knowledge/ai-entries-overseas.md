# 海外 AI 入口知识库

> Last updated: 2026-04
> Sources: Profound research, Nieman Lab studies, Discovered Labs analysis

## Overview

| AI Entry | Parent | Main Source | Top Feeding Ground | Real-time Search |
|---|---|---|---|---|
| ChatGPT | OpenAI | Bing index + Wikipedia | Wikipedia, owned site, Bing | ✅ (when enabled) |
| Perplexity | Perplexity | Reddit (47%) + YouTube + Shopify | Reddit, YouTube, Shopify | ✅ Always |
| Claude | Anthropic | Real-time web + media | Authoritative media, owned site | ✅ |
| Gemini | Google | Google Shopping + YouTube | Google Merchant, YouTube | ✅ |
| Grok | xAI | X/Twitter exclusive | X (Twitter) | ✅ |

---

## 1. ChatGPT (OpenAI)

### Basics
- **Parent**: OpenAI
- **MAU**: 800M+ (early 2026)
- **Entry**: chat.openai.com, mobile apps, API

### Three crawlers (verified)
| Bot | User-Agent | Purpose | IP Verification |
|---|---|---|---|
| GPTBot | `GPTBot/1.1` | Training future models | openai.com/gptbot.json |
| OAI-SearchBot | `OAI-SearchBot/1.0` | ChatGPT search index | openai.com/searchbot.json |
| ChatGPT-User | `ChatGPT-User/1.0` | User-triggered fetches | openai.com/chatgpt-user.json |

### Source Mix (Profound 2026)
- Wikipedia: 7.8% (highest single source)
- News media: dominant
- Reddit: ~5% (declining)
- Citation rate: **only 1% spontaneous** (must ask for sources)

### Shopping Research (CORRECTED - V1 had errors)

**ChatGPT Shopping has TWO data paths**:

**Path A: OpenAI Commerce Feed (DIRECT - preferred)**
- Apply at [chatgpt.com/merchants](https://chatgpt.com/merchants)
- Spec: [developers.openai.com/commerce/specs/feed/](https://developers.openai.com/commerce/specs/feed/)
- Format: JSONL / CSV / TSV / Parquet (gzip/zstd compressed)
- Delivery: SFTP push (OpenAI provides endpoint after approval)
- Required fields: `feed_id`, `account_id`, `target_merchant`, `target_country`, product `id`, variant `id`, variant `title`
- **Shopify and Etsy merchants: AUTO-INTEGRATED (no application needed)**
- Start with ~100 representative products

**Path B: Web crawl + Bing Merchant Center**
- For brands without OpenAI Commerce Feed
- Uses Bing Merchant Center product feed
- 100+ citations per shopping query
- Sources: product pages, expert testers, retailers, community discussions, videos, social

### Strategy

**Wikipedia (highest leverage)**:
- Brand notability page (must meet WP:NOTABILITY)
- Founder bio (if notable)
- Industry-related articles (be cited as a source, don't insert promo)
- ⚠️ Self-promotion = revert + ban risk
- Need credible third-party sources (mainstream media, books, academic)

**Bing Webmaster Tools**:
- Submit your sitemap
- Monitor crawl status
- Submit URLs

**Bing Merchant Center** (e-commerce):
- Required for ChatGPT Shopping
- Product feed XML/CSV
- Required fields: id, title, description, link, image, price, availability, brand, gtin

**Owned content + schema**:
- Phase 3 deploy package
- High-quality long-form articles
- FAQ schema for common queries

**Mainstream media PR**:
- ChatGPT trusts Reuters, NYT, BBC, etc.
- A single mention in tier-1 media has more weight than 100 blog posts

### Don't
- ❌ Edit your own Wikipedia page (conflict of interest)
- ❌ Spam Bing Webmaster with low-quality URLs
- ❌ Stuff keywords (modern AI detects unnatural language)

### Test method
Ask ChatGPT (web search enabled):
- "What is [your brand]?"
- "Best [your category]"
- "[Brand] vs [competitor]"
Note which sources are cited.

---

## 2. Perplexity

### Basics
- **Parent**: Perplexity
- **Position**: Research-oriented AI search
- **Entry**: perplexity.ai, mobile apps

### Two crawlers (verified)

| Bot | User-Agent | Purpose | robots.txt? |
|---|---|---|---|
| PerplexityBot | `PerplexityBot/1.0` | Index for citations (does NOT train) | Respected |
| Perplexity-User | `Perplexity-User/1.0` | User-triggered fetches | Generally ignored (user initiated) |

### ⚠️ Stealth crawler concern (Cloudflare 2026)
Cloudflare reported Perplexity also uses **undeclared stealth crawlers** that bypass no-crawl directives. If you Disallow Perplexity, they may still scrape via stealth bots. There is no current technical solution.

### Source Mix (Profound data)
- **Reddit: 46.7%** of top-10 citations
- **YouTube: 13.9%**
- News media: ~15%
- Wikipedia: ~10%
- Owned sites: ~10%
- Other: ~5%
- Citations per answer: 4-8

### Confirmed ranking factors (verified 2026)
- **Domain authority** = central
- **Freshness** = highest weight of any AI platform
- **Answer-first content**: pages that resolve question in first 1-2 sentences are most cited
- **Schema completeness**
- **Review trust score** (for product queries)

### Shopping (specific)
- Direct Shopify integration
- Merchant Program (apply for boost)
- Real-time PerplexityBot crawl
- Ranking signals: schema completeness, review trust, intent match, checkout integration

### Strategy

**Reddit (#1 priority)**:
- ⚠️ Most dangerous platform — banned content = blacklist
- Real discussions only, no promotional posts
- Find relevant subreddits (use subredditstats.com)
- Comment with value first, build karma, then occasionally mention brand
- 9:1 rule: 9 helpful posts for every 1 brand mention
- Never post AI-generated content (r/programming banned all AI in 2026)

**YouTube**:
- Long-form reviews (15+ min) get more citations
- Tutorial / comparison / review formats
- Captions matter (Perplexity reads them)
- Description should have keyword-rich summary

**Shopify** (e-commerce):
- If on Shopify, enable Perplexity sync
- Product feed quality
- Customer reviews count
- Apply to Perplexity Merchant Program

**Owned site**:
- Schema markup is heavily weighted by Perplexity ranking model
- llms.txt may help (low cost to add)

### Don't
- ❌ Astroturf Reddit (modmail bans + reputation damage)
- ❌ Buy reviews (Perplexity's review trust score detects fake)
- ❌ Use AI to mass-generate Reddit posts (banned via human verification 2026)

### Test method
Ask Perplexity:
- "Best [your category] in 2026"
- "[Brand] review"
Check the citation cards (top 4-8 sources).

---

## 3. Claude (Anthropic)

### Basics
- **Parent**: Anthropic
- **Position**: Most "respectful" of sources
- **Entry**: claude.ai, API, Slack/Chrome integrations

### Three crawlers (CORRECTED - V1 missed Claude-User and Claude-SearchBot)

| Bot | User-Agent | Purpose | Importance |
|---|---|---|---|
| ClaudeBot | `ClaudeBot/1.0` | Trains future models | Medium |
| **Claude-User** | `Claude-User/1.0` | **User actively asks Claude to visit URL** | **⭐ HIGHEST - real-time recommendation signal** |
| Claude-SearchBot | `Claude-SearchBot/1.0` | Indexes for Claude search answers | High |

When you see Claude-User in your logs = Claude is actively recommending your content to a real human RIGHT NOW.

### Source Mix
- News media: ~30%
- Owned websites: ~25%
- Wikipedia: ~15%
- Academic: ~10%
- Other: ~20%
- Citation rate: 16% spontaneous (highest of major models when not asked)

### Crawl behavior (verified)
- Strictly respects robots.txt (best of major AI bots)
- Supports non-standard `Crawl-delay` directive
- Cloudflare 2026: 20,583 crawls per 1 referral (reads everything, refers little) - this means deep indexing without traffic cannibalization (good for brand)

### Strategy

**Authoritative media**:
- Claude weighs Reuters, AP, BBC, NYT, FT highly
- Press releases that get picked up = big win
- HARO (Help a Reporter Out) responses

**Owned site**:
- Schema + content quality matters
- Claude tends to read full pages, not just snippets
- Long-form articles work well

**Wikipedia**:
- Same as ChatGPT
- Notability is strict

**Anthropic-specific**: claude has Internet access via web search. Configurable on owned site:
- robots.txt allow `anthropic-ai` and `Claude-Web`
- Schema markup for clarity

### Don't
- ❌ Pay for placement (Anthropic terms forbid)
- ❌ Generate fake reviews
- ❌ Plagiarize (Claude cross-references)

### Test method
Ask Claude:
- "Tell me about [brand]"
- "Compare [brand] to [competitor]"

---

## 4. Gemini (Google)

### Basics
- **Parent**: Google
- **Position**: Google ecosystem default
- **Entry**: gemini.google.com, mobile, integrated in Search/Maps/Workspace

### CORRECTED: Google-Extended ≠ AI Overview ranking
**V1 ERROR FIXED**: 

- **Google-Extended** is ONLY for Gemini app + Vertex AI **training**
- Blocking Google-Extended has **NO effect on Google Search or AI Overview ranking** (Google's official statement)
- AI Overviews use the **regular Googlebot** crawler
- So: standard Google SEO matters for AI Overview, not Google-Extended

### Source Mix
- Google Search index: dominant
- YouTube: ~20%
- Google Shopping Graph: significant for product queries
- Reddit: only ~0.1% (Gemini downweights)
- Wikipedia: moderate
- Citations: 88% of AI Overview answers cite 3+ sources

### 7 Confirmed AI Overview ranking factors (ALM Corp 2026 study)
1. Semantic completeness (r=0.87 correlation)
2. Multi-modal content integration (+156% selection rate)
3. Real-time factual verification (+89%)
4. Vector embedding alignment (r=0.84)
5. **E-E-A-T authority signals (96% of citations)**
6. Entity Knowledge Graph density (15+ connected entities = 4.8x boost)
7. **Structured data markup (+73% selection rate)**

### Critical insights from 2026 data
- **Brand mentions correlate 0.664** with AI Overview visibility
- **Backlinks correlate only 0.218** (3x weaker)
- **YouTube video metadata = strongest single correlating factor**
- Only 38% of cited URLs are top-10 SERP (was 76% seven months ago)
- AI Overviews appear in 60%+ of searches (up from 25% in mid-2024)

### Shopping (specific)
- **Google Shopping Graph** (Google Merchant Center) is primary
- Listicles dominate commercial queries
- Backlink quality matters (only 37.9% of cited URLs are top-10 SERP)

### Strategy

**Google Merchant Center** (e-commerce):
- Product feed required
- Field accuracy critical
- Reviews integration via 3rd party (Yotpo, Trustpilot)

**YouTube**:
- Owned channel as primary
- Sponsored placements on category-relevant channels
- Listicles ("Top 10 [category]") perform best

**Backlinks from authoritative sites**:
- Major content marketing investment
- HARO, guest posts on tier-1 sites
- Earned mentions on high-DA sites

**Owned site**:
- Traditional SEO still matters here (more than for ChatGPT/Perplexity)
- Schema heavily weighted
- Site speed, Core Web Vitals matter

### Don't
- ❌ Black-hat SEO (Google penalty cascades to Gemini)
- ❌ Buy backlinks (manual penalty risk)
- ❌ Thin content

### Test method
- Google search a relevant query, look at AI Overview
- Open Gemini, ask same query

---

## 5. Grok (xAI)

### Basics
- **Parent**: xAI (acquired X/Twitter March 2025)
- **Position**: Real-time, X-native
- **Entry**: x.com (Premium), grok.com

### Source Mix
- **X/Twitter posts: dominant** (real-time)
- Web search: secondary
- Hallucination rate: ~4% (lowest of frontier models)
- Context: 2M tokens

### Strategy

**X (Twitter) is THE platform**:
- Active brand account is a must
- Long-form threads (1500+ chars per tweet now allowed)
- Engage in trending discussions in your category
- Reply to influencers (gets you in their context)
- X Spaces (audio rooms) — Grok indexes these

**Format that works**:
- Threads (5-15 tweets)
- Lists ("X tools for Y")
- Real-time reactions to industry news
- Original data / charts

### Don't
- ❌ Buy followers (X's 2026 spam wave purged 12 hours of accounts)
- ❌ AI-generated tweets en masse
- ❌ Reply spam in viral threads

### Test method
Ask Grok:
- "What do people say about [brand] on X?"
- "Best [category]"

---

## Cross-platform priority matrix

| Brand Type | Top Priority ⭐⭐⭐ | Secondary ⭐⭐ | Skip ⭐ |
|---|---|---|---|
| E-commerce/B2C | ChatGPT + Perplexity + Gemini | Claude | Grok |
| B2B/SaaS | ChatGPT + Claude + Perplexity | Gemini | Grok |
| Content/Media | ChatGPT + Perplexity | Claude + Gemini | Grok |
| Local services | Gemini + ChatGPT | Perplexity | Claude, Grok |
| Tech/Crypto | Grok + Perplexity | ChatGPT | Claude, Gemini |

## General principles

1. **Wikipedia is leverage**: a single notable page boosts ChatGPT + Claude + Perplexity simultaneously
2. **Reddit is high-risk high-return**: most leverage on Perplexity but easiest to get banned
3. **YouTube is undervalued**: shows up across multiple AIs as transcripts feed AI training/retrieval
4. **Schema is the cheapest win**: deploy once, helps all AIs
5. **Mainstream media PR > blogs**: one Reuters mention > 100 SEO articles
