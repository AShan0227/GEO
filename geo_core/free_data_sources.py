"""Free and low-cost public data source strategy for GEO sampling."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from typing import Any, Literal, Mapping


CostModel = Literal["free", "free_with_verified_account", "self_hosted", "paid_optional"]
SourceUse = Literal["candidate_discovery", "corroboration", "first_party_verification", "historical_context"]


@dataclass(frozen=True)
class PublicDataSource:
    source_id: str
    name: str
    cost_model: CostModel
    reliability_tier: str
    freshness: str
    source_use: SourceUse
    access_requirements: tuple[str, ...]
    best_for: tuple[str, ...]
    limitations: tuple[str, ...]
    implementation_notes: tuple[str, ...]


@dataclass(frozen=True)
class PublicDataSourcePlan:
    schema_version: str
    conclusion: str
    sources: tuple[PublicDataSource, ...]
    recommended_stack: tuple[str, ...]
    escalation_rules: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "conclusion": self.conclusion,
            "sources": [asdict(item) for item in self.sources],
            "recommended_stack": list(self.recommended_stack),
            "escalation_rules": list(self.escalation_rules),
        }


DEFAULT_PUBLIC_DATA_SOURCES: tuple[PublicDataSource, ...] = (
    PublicDataSource(
        source_id="common_crawl",
        name="Common Crawl URL index and WARC/WET data",
        cost_model="free",
        reliability_tier="B",
        freshness="archive-level; not real-time",
        source_use="historical_context",
        access_requirements=("domain or URL pattern", "HTTP/S3 access", "bulk jobs must respect Common Crawl guidance"),
        best_for=("finding historical public mentions", "checking whether a source has been crawlable", "low-cost backlink/source discovery"),
        limitations=("not live SERP", "coverage is incomplete", "large WARC data needs batch processing"),
        implementation_notes=("query CDX index by domain", "fetch WET/WARC only for candidate URLs", "hash every fetched artifact"),
    ),
    PublicDataSource(
        source_id="searxng_self_hosted",
        name="Self-hosted SearXNG metasearch",
        cost_model="self_hosted",
        reliability_tier="C",
        freshness="near-live but upstream-dependent",
        source_use="candidate_discovery",
        access_requirements=("self-hosted instance", "rate limits", "upstream engine policy review"),
        best_for=("free candidate discovery", "query expansion", "backup when paid SERP API is unavailable"),
        limitations=("not official SERP evidence", "upstream engines can throttle", "ranking order may differ from real Google/Bing"),
        implementation_notes=("store upstream engine list", "separate SearXNG results from official SERP metrics", "use only as leads"),
    ),
    PublicDataSource(
        source_id="official_site_sitemap",
        name="Official site sitemap, robots.txt, and public crawl",
        cost_model="free",
        reliability_tier="B",
        freshness="current if site is reachable",
        source_use="corroboration",
        access_requirements=("official domain", "robots.txt compliance", "sitemap URL when available"),
        best_for=("AI-native surface validation", "schema and FAQ discovery", "brand fact verification"),
        limitations=("public pages may miss CMS drafts or noindex pages", "dynamic pages may need browser capture"),
        implementation_notes=("respect robots.txt", "store raw HTML, clean text, headers, canonical URL, and content hash"),
    ),
    PublicDataSource(
        source_id="wordpress_public_rest",
        name="WordPress public REST API",
        cost_model="free",
        reliability_tier="B",
        freshness="current public CMS state",
        source_use="corroboration",
        access_requirements=("WordPress site with REST API enabled", "public endpoint access"),
        best_for=("posts and pages inventory", "FAQ/article extraction", "last modified timestamps"),
        limitations=("private content and custom fields require authentication", "some sites disable REST access"),
        implementation_notes=("probe /wp-json/wp/v2/posts and /pages", "fall back to sitemap crawl"),
    ),
    PublicDataSource(
        source_id="google_search_console",
        name="Google Search Console API",
        cost_model="free_with_verified_account",
        reliability_tier="S",
        freshness="delayed first-party search performance",
        source_use="first_party_verification",
        access_requirements=("verified property", "OAuth read-only scope", "site URL or domain property"),
        best_for=("query/page impressions", "average position", "indexing and search visibility trend"),
        limitations=("requires customer permission", "API returns top rows rather than every possible row"),
        implementation_notes=("request read-only access", "store query/page/date/device/country dimensions", "do not mix with AI ranking metrics"),
    ),
    PublicDataSource(
        source_id="bing_webmaster_indexnow",
        name="Bing Webmaster Tools and IndexNow",
        cost_model="free_with_verified_account",
        reliability_tier="S",
        freshness="near-live for submissions; delayed for reports",
        source_use="first_party_verification",
        access_requirements=("verified Bing Webmaster property", "API key", "IndexNow key for URL submission"),
        best_for=("Bing indexability", "crawl issues", "URL submission", "Bing-side source diagnostics"),
        limitations=("requires customer permission", "Bing data does not equal every AI platform's source set"),
        implementation_notes=("use IndexNow for changed URLs", "store quota and submission response", "separate submit action from ranking outcome"),
    ),
    PublicDataSource(
        source_id="ga4_data_api",
        name="Google Analytics 4 Data API",
        cost_model="free_with_verified_account",
        reliability_tier="S",
        freshness="analytics processing delay",
        source_use="first_party_verification",
        access_requirements=("GA4 property access", "OAuth or service account", "agreed event names"),
        best_for=("conversion pages", "engagement by landing page", "post-action business impact"),
        limitations=("not an AI citation source", "privacy thresholds and aggregation can hide long-tail data"),
        implementation_notes=("use pagePath/pageReferrer/sessionSource dimensions", "map AI actions to landing pages and conversion events"),
    ),
    PublicDataSource(
        source_id="server_cdn_logs",
        name="Server or CDN log export",
        cost_model="free_with_verified_account",
        reliability_tier="S",
        freshness="customer-controlled export cadence",
        source_use="first_party_verification",
        access_requirements=("log export", "bot user-agent policy", "PII redaction"),
        best_for=("AI bot access proof", "crawl frequency", "blocked bot diagnosis"),
        limitations=("requires infra permission", "logs must be privacy-cleaned before upload"),
        implementation_notes=("accept CSV/JSONL upload", "hash raw file", "extract bot, URL, status, timestamp, referrer"),
    ),
    PublicDataSource(
        source_id="product_feed_url",
        name="Merchant/product feed URL or export",
        cost_model="free_with_verified_account",
        reliability_tier="S",
        freshness="feed refresh cadence",
        source_use="first_party_verification",
        access_requirements=("feed URL or export", "field mapping", "price/availability owner"),
        best_for=("AI shopping and product recommendation surfaces", "SKU facts", "price/availability consistency"),
        limitations=("feed quality varies", "some feeds omit FAQ, reviews, or comparison facts"),
        implementation_notes=("validate id/title/description/link/image/price/availability/brand/gtin where relevant", "diff feed over time"),
    ),
)


def build_free_public_data_source_plan() -> PublicDataSourcePlan:
    return PublicDataSourcePlan(
        schema_version="geo.free_public_data_sources.v1",
        conclusion=(
            "Free sources can support discovery and many verification steps, but free live SERP coverage is not reliable enough "
            "to be the only commercial measurement layer. Use free sources as the base, then add paid SERP APIs only where live "
            "rank/citation precision matters."
        ),
        sources=DEFAULT_PUBLIC_DATA_SOURCES,
        recommended_stack=(
            "Start every project with official-site crawl, sitemap, robots.txt, schema, and product/feed extraction.",
            "Use Common Crawl for historical mentions and source discovery.",
            "Use self-hosted SearXNG only for candidate discovery, not final ranking evidence.",
            "Ask customers for free first-party systems: Search Console, Bing Webmaster, GA4, server/CDN logs, CMS/feed exports.",
            "Escalate to paid SERP/search APIs only for live competitive rank, large-volume monitoring, or sales-critical accounts.",
        ),
        escalation_rules=(
            "If a source affects customer-facing ranking claims, require S/A/B evidence and raw artifact storage.",
            "If SearXNG or informal search finds a candidate, crawl and hash the candidate page before diagnosis.",
            "If live SERP ordering is part of the report, mark free-source-only results as directional unless verified by official or paid SERP data.",
            "If customer first-party access is missing, downgrade closed-loop confidence and keep actions in mechanism-supported attribution.",
        ),
    )


def assess_public_data_source_stack(provided: Mapping[str, Any]) -> dict[str, Any]:
    plan = build_free_public_data_source_plan()
    available: list[str] = []
    missing: list[str] = []
    for source in plan.sources:
        if _has_value(provided.get(source.source_id)):
            available.append(source.source_id)
        else:
            missing.append(source.source_id)

    has_first_party = any(source_id in available for source_id in ("google_search_console", "bing_webmaster_indexnow", "ga4_data_api", "server_cdn_logs", "product_feed_url"))
    has_discovery = any(source_id in available for source_id in ("common_crawl", "searxng_self_hosted", "official_site_sitemap"))
    status = "ready" if has_first_party and has_discovery else ("partial" if has_discovery or has_first_party else "blocked")
    return {
        "schema_version": "geo.free_public_data_sources_readiness.v1",
        "status": status,
        "available_sources": available,
        "missing_sources": missing,
        "confidence_note": _confidence_note(has_discovery=has_discovery, has_first_party=has_first_party),
    }


def generate_free_public_data_sources_json(plan: PublicDataSourcePlan | None = None) -> str:
    plan = plan or build_free_public_data_source_plan()
    return json.dumps(plan.to_dict(), ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def generate_free_public_data_sources_markdown(plan: PublicDataSourcePlan | None = None) -> str:
    plan = plan or build_free_public_data_source_plan()
    lines = [
        "# GEO 免费搜索与公开数据源方案",
        "",
        plan.conclusion,
        "",
        "| 数据源 | 成本 | 证据等级 | 用途 | 局限 |",
        "|---|---|---|---|---|",
    ]
    for source in plan.sources:
        lines.append(
            f"| {source.name} | {source.cost_model} | {source.reliability_tier} | {', '.join(source.best_for)} | {', '.join(source.limitations)} |"
        )
    lines.extend(["", "## 推荐组合", ""])
    lines.extend(f"- {item}" for item in plan.recommended_stack)
    lines.extend(["", "## 升级付费 API 的触发条件", ""])
    lines.extend(f"- {item}" for item in plan.escalation_rules)
    lines.append("")
    return "\n".join(lines)


def _confidence_note(*, has_discovery: bool, has_first_party: bool) -> str:
    if has_discovery and has_first_party:
        return "free/open stack can support directional discovery plus first-party verification"
    if has_first_party:
        return "first-party verification is available, but public candidate discovery is thin"
    if has_discovery:
        return "public discovery is available, but closed-loop verification is weak without customer data"
    return "no stable free/public data source has been configured"


def _has_value(value: Any) -> bool:
    if value is None:
        return False
    if isinstance(value, str):
        return bool(value.strip())
    if isinstance(value, (list, tuple, set, dict)):
        return bool(value)
    return True
