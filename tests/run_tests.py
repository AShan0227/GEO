#!/usr/bin/env python3
"""
KK Self-test runner.

Validates all deploy templates and knowledge files for technical correctness.
Run with: python3 tests/run_tests.py

This is the "static" test suite. For "dynamic" testing (does AI actually cite us?),
see tests/scenarios.md and the post-deployment verification protocol.
"""
import json
import csv
import re
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DEPLOY = REPO_ROOT / "templates" / "deploy"
CONTENT = REPO_ROOT / "templates" / "content"
KNOWLEDGE = REPO_ROOT / "knowledge"
WORKFLOWS = REPO_ROOT / "workflows"
GOVERNANCE = REPO_ROOT / "governance"

passed = 0
failed = 0
warnings = 0


def check(name, condition, message="", warning=False):
    global passed, failed, warnings
    icon = "⚠️ " if warning else ("✅" if condition else "❌")
    if condition:
        passed += 1
    elif warning:
        warnings += 1
    else:
        failed += 1
    print(f"{icon} {name}: {message}" if message else f"{icon} {name}")


def test_schema_files():
    """All JSON-LD templates must parse and have required schema.org fields."""
    print("\n=== Schema.org JSON-LD Templates ===")

    required_by_type = {
        'Organization': ['name', 'url', 'logo'],
        'Product': ['name', 'image', 'description', 'brand', 'offers'],
        'FAQPage': ['mainEntity'],
        'Article': ['headline', 'author', 'publisher', 'datePublished'],
    }

    for f in DEPLOY.glob("schema-*.json"):
        try:
            with open(f) as fp:
                data = json.load(fp)
            if '_kk_instructions' in data:
                del data['_kk_instructions']

            check(f"{f.name} parses as JSON", True)
            check(f"{f.name} has @context", '@context' in data)
            check(f"{f.name} has @type", '@type' in data)

            t = data.get('@type')
            if t in required_by_type:
                missing = [r for r in required_by_type[t] if r not in data]
                check(f"{f.name} has required {t} fields", not missing,
                      f"missing: {missing}" if missing else "")

                if t == 'Product':
                    offers = data.get('offers', {})
                    for req in ['price', 'priceCurrency', 'availability']:
                        check(f"{f.name} offers.{req}", req in offers)
        except json.JSONDecodeError as e:
            check(f"{f.name} parses as JSON", False, str(e))


def test_robots_txt():
    """robots.txt must list all major AI crawlers and have valid syntax."""
    print("\n=== robots.txt ===")

    with open(DEPLOY / "robots.txt") as f:
        content = f.read()

    expected_bots = [
        'GPTBot', 'OAI-SearchBot', 'ChatGPT-User',
        'ClaudeBot', 'Claude-User', 'Claude-SearchBot',
        'PerplexityBot', 'Perplexity-User',
        'Googlebot', 'Google-Extended',
        'bingbot', 'Baiduspider', 'Bytespider',
        'Applebot', 'CCBot',
    ]

    for bot in expected_bots:
        check(f"robots.txt mentions {bot}", bot in content)

    check("robots.txt has Sitemap", 'Sitemap:' in content)


def test_llms_txt():
    """llms.txt must follow proposed spec format."""
    print("\n=== llms.txt ===")

    with open(DEPLOY / "llms.txt") as f:
        content = f.read()

    lines = content.split('\n')
    check("llms.txt starts with H1", lines[0].startswith('# '))
    check("llms.txt has summary block", any(l.startswith('>') for l in lines[:10]))
    check("llms.txt has section headers (##)", any(l.startswith('## ') for l in lines))


def test_ai_txt():
    """ai.txt must have core fields per emerging spec."""
    print("\n=== .well-known/ai.txt ===")

    with open(DEPLOY / "ai.txt") as f:
        content = f.read()

    expected_fields = ['Contact:', 'Allow-Training', 'Canonical-Name', 'Canonical-URL', 'LLMs-TXT']
    for field in expected_fields:
        check(f"ai.txt has {field}", field in content)


def test_openai_commerce_feed():
    """OpenAI Commerce Feed must be valid JSONL with required fields per OpenAI spec."""
    print("\n=== OpenAI Commerce Feed ===")

    with open(DEPLOY / "openai-commerce-feed.jsonl") as f:
        lines = [l.strip() for l in f if l.strip()]

    check(f"openai-commerce-feed has {len(lines)} lines", len(lines) >= 2)

    # First line should be instructions
    try:
        instructions = json.loads(lines[0])
        check("openai-commerce-feed line 1 is instructions", '_kk_instructions' in instructions)
    except json.JSONDecodeError as e:
        check("openai-commerce-feed line 1 parses", False, str(e))

    # Subsequent lines should be valid feed entries
    for i, line in enumerate(lines[1:], start=2):
        try:
            obj = json.loads(line)
            for req in ['feed_id', 'account_id', 'target_merchant', 'target_country', 'products']:
                check(f"openai-commerce-feed line {i} has {req}", req in obj)
            for p in obj.get('products', []):
                check(f"openai-commerce-feed line {i} product has id", 'id' in p)
                check(f"openai-commerce-feed line {i} product has variants", 'variants' in p)
                for v in p.get('variants', []):
                    check(f"openai-commerce-feed line {i} variant has id+title",
                          'id' in v and 'title' in v)
        except json.JSONDecodeError as e:
            check(f"openai-commerce-feed line {i} parses", False, str(e))


def test_merchant_feeds():
    """Bing and Google Merchant Center feeds must have core required fields."""
    print("\n=== Merchant Feeds ===")

    bing_required = ['id', 'title', 'description', 'link', 'image_link', 'price', 'availability', 'brand', 'gtin']
    google_required = ['id', 'title', 'description', 'link', 'image_link', 'price', 'availability', 'brand']

    with open(DEPLOY / "bing-merchant-feed.csv") as f:
        bing_headers = next(csv.reader(f))

    for req in bing_required:
        check(f"bing-merchant-feed has {req}", req in bing_headers)

    with open(DEPLOY / "google-merchant-feed.csv") as f:
        google_headers = next(csv.reader(f))

    for req in google_required:
        check(f"google-merchant-feed has {req}", req in google_headers)


def test_knowledge_base():
    """Knowledge base files must exist and be substantial."""
    print("\n=== Knowledge Base ===")

    expected = [
        ('ai-entries-domestic.md', 5000),
        ('ai-entries-overseas.md', 5000),
        ('platforms-domestic.md', 5000),
        ('platforms-overseas.md', 5000),
        ('compliance-domestic.md', 3000),
        ('compliance-overseas.md', 3000),
        ('ranking-signals.md', 5000),
    ]

    for fname, min_size in expected:
        path = KNOWLEDGE / fname
        if path.exists():
            size = path.stat().st_size
            check(f"{fname} exists and is substantial", size >= min_size,
                  f"{size} bytes (min {min_size})")
        else:
            check(f"{fname} exists", False, "FILE MISSING")


def test_workflows():
    """All workflow files must exist."""
    print("\n=== Workflows ===")

    expected = ['00-quickstart.md', '01-init.md', '02-diagnose.md', '03-deploy.md', '04-strategy.md', '05-compliance.md', '06-automate.md']

    for f in expected:
        path = WORKFLOWS / f
        check(f"{f} exists", path.exists())


def test_case_studies():
    """Case studies framework must be in place."""
    print("\n=== Case Studies ===")

    cs_root = REPO_ROOT / "case-studies"

    expected_files = [
        cs_root / "README.md",
        cs_root / "multi-brand-design.md",
        cs_root / "competitive-intel.md",
        cs_root / "kk-on-kk" / "brand.yaml",
        cs_root / "kk-on-kk" / "30-day-plan.md",
        cs_root / "kk-on-kk" / "day-0" / "baseline-report.md",
        cs_root / "kk-on-kk" / "day-0" / "raw-searches.md",
        cs_root / "kk-on-kk" / "day-0" / "competitive-baseline.md",
        cs_root / "kk-on-kk" / "launch" / "show-hn.md",
        cs_root / "kk-on-kk" / "launch" / "jike.md",
        cs_root / "kk-on-kk" / "launch" / "zhihu.md",
        cs_root / "templates" / "ecommerce-zh.yaml",
        cs_root / "templates" / "ecommerce-en.yaml",
        cs_root / "templates" / "saas-b2b.yaml",
        cs_root / "templates" / "content-creator.yaml",
        cs_root / "templates" / "local-service.yaml",
        cs_root / "seed-users" / "recruitment-post.md",
        cs_root / "seed-users" / "github-issue-template.md",
        # Real seed user data (V1.3)
        cs_root / "seed-001-huohuotu" / "brand.yaml",
        cs_root / "seed-001-huohuotu" / "public-fact-sheet.md",
        cs_root / "seed-001-huohuotu" / "deploy-readiness.md",
        cs_root / "seed-001-huohuotu" / "strategy-map.md",
        cs_root / "seed-001-huohuotu" / "compliance-checklist.md",
        cs_root / "seed-001-huohuotu" / "day-0" / "baseline-report.md",
        cs_root / "seed-001-huohuotu" / "day-0" / "raw-searches.md",
        cs_root / "seed-001-huohuotu" / "day-0" / "ai-app-test-sheet.md",
        cs_root / "seed-002-if-fruit-wine" / "brand.yaml",
        cs_root / "seed-002-if-fruit-wine" / "public-fact-sheet.md",
        cs_root / "seed-002-if-fruit-wine" / "deploy-readiness.md",
        cs_root / "seed-002-if-fruit-wine" / "strategy-map.md",
        cs_root / "seed-002-if-fruit-wine" / "compliance-checklist.md",
        cs_root / "seed-002-if-fruit-wine" / "day-0" / "baseline-report.md",
        cs_root / "seed-002-if-fruit-wine" / "day-0" / "raw-searches.md",
        cs_root / "seed-002-if-fruit-wine" / "day-0" / "ai-app-test-sheet.md",
        cs_root / "seed-002-if-fruit-wine" / "optimization-runs" / "run-001-if-fruit-wine.md",
        cs_root / "seed-002-if-fruit-wine" / "day-7" / "ai-search-ranking-retake.md",
        cs_root / "seed-002-if-fruit-wine" / "day-14" / "ai-search-ranking-retake.md",
        cs_root / "seed-002-if-fruit-wine" / "content-drafts" / "README.md",
        cs_root / "seed-002-if-fruit-wine" / "content-drafts" / "taobao-faq.md",
        cs_root / "seed-002-if-fruit-wine" / "content-drafts" / "douyin-scripts.md",
        cs_root / "seed-002-if-fruit-wine" / "content-drafts" / "xiaohongshu-notes.md",
        cs_root / "seed-002-if-fruit-wine" / "content-drafts" / "wechat-zhihu-longform.md",
        cs_root / "seed-002-if-fruit-wine" / "content-drafts" / "publish-preflight.md",
        cs_root / "seed-003-pudu-robotics" / "brand.yaml",
        cs_root / "seed-003-pudu-robotics" / "public-fact-sheet.md",
        cs_root / "seed-003-pudu-robotics" / "deploy-readiness.md",
        cs_root / "seed-003-pudu-robotics" / "strategy-map.md",
        cs_root / "seed-003-pudu-robotics" / "compliance-checklist.md",
        cs_root / "seed-003-pudu-robotics" / "day-0" / "baseline-report.md",
        cs_root / "seed-003-pudu-robotics" / "day-0" / "raw-searches.md",
        cs_root / "seed-003-pudu-robotics" / "day-0" / "ai-app-test-sheet.md",
    ]

    for path in expected_files:
        check(f"{path.relative_to(REPO_ROOT)} exists", path.exists())


def test_automation_matrix():
    """V2 automation matrix must exist."""
    print("\n=== Automation Matrix (V2 Preview) ===")

    matrix = REPO_ROOT / "knowledge" / "automation-matrix.md"
    check("automation-matrix.md exists", matrix.exists())

    ingestion = REPO_ROOT / "knowledge" / "ai-ingestion-mechanisms.md"
    check("ai-ingestion-mechanisms.md exists", ingestion.exists())


def test_strategy_doc():
    """STRATEGY.md must exist (the open source strategy conclusion)."""
    print("\n=== Strategy Doc ===")
    check("STRATEGY.md exists", (REPO_ROOT / "STRATEGY.md").exists())


def test_governance_harness():
    """Product governance contracts must be complete and traceable."""
    print("\n=== Product Governance Harness ===")

    registry = GOVERNANCE / "registry.json"
    checker = GOVERNANCE / "check_governance.py"
    readme = GOVERNANCE / "README.md"

    check("governance/README.md exists", readme.exists())
    check("governance/registry.json exists", registry.exists())
    check("governance/check_governance.py exists", checker.exists())

    if registry.exists() and checker.exists():
        result = subprocess.run(
            [sys.executable, str(checker), "--registry", str(registry), "--json"],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        passed_governance = result.returncode == 0
        check("governance harness passes", passed_governance,
              result.stderr.strip() or result.stdout.strip())


def test_core_unit_tests():
    """Core GEO modules must pass offline unit tests."""
    print("\n=== Core GEO Unit Tests ===")

    result = subprocess.run(
        [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-p", "test_*.py"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    output = (result.stdout + "\n" + result.stderr).strip()
    check("geo_core unit tests pass", result.returncode == 0, output)


def test_v2_development():
    """V2 development specs must exist."""
    print("\n=== V2 Development ===")

    v2_root = REPO_ROOT / "v2-development"

    expected = [
        v2_root / "README.md",
        v2_root / "shopify-mcp" / "setup.md",
        v2_root / "shopify-mcp" / "workflows.md",
        v2_root / "shopify-mcp" / "examples.md",
    ]

    for path in expected:
        check(f"{path.relative_to(REPO_ROOT)} exists", path.exists())


def test_content_templates():
    """All platform templates must exist."""
    print("\n=== Content Templates ===")

    expected = [
        'wechat-article.md', 'zhihu-answer.md', 'douyin-script.md', 'xiaohongshu-note.md',
        'baijiahao-article.md', 'reddit-discussion.md', 'youtube-script.md', 'x-thread.md',
        'wikipedia-page.md', 'medium-article.md', 'owned-blog-pillar.md',
    ]

    for f in expected:
        check(f"{f} exists", (CONTENT / f).exists())


def test_skill_md():
    """SKILL.md must have proper frontmatter."""
    print("\n=== SKILL.md ===")

    with open(REPO_ROOT / "SKILL.md") as f:
        content = f.read()

    check("SKILL.md has frontmatter", content.startswith('---'))
    check("SKILL.md has name", re.search(r'^name:\s*kk', content, re.MULTILINE))
    check("SKILL.md has description", re.search(r'^description:', content, re.MULTILINE))
    check("SKILL.md mentions all 5 phases", all(
        f"Phase {i}" in content for i in range(1, 6)
    ))


def main():
    print(f"KK Self-test Runner")
    print(f"Repo: {REPO_ROOT}")
    print("=" * 60)

    test_schema_files()
    test_robots_txt()
    test_llms_txt()
    test_ai_txt()
    test_openai_commerce_feed()
    test_merchant_feeds()
    test_knowledge_base()
    test_workflows()
    test_content_templates()
    test_skill_md()
    test_case_studies()
    test_automation_matrix()
    test_v2_development()
    test_strategy_doc()
    test_governance_harness()
    test_core_unit_tests()

    print("\n" + "=" * 60)
    print(f"PASSED: {passed}")
    print(f"FAILED: {failed}")
    print(f"WARNINGS: {warnings}")
    print("=" * 60)

    sys.exit(0 if failed == 0 else 1)


if __name__ == "__main__":
    main()
