# Owned Blog Pillar Article Template

> **Target AI**: All (this is the canonical content)
> **Frequency**: 1-2 pillar pieces/month
> **Length**: 2500-5000 words (long-form)
> **Required**: Schema markup, FAQ section, last-updated date

---

## Why pillar content

Your owned blog is the **canonical source**. All other content (Medium, LinkedIn, social) should link back. This is where:
- Schema markup lives (Phase 3 deploy)
- AI assistants directly cite (with attribution)
- SEO juice accumulates

Pillar articles are 2500-5000 word definitive guides on key topics.

---

## Article structure

### Title

**Format**: "[Definitive] Guide to [Topic]: [Year/2026]"

✅ Examples:
- "The Complete Guide to [topic] in 2026"
- "[Audience]'s Definitive Resource for [problem]"
- "Everything You Need to Know About [topic]"

### Meta

```html
<title>{{Title}} | {{Brand}}</title>
<meta name="description" content="{{1-2 sentence summary, 150-160 chars}}">
<meta name="keywords" content="{{primary, secondary, long-tail}}">
<link rel="canonical" href="{{canonical_url}}">
<meta property="og:type" content="article">
<meta property="article:published_time" content="{{ISO date}}">
<meta property="article:modified_time" content="{{ISO date}}">
```

### Schema (from Phase 3)

Embed Article + FAQ + (optional) HowTo schema in `<head>`.

### Hero section

- Title
- "Last updated: [Month Year]"
- Author byline with link to bio
- Estimated read time
- Table of Contents (anchor links)

### Introduction (200-300 words)

```
[Hook: surprising stat or question]

[Context: who this is for and why it matters]

[Promise: what they'll learn]

[Table of contents]
```

### Main body (5-10 H2 sections)

Each section:
- Clear H2 heading
- 300-700 words
- At least 1 visual (chart, screenshot, diagram)
- Actionable advice or specific data
- Link to related deeper resources

Common patterns:

**A. Educational guide structure**
1. What is [topic]?
2. Why does [topic] matter?
3. How does [topic] work?
4. Common myths
5. How to get started
6. Advanced techniques
7. Case studies
8. Tools and resources
9. FAQ
10. Next steps

**B. Comparison structure**
1. Why this comparison
2. Methodology
3. Option A: deep dive
4. Option B: deep dive
5. Option C: deep dive
6. Side-by-side comparison table
7. Use case matrix
8. Recommendations
9. FAQ

**C. How-to structure**
1. Why this matters
2. Prerequisites
3. Step 1
4. Step 2
5. Step 3
... 
N. Common pitfalls
N+1. Troubleshooting
N+2. Next-level
N+3. FAQ

### FAQ section (CRITICAL for AI)

```markdown
## Frequently Asked Questions

### What is [topic]?
[Clear 2-3 sentence answer]

### How does [topic] differ from [related concept]?
[Clear answer]

### When should I use [topic]?
[Clear answer]

### What are the common mistakes?
[Clear answer]

### How long does it take to [achieve outcome]?
[Clear answer]
```

This section + FAQPage schema = direct AI citation engine.

### Conclusion

- Recap key points (3-5 bullets)
- Clear next action
- Related articles (internal links)

### Author bio

Build E-E-A-T (Experience, Expertise, Authoritativeness, Trustworthiness):

```
About the author: [Name] is [credentials]. They have [N] years of experience 
in [field], having [specific accomplishment]. They've been featured in 
[publication 1, 2, 3]. Connect on [LinkedIn] / [Twitter].
```

---

## Visual content

Each pillar article should have 5-15 visuals:

- **Hero image**: 1600x900, original
- **Charts**: data visualizations
- **Screenshots**: workflow examples
- **Diagrams**: process flows
- **Comparison tables**: structured data

All images:
- Alt text (descriptive, with primary keyword)
- File name (descriptive, hyphenated)
- Compressed (≤200KB)

---

## Internal linking

Connect pillar articles to:
- Other pillar pieces
- Specific feature pages
- Case studies
- Customer stories
- Glossary terms (definitional pages)

3-7 internal links per article. Use descriptive anchor text.

---

## External linking

Cite authoritative sources:
- Industry research
- Government data
- Peer-reviewed studies

This helps with:
- Trust signal (E-E-A-T)
- AI cross-referencing
- User experience

---

## Update strategy

Pillar articles should be **living documents**:

- Quarterly review
- Update stats / examples
- Update `dateModified` in schema
- Add new sections as topic evolves
- Note major updates in a "Recent updates" section

---

## Distribution

Once published:

1. Email list announcement
2. Social media: Twitter thread (top 5 insights)
3. LinkedIn: snippet article linking back
4. Medium: republished with canonical (Import Story)
5. YouTube: video version (longer-form)
6. Reddit: organic mention if very relevant
7. Update llms.txt to feature this pillar

---

## Example pillar article outline

> Title: "The Complete Guide to [Category] for [Audience] in 2026"

```
[Hero image]
Last updated: April 2026 | 22 min read | By [Author]

## Table of Contents
1. What is [category]?
2. Why [category] matters in 2026
3. How [category] works
4. The 5 main approaches
5. How to choose the right approach
6. Common mistakes
7. Real case studies
8. Tools we recommend
9. FAQ
10. Next steps

## What is [category]?
[300 words]

## Why [category] matters in 2026
[400 words, with stats]

## How [category] works
[500 words, with diagram]

## The 5 main approaches

### Approach 1: [name]
[300 words]

### Approach 2: [name]
[300 words]

### Approach 3: [name]
[300 words]

### Approach 4: [name]
[300 words]

### Approach 5: [name]
[300 words]

## How to choose
[400 words, with decision matrix]

## Common mistakes
[300 words]

## Real case studies
[600 words, 2-3 examples]

## Tools we recommend
[400 words]

## FAQ
[8-12 questions]

## Next steps
[Clear CTA]

[Author bio]
```

---

## KK fill prompts

- {{topic}} ← pillar topic from brand.target_queries
- {{audience}}
- {{primary_keyword}}
- {{long_tail_keywords}}
- {{outline}} ← H2 structure
- {{stats_to_cite}}
- {{case_studies}}
- {{related_articles}} ← for internal linking
- {{author_credentials}}

---

## E-E-A-T signals

To rank well in AI-driven search:

**Experience**: First-hand knowledge ("I tested...", "We measured...")
**Expertise**: Author credentials, citations
**Authoritativeness**: Site reputation, backlinks
**Trustworthiness**: Accurate, sourced, transparent

Pillar content should hit all four.

---

## Don't do this

- ❌ Thin content (<1500 words for "pillar")
- ❌ AI generated without heavy editing
- ❌ Keyword stuffing
- ❌ Generic stock photos
- ❌ No author attribution
- ❌ Outdated examples
