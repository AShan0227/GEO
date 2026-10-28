"""Customer connector requirements and readiness gates."""

from __future__ import annotations

import json
import csv
import io
from dataclasses import asdict, dataclass
from typing import Any, Literal, Mapping


ConnectorStatus = Literal["ready", "partial", "blocked"]
AccessMode = Literal["public", "read_only", "export_upload", "write_limited"]


@dataclass(frozen=True)
class CustomerConnector:
    connector_id: str
    name: str
    category: str
    access_mode: AccessMode
    reliability_tier: str
    required_permissions: tuple[str, ...]
    data_collected: tuple[str, ...]
    verification_checks: tuple[str, ...]
    fallback_without_access: str
    why_it_matters: str


@dataclass(frozen=True)
class ConnectorReadinessItem:
    connector_id: str
    name: str
    status: ConnectorStatus
    reason: str
    fallback: str


@dataclass(frozen=True)
class ConnectorReadinessReport:
    schema_version: str
    status: ConnectorStatus
    ready_count: int
    partial_count: int
    blocked_count: int
    items: tuple[ConnectorReadinessItem, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "status": self.status,
            "ready_count": self.ready_count,
            "partial_count": self.partial_count,
            "blocked_count": self.blocked_count,
            "items": [asdict(item) for item in self.items],
        }


@dataclass(frozen=True)
class ConnectorImportReport:
    connector_id: str
    status: ConnectorStatus
    row_count: int
    fields_present: tuple[str, ...]
    fields_missing: tuple[str, ...]
    normalized_records: tuple[dict[str, Any], ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": "hedgehog.connector_import.v1",
            "connector_id": self.connector_id,
            "status": self.status,
            "row_count": self.row_count,
            "fields_present": list(self.fields_present),
            "fields_missing": list(self.fields_missing),
            "normalized_records": [dict(item) for item in self.normalized_records],
        }


CUSTOMER_CONNECTORS: tuple[CustomerConnector, ...] = (
    CustomerConnector(
        connector_id="official_site",
        name="官网公开抓取",
        category="website",
        access_mode="public",
        reliability_tier="B",
        required_permissions=("official domain", "robots.txt allowed crawl", "sitemap URL when available"),
        data_collected=("HTML", "clean text", "canonical URL", "schema.org JSON-LD", "llms.txt", "robots.txt", "sitemap"),
        verification_checks=("crawlability", "AI bot allow/disallow", "canonical consistency", "schema completeness", "content hash"),
        fallback_without_access="manual URL upload and screenshot capture",
        why_it_matters="官网是实体、产品和事实的主信源；公开结构越清晰，AI 越容易理解和引用。",
    ),
    CustomerConnector(
        connector_id="cms",
        name="CMS/官网后台",
        category="cms",
        access_mode="read_only",
        reliability_tier="S",
        required_permissions=("read-only page/post access", "draft visibility if allowed", "media and metadata access"),
        data_collected=("published pages", "draft pages", "FAQ blocks", "metadata", "last modified time", "author/reviewer fields"),
        verification_checks=("published vs draft diff", "missing FAQ/schema", "outdated or contradictory claims", "noindex pages"),
        fallback_without_access="public crawl plus customer export spreadsheet",
        why_it_matters="很多 GEO 问题不是缺文章，而是官网结构、FAQ、实体事实和 schema 没有被整理成机器可读。",
    ),
    CustomerConnector(
        connector_id="search_console",
        name="Google Search Console",
        category="search",
        access_mode="read_only",
        reliability_tier="S",
        required_permissions=("verified property", "webmasters.readonly OAuth scope", "siteUrl/domain property"),
        data_collected=("queries", "pages", "clicks", "impressions", "CTR", "average position", "country", "device"),
        verification_checks=("indexed page coverage proxy", "query/page demand", "brand vs non-brand query split", "post-action trend"),
        fallback_without_access="manual Search Console export CSV",
        why_it_matters="它不能直接告诉 AI 排名，但能证明哪些页面/问题有真实搜索需求和入口表现。",
    ),
    CustomerConnector(
        connector_id="bing_webmaster",
        name="Bing Webmaster Tools / IndexNow",
        category="search",
        access_mode="read_only",
        reliability_tier="S",
        required_permissions=("verified Bing property", "Webmaster API key", "IndexNow key for submissions"),
        data_collected=("crawl issues", "index status", "submitted URLs", "quota", "sitemap state", "Bing-side diagnostics"),
        verification_checks=("Bingbot access", "fresh URL submission", "indexing issue", "crawl error trend"),
        fallback_without_access="manual Bing Webmaster export and IndexNow plugin setup confirmation",
        why_it_matters="Bing/IndexNow 是不少 AI 搜索和检索链路的重要近源信号，修它比盲目发内容更靠近入口。",
    ),
    CustomerConnector(
        connector_id="ga4",
        name="GA4",
        category="analytics",
        access_mode="read_only",
        reliability_tier="S",
        required_permissions=("GA4 property access", "Data API access", "agreed conversion events"),
        data_collected=("landing pages", "traffic source", "engagement", "events", "conversions", "revenue where available"),
        verification_checks=("high-conversion pages", "post-GEO action conversion lift", "content page engagement", "source quality"),
        fallback_without_access="manual GA4 exploration export CSV",
        why_it_matters="北极星是 AI 占有率和排序，但商业化要能证明哪些问题和页面带来成交或线索。",
    ),
    CustomerConnector(
        connector_id="server_logs",
        name="服务器/CDN 日志",
        category="logs",
        access_mode="export_upload",
        reliability_tier="S",
        required_permissions=("CSV/JSONL export", "bot user-agent retained", "PII redacted", "URL/status/timestamp fields"),
        data_collected=("bot user agent", "URL", "HTTP status", "timestamp", "cache status", "referrer", "country if available"),
        verification_checks=("AI bot crawl proof", "blocked bots", "404/5xx patterns", "crawl frequency after action"),
        fallback_without_access="Cloudflare/hosting dashboard screenshots plus public crawl",
        why_it_matters="这是判断 AI bot 是否真的能看到页面的最硬证据之一。",
    ),
    CustomerConnector(
        connector_id="product_feed",
        name="商品 feed / Merchant feed",
        category="commerce",
        access_mode="export_upload",
        reliability_tier="S",
        required_permissions=("feed URL or export", "field mapping", "price and availability owner", "variant/SKU policy"),
        data_collected=("id", "title", "description", "link", "image", "price", "availability", "brand", "GTIN/MPN", "category"),
        verification_checks=("required field coverage", "landing page consistency", "price/availability freshness", "SKU identity"),
        fallback_without_access="sample product spreadsheet and public product page crawl",
        why_it_matters="电商和本地服务的 AI 推荐经常依赖结构化商品/服务事实，feed 是比文章更直接的机器入口。",
    ),
    CustomerConnector(
        connector_id="publishing_channels",
        name="内容/第三方发布渠道",
        category="execution",
        access_mode="write_limited",
        reliability_tier="A",
        required_permissions=("publisher account", "approval owner", "brand-safe claim rules", "publish/revise/delete process"),
        data_collected=("published URL", "author", "publish time", "claim list", "review status", "revision log"),
        verification_checks=("claim consistency", "indexability", "citation suitability", "compliance review"),
        fallback_without_access="prepare drafts and handoff package only",
        why_it_matters="我们不是只给建议，要能执行信源建设；但所有可见内容必须有人审。",
    ),
)


def build_customer_connector_plan() -> dict[str, Any]:
    return {
        "schema_version": "geo.customer_connectors.v1",
        "principle": "客户权限不是为了多拿数据，而是为了把诊断从猜测变成可验证、可复测、可审计。",
        "connectors": [asdict(item) for item in CUSTOMER_CONNECTORS],
        "minimum_viable_access": (
            "official_site",
            "search_console",
            "bing_webmaster",
            "ga4",
            "server_logs",
            "product_feed",
        ),
        "closed_loop_rule": (
            "没有 Search Console/Bing/GA4/log/feed 时，可以做公开诊断和动作方案；但复测归因必须降级，"
            "不能说成确定性因果。"
        ),
    }


def assess_customer_connector_readiness(provided: Mapping[str, Any]) -> ConnectorReadinessReport:
    items: list[ConnectorReadinessItem] = []
    for connector in CUSTOMER_CONNECTORS:
        value = provided.get(connector.connector_id)
        if _has_value(value):
            status: ConnectorStatus = "ready"
            reason = "provided"
        elif connector.access_mode in {"public", "export_upload"}:
            status = "partial"
            reason = "can start with public crawl or manual export fallback"
        else:
            status = "blocked"
            reason = "requires customer permission for closed-loop verification"
        items.append(ConnectorReadinessItem(connector.connector_id, connector.name, status, reason, connector.fallback_without_access))

    ready_count = sum(1 for item in items if item.status == "ready")
    partial_count = sum(1 for item in items if item.status == "partial")
    blocked_count = sum(1 for item in items if item.status == "blocked")
    status: ConnectorStatus = "blocked" if blocked_count else ("partial" if partial_count else "ready")
    return ConnectorReadinessReport(
        schema_version="geo.customer_connector_readiness.v1",
        status=status,
        ready_count=ready_count,
        partial_count=partial_count,
        blocked_count=blocked_count,
        items=tuple(items),
    )


def generate_customer_connector_json() -> str:
    return json.dumps(build_customer_connector_plan(), ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def generate_customer_connector_markdown() -> str:
    plan = build_customer_connector_plan()
    lines = [
        "# GEO 客户权限与连接器清单",
        "",
        plan["principle"],
        "",
        "| 连接器 | 权限 | 证据等级 | 采集数据 | 验证点 | 无权限 fallback |",
        "|---|---|---|---|---|---|",
    ]
    for connector in CUSTOMER_CONNECTORS:
        lines.append(
            "| {name} | {mode} | {tier} | {data} | {checks} | {fallback} |".format(
                name=connector.name,
                mode=connector.access_mode,
                tier=connector.reliability_tier,
                data=", ".join(connector.data_collected),
                checks=", ".join(connector.verification_checks),
                fallback=connector.fallback_without_access,
            )
        )
    lines.extend(["", "## 闭环规则", "", f"- {plan['closed_loop_rule']}", ""])
    return "\n".join(lines)


def parse_search_console_csv(text: str) -> ConnectorImportReport:
    return _parse_csv_export(
        text,
        connector_id="search_console",
        required_fields=("query", "page", "clicks", "impressions", "ctr", "position"),
        aliases={"top queries": "query", "url": "page", "avg. position": "position", "average position": "position"},
    )


def parse_bing_webmaster_csv(text: str) -> ConnectorImportReport:
    return _parse_csv_export(
        text,
        connector_id="bing_webmaster",
        required_fields=("url", "clicks", "impressions", "ctr", "position"),
        aliases={"page": "url", "avg position": "position", "average position": "position"},
    )


def parse_ga4_csv(text: str) -> ConnectorImportReport:
    return _parse_csv_export(
        text,
        connector_id="ga4",
        required_fields=("landing page", "sessions", "engaged sessions", "conversions"),
        aliases={"landing_page": "landing page", "event count": "conversions", "key events": "conversions"},
    )


def parse_server_log_csv(text: str) -> ConnectorImportReport:
    return _parse_csv_export(
        text,
        connector_id="server_logs",
        required_fields=("timestamp", "url", "status", "user_agent"),
        aliases={"time": "timestamp", "uri": "url", "path": "url", "ua": "user_agent", "user-agent": "user_agent"},
    )


def parse_product_feed_csv(text: str) -> ConnectorImportReport:
    return _parse_csv_export(
        text,
        connector_id="product_feed",
        required_fields=("id", "title", "description", "link", "price", "availability", "brand"),
        aliases={"url": "link", "product_id": "id", "name": "title"},
    )


def _parse_csv_export(
    text: str,
    *,
    connector_id: str,
    required_fields: tuple[str, ...],
    aliases: Mapping[str, str],
) -> ConnectorImportReport:
    rows = list(csv.DictReader(io.StringIO(text.strip()))) if text.strip() else []
    normalized: list[dict[str, Any]] = []
    fieldnames = tuple(_normalize_header(item, aliases) for item in (rows[0].keys() if rows else ()))
    present = tuple(item for item in required_fields if item in fieldnames)
    missing = tuple(item for item in required_fields if item not in fieldnames)
    for row in rows:
        normalized_row = {_normalize_header(key, aliases): value for key, value in row.items()}
        normalized.append(normalized_row)
    status: ConnectorStatus = "ready" if not missing and rows else ("partial" if rows else "blocked")
    return ConnectorImportReport(
        connector_id=connector_id,
        status=status,
        row_count=len(rows),
        fields_present=present,
        fields_missing=missing,
        normalized_records=tuple(normalized),
    )


def _normalize_header(value: str, aliases: Mapping[str, str]) -> str:
    normalized = value.strip().lower().replace("_", " ")
    return aliases.get(normalized, normalized)


def _has_value(value: Any) -> bool:
    if value is None:
        return False
    if isinstance(value, str):
        return bool(value.strip())
    if isinstance(value, (list, tuple, set, dict)):
        return bool(value)
    return True
