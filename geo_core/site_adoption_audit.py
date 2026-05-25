"""Offline Site Adoption Audit checks for AI crawler readiness.

The audit is intentionally evidence-first: it reports what can be seen in
robots.txt, sitemap XML, JSON-LD, and static HTML snapshots. It does not infer
trust, ranking impact, or live crawl behavior without evidence.
"""

from __future__ import annotations

from dataclasses import dataclass
from html.parser import HTMLParser
import json
import re
from typing import Any, Iterable
from urllib.parse import urlparse
import xml.etree.ElementTree as ET


AI_BOTS = (
    "GPTBot",
    "OAI-SearchBot",
    "ChatGPT-User",
    "ClaudeBot",
    "Claude-SearchBot",
    "PerplexityBot",
    "Perplexity-User",
    "Googlebot",
    "Google-Extended",
    "bingbot",
)

SCHEMA_REQUIRED_FIELDS = {
    "Organization": ("name", "url"),
    "Product": ("name", "description", "brand", "offers"),
    "FAQPage": ("mainEntity",),
    "Article": ("headline", "author", "datePublished"),
}

SEVERITY_WEIGHTS = {"info": 0, "low": 5, "medium": 12, "high": 24, "critical": 40}


@dataclass(frozen=True)
class PageSnapshot:
    """A static HTML page snapshot gathered outside this offline auditor."""

    url: str
    html: str


@dataclass(frozen=True)
class EvidenceSpan:
    """Exact observed evidence behind an audit finding."""

    source_type: str
    source: str
    message: str
    line: int | None = None
    snippet: str | None = None


@dataclass(frozen=True)
class ExtractabilityIssue:
    """A crawler-readiness issue with evidence and an actionable next step."""

    code: str
    severity: str
    message: str
    evidence: tuple[EvidenceSpan, ...]
    action: str


@dataclass(frozen=True)
class CrawlResult:
    """Offline crawl policy and sitemap observations."""

    robots_present: bool
    sitemap_present: bool
    sitemap_urls: tuple[str, ...]
    allowed_ai_bots: tuple[str, ...]
    blocked_ai_bots: tuple[str, ...]
    evidence: tuple[EvidenceSpan, ...]


@dataclass(frozen=True)
class SchemaCheck:
    """JSON-LD parse and minimal schema.org field validation."""

    schemas_found: int
    schema_types: tuple[str, ...]
    valid: bool
    evidence: tuple[EvidenceSpan, ...]


@dataclass(frozen=True)
class HtmlExtractabilityCheck:
    """Static HTML text extraction observations."""

    pages_checked: int
    pages_with_meaningful_text: int
    average_text_chars: int
    evidence: tuple[EvidenceSpan, ...]


@dataclass(frozen=True)
class SiteAdoptionAuditResult:
    """Complete Site Adoption Audit result."""

    base_url: str
    extractability_score: int
    crawl_result: CrawlResult
    schema_check: SchemaCheck
    html_check: HtmlExtractabilityCheck
    issues: tuple[ExtractabilityIssue, ...]

    @property
    def passed(self) -> bool:
        return not any(issue.severity in {"critical", "high"} for issue in self.issues)


@dataclass(frozen=True)
class LegacySiteAuditResult:
    """Small compatibility result for early unit tests and scripts."""

    crawlable: bool
    schema_valid: bool
    extractability_score: float
    issues: tuple[str, ...] = ()


class _ReadableHtmlParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._ignored_depth = 0
        self.title: str = ""
        self.h1: list[str] = []
        self.links: list[str] = []
        self.text_parts: list[str] = []
        self.json_ld_blocks: list[str] = []
        self._in_title = False
        self._in_h1 = False
        self._in_json_ld = False
        self._json_ld_buffer: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attrs_dict = {key.lower(): value or "" for key, value in attrs}
        tag = tag.lower()
        if tag in {"script", "style", "noscript", "template", "svg"}:
            if tag == "script" and "ld+json" in attrs_dict.get("type", "").lower():
                self._in_json_ld = True
                self._json_ld_buffer = []
            else:
                self._ignored_depth += 1
        if tag == "title":
            self._in_title = True
        if tag == "h1":
            self._in_h1 = True
        if tag == "a" and attrs_dict.get("href"):
            self.links.append(attrs_dict["href"])

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag == "script" and self._in_json_ld:
            self.json_ld_blocks.append("".join(self._json_ld_buffer).strip())
            self._in_json_ld = False
            self._json_ld_buffer = []
            return
        if tag in {"script", "style", "noscript", "template", "svg"} and self._ignored_depth:
            self._ignored_depth -= 1
        if tag == "title":
            self._in_title = False
        if tag == "h1":
            self._in_h1 = False

    def handle_data(self, data: str) -> None:
        if self._in_json_ld:
            self._json_ld_buffer.append(data)
            return
        if self._ignored_depth:
            return
        compact = " ".join(data.split())
        if not compact:
            return
        if self._in_title:
            self.title = f"{self.title} {compact}".strip()
        if self._in_h1:
            self.h1.append(compact)
        self.text_parts.append(compact)

    @property
    def readable_text(self) -> str:
        return " ".join(self.text_parts)


def audit_site(
    base_url: str,
    robots_txt: str | None = None,
    sitemap_xml: str | None = None,
    html_pages: Iterable[PageSnapshot | dict[str, str] | tuple[str, str]] | None = None,
    schema_documents: Iterable[str | dict[str, Any]] | None = None,
) -> SiteAdoptionAuditResult:
    """Run an offline Site Adoption Audit.

    Args:
        base_url: Canonical website URL used for evidence labels.
        robots_txt: Fetched robots.txt content, if available.
        sitemap_xml: Fetched sitemap XML content, if available.
        html_pages: Static page snapshots as PageSnapshot, dict(url/html), or tuple.
        schema_documents: Additional JSON-LD documents outside HTML snapshots.
    """

    pages = tuple(_coerce_page(page) for page in (html_pages or ()))
    issues: list[ExtractabilityIssue] = []

    crawl_result, crawl_issues = _check_robots_and_sitemap(base_url, robots_txt, sitemap_xml)
    issues.extend(crawl_issues)

    schema_check, schema_issues = _check_schema(pages, schema_documents)
    issues.extend(schema_issues)

    html_check, html_issues = _check_html_extractability(pages)
    issues.extend(html_issues)

    score = _score_issues(issues)
    return SiteAdoptionAuditResult(
        base_url=base_url,
        extractability_score=score,
        crawl_result=crawl_result,
        schema_check=schema_check,
        html_check=html_check,
        issues=tuple(issues),
    )


def audit_robots_txt(robots_txt: str) -> dict[str, bool]:
    """Return whether each known AI/search bot is allowed at the site root."""

    rules = _parse_robots(robots_txt or "")
    result: dict[str, bool] = {}
    for bot in AI_BOTS:
        disallow = _most_specific_disallow(bot, rules)
        result[bot] = "/" not in disallow
    return result


def validate_json_ld(schema_json: dict[str, Any] | list[Any] | str) -> tuple[bool, list[str]]:
    """Validate parseability and required fields for common JSON-LD types."""

    if isinstance(schema_json, str):
        try:
            schema_json = json.loads(schema_json)
        except json.JSONDecodeError as exc:
            return False, [f"JSON-LD parse error: {exc}"]

    evidence: list[EvidenceSpan] = []
    typed_issues: list[ExtractabilityIssue] = []
    for doc in _flatten_schema_docs(schema_json):
        _validate_schema_doc(doc, evidence, typed_issues)

    issues = [issue.message for issue in typed_issues]
    return not issues, issues


def run_site_audit(
    robots_txt: str,
    schema_json: dict[str, Any] | list[Any] | str | None,
    html: str,
    base_url: str = "https://example.com",
) -> LegacySiteAuditResult:
    """Compatibility wrapper for a compact site audit result.

    New callers should use audit_site() for evidence-rich output.
    """

    robot_policy = audit_robots_txt(robots_txt)
    crawlable = all(robot_policy.values())
    schema_valid, schema_issues = validate_json_ld(schema_json or {})
    parser = _parse_html(html or "")
    text_chars = len(parser.readable_text)
    html_issues: list[str] = []
    if text_chars < 120:
        html_issues.append("HTML has limited static readable text")
    if not parser.h1:
        html_issues.append("HTML is missing H1")

    text_score = min(1.0, text_chars / 200)
    schema_score = 1.0 if schema_valid else 0.0
    crawl_score = 1.0 if crawlable else 0.0
    extractability_score = round((text_score * 0.5) + (schema_score * 0.25) + (crawl_score * 0.25), 2)
    return LegacySiteAuditResult(
        crawlable=crawlable,
        schema_valid=schema_valid,
        extractability_score=extractability_score,
        issues=tuple(schema_issues + html_issues),
    )


def _coerce_page(page: PageSnapshot | dict[str, str] | tuple[str, str]) -> PageSnapshot:
    if isinstance(page, PageSnapshot):
        return page
    if isinstance(page, dict):
        return PageSnapshot(url=page["url"], html=page["html"])
    url, html = page
    return PageSnapshot(url=url, html=html)


def _check_robots_and_sitemap(
    base_url: str, robots_txt: str | None, sitemap_xml: str | None
) -> tuple[CrawlResult, list[ExtractabilityIssue]]:
    evidence: list[EvidenceSpan] = []
    issues: list[ExtractabilityIssue] = []
    allowed_bots: set[str] = set(AI_BOTS)
    blocked_bots: set[str] = set()
    sitemap_urls: tuple[str, ...] = ()

    if robots_txt and robots_txt.strip():
        rules = _parse_robots(robots_txt)
        sitemap_lines = [
            EvidenceSpan("robots_txt", "robots.txt", "Sitemap directive found", line, snippet)
            for line, snippet in _matching_lines(robots_txt, r"^\s*Sitemap\s*:")
        ]
        evidence.extend(sitemap_lines)
        for bot in AI_BOTS:
            disallow = _most_specific_disallow(bot, rules)
            if "/" in disallow:
                blocked_bots.add(bot)
                allowed_bots.discard(bot)
        if blocked_bots:
            bot_evidence = tuple(
                EvidenceSpan(
                    "robots_txt",
                    "robots.txt",
                    f"AI crawler appears blocked: {bot}",
                    None,
                    f"User-agent: {bot}",
                )
                for bot in sorted(blocked_bots)
            )
            issues.append(
                ExtractabilityIssue(
                    "robots_ai_bot_blocked",
                    "critical",
                    "robots.txt blocks one or more AI/search crawlers from the site root.",
                    bot_evidence,
                    "Review robots.txt and allow intended AI/search crawlers to access public pages.",
                )
            )
    else:
        evidence.append(EvidenceSpan("robots_txt", "robots.txt", "robots.txt content was not provided"))
        issues.append(
            ExtractabilityIssue(
                "robots_missing",
                "medium",
                "robots.txt was not available for offline audit.",
                (evidence[-1],),
                "Publish robots.txt with sitemap and explicit crawler policy.",
            )
        )

    if sitemap_xml and sitemap_xml.strip():
        sitemap_urls, sitemap_evidence, sitemap_issue = _parse_sitemap(sitemap_xml)
        evidence.extend(sitemap_evidence)
        if sitemap_issue:
            issues.append(sitemap_issue)
    else:
        sitemap_from_robots = bool(re.search(r"^\s*Sitemap\s*:", robots_txt or "", re.I | re.M))
        if not sitemap_from_robots:
            missing = EvidenceSpan("sitemap", f"{base_url.rstrip('/')}/sitemap.xml", "sitemap content was not provided")
            evidence.append(missing)
            issues.append(
                ExtractabilityIssue(
                    "sitemap_missing",
                    "high",
                    "No sitemap XML or robots.txt Sitemap directive was available.",
                    (missing,),
                    "Expose /sitemap.xml and reference it from robots.txt.",
                )
            )

    return (
        CrawlResult(
            robots_present=bool(robots_txt and robots_txt.strip()),
            sitemap_present=bool(sitemap_urls) or bool(sitemap_xml and sitemap_xml.strip()),
            sitemap_urls=sitemap_urls,
            allowed_ai_bots=tuple(sorted(allowed_bots)),
            blocked_ai_bots=tuple(sorted(blocked_bots)),
            evidence=tuple(evidence),
        ),
        issues,
    )


def _parse_robots(robots_txt: str) -> list[tuple[tuple[str, ...], tuple[str, ...]]]:
    groups: list[tuple[list[str], list[str]]] = []
    current_agents: list[str] = []
    current_disallow: list[str] = []

    for raw_line in robots_txt.splitlines():
        line = raw_line.split("#", 1)[0].strip()
        if not line:
            if current_agents:
                groups.append((current_agents, current_disallow))
            current_agents = []
            current_disallow = []
            continue
        if ":" not in line:
            continue
        key, value = [part.strip() for part in line.split(":", 1)]
        key = key.lower()
        if key == "user-agent":
            if current_disallow:
                groups.append((current_agents, current_disallow))
                current_agents = []
                current_disallow = []
            current_agents.append(value.lower())
        elif key == "disallow" and current_agents:
            current_disallow.append(value or "")

    if current_agents:
        groups.append((current_agents, current_disallow))
    return [(tuple(agents), tuple(disallow)) for agents, disallow in groups]


def _most_specific_disallow(bot: str, rules: list[tuple[tuple[str, ...], tuple[str, ...]]]) -> tuple[str, ...]:
    bot_lower = bot.lower()
    matches: list[tuple[int, tuple[str, ...]]] = []
    for agents, disallow in rules:
        for agent in agents:
            if agent == "*" or agent in bot_lower or bot_lower in agent:
                matches.append((len(agent.replace("*", "")), disallow))
    if not matches:
        return ()
    return max(matches, key=lambda item: item[0])[1]


def _parse_sitemap(sitemap_xml: str) -> tuple[tuple[str, ...], list[EvidenceSpan], ExtractabilityIssue | None]:
    evidence: list[EvidenceSpan] = []
    try:
        root = ET.fromstring(sitemap_xml)
    except ET.ParseError as exc:
        span = EvidenceSpan("sitemap", "sitemap.xml", f"sitemap XML parse error: {exc}")
        return (
            (),
            [span],
            ExtractabilityIssue(
                "sitemap_invalid_xml",
                "high",
                "Sitemap XML could not be parsed.",
                (span,),
                "Regenerate sitemap XML and validate it before submitting.",
            ),
        )

    urls = tuple(
        loc.text.strip()
        for loc in root.findall(".//{*}loc")
        if loc.text and loc.text.strip()
    )
    evidence.append(EvidenceSpan("sitemap", "sitemap.xml", f"{len(urls)} URL entries found"))
    issue = None
    if not urls:
        issue = ExtractabilityIssue(
            "sitemap_empty",
            "medium",
            "Sitemap parsed but did not contain URL entries.",
            (evidence[-1],),
            "Include canonical public URLs in the sitemap.",
        )
    return urls, evidence, issue


def _check_schema(
    pages: tuple[PageSnapshot, ...], schema_documents: Iterable[str | dict[str, Any]] | None
) -> tuple[SchemaCheck, list[ExtractabilityIssue]]:
    evidence: list[EvidenceSpan] = []
    issues: list[ExtractabilityIssue] = []
    raw_docs: list[tuple[str, str | dict[str, Any]]] = []

    for page in pages:
        parser = _parse_html(page.html)
        raw_docs.extend((page.url, block) for block in parser.json_ld_blocks if block)
    raw_docs.extend(("schema_documents", doc) for doc in (schema_documents or ()))

    parsed_docs: list[dict[str, Any]] = []
    for source, raw_doc in raw_docs:
        try:
            loaded = raw_doc if isinstance(raw_doc, dict) else json.loads(raw_doc)
        except json.JSONDecodeError as exc:
            span = EvidenceSpan("schema_check", source, f"JSON-LD parse error: {exc}")
            evidence.append(span)
            issues.append(
                ExtractabilityIssue(
                    "schema_invalid_json",
                    "high",
                    "A JSON-LD block could not be parsed.",
                    (span,),
                    "Fix malformed JSON-LD before publishing.",
                )
            )
            continue
        parsed_docs.extend(_flatten_schema_docs(loaded))

    schema_types: list[str] = []
    for doc in parsed_docs:
        schema_type = doc.get("@type")
        if isinstance(schema_type, list):
            schema_types.extend(str(item) for item in schema_type)
        elif schema_type:
            schema_types.append(str(schema_type))
        _validate_schema_doc(doc, evidence, issues)

    if not parsed_docs:
        span = EvidenceSpan("schema_check", "html/schema_documents", "No JSON-LD schema was found")
        evidence.append(span)
        issues.append(
            ExtractabilityIssue(
                "schema_missing",
                "high",
                "No JSON-LD schema was found in provided HTML or schema documents.",
                (span,),
                "Add Organization, Product, FAQPage, or Article JSON-LD to crawlable pages.",
            )
        )

    unique_types = tuple(sorted(set(schema_types)))
    valid = not any(issue.code.startswith("schema_") and issue.severity in {"high", "critical"} for issue in issues)
    return SchemaCheck(len(parsed_docs), unique_types, valid, tuple(evidence)), issues


def _flatten_schema_docs(doc: Any) -> list[dict[str, Any]]:
    if isinstance(doc, list):
        flattened: list[dict[str, Any]] = []
        for item in doc:
            flattened.extend(_flatten_schema_docs(item))
        return flattened
    if isinstance(doc, dict) and isinstance(doc.get("@graph"), list):
        return [item for item in doc["@graph"] if isinstance(item, dict)]
    if isinstance(doc, dict):
        return [doc]
    return []


def _validate_schema_doc(
    doc: dict[str, Any], evidence: list[EvidenceSpan], issues: list[ExtractabilityIssue]
) -> None:
    schema_type = doc.get("@type")
    types = schema_type if isinstance(schema_type, list) else [schema_type]
    for item_type in [str(item) for item in types if item]:
        required = SCHEMA_REQUIRED_FIELDS.get(item_type)
        if not required:
            continue
        missing = [field_name for field_name in required if not doc.get(field_name)]
        if missing:
            span = EvidenceSpan("schema_check", item_type, f"Missing fields: {', '.join(missing)}")
            evidence.append(span)
            issues.append(
                ExtractabilityIssue(
                    "schema_required_field_missing",
                    "medium",
                    f"{item_type} schema is missing required fields: {', '.join(missing)}.",
                    (span,),
                    "Fill required schema.org fields from verified brand or product facts.",
                )
            )
        else:
            evidence.append(EvidenceSpan("schema_check", item_type, "Required schema fields present"))


def _check_html_extractability(
    pages: tuple[PageSnapshot, ...]
) -> tuple[HtmlExtractabilityCheck, list[ExtractabilityIssue]]:
    evidence: list[EvidenceSpan] = []
    issues: list[ExtractabilityIssue] = []
    meaningful = 0
    char_counts: list[int] = []

    if not pages:
        span = EvidenceSpan("html", "html_pages", "No HTML snapshots were provided")
        return (
            HtmlExtractabilityCheck(0, 0, 0, (span,)),
            [
                ExtractabilityIssue(
                    "html_missing",
                    "high",
                    "No static HTML snapshots were available for extractability checks.",
                    (span,),
                    "Save static HTML for key public pages and rerun the audit.",
                )
            ],
        )

    for page in pages:
        parser = _parse_html(page.html)
        readable_text = parser.readable_text
        text_chars = len(readable_text)
        char_counts.append(text_chars)
        evidence.append(EvidenceSpan("html", page.url, f"{text_chars} readable text characters extracted"))
        if text_chars >= 200:
            meaningful += 1
        else:
            issues.append(
                ExtractabilityIssue(
                    "html_low_readable_text",
                    "high",
                    f"{page.url} has too little static readable text for robust extraction.",
                    (evidence[-1],),
                    "Render key claims, product facts, and FAQ answers in server-delivered HTML.",
                )
            )
        if not parser.title:
            issues.append(
                ExtractabilityIssue(
                    "html_title_missing",
                    "medium",
                    f"{page.url} is missing a static <title>.",
                    (EvidenceSpan("html", page.url, "No title text found"),),
                    "Add a descriptive title that includes the brand and page topic.",
                )
            )
        if not parser.h1:
            issues.append(
                ExtractabilityIssue(
                    "html_h1_missing",
                    "medium",
                    f"{page.url} is missing a static <h1>.",
                    (EvidenceSpan("html", page.url, "No H1 text found"),),
                    "Add one clear H1 matching the page's primary entity or topic.",
                )
            )
        if '<div id="root"' in page.html and text_chars < 200:
            issues.append(
                ExtractabilityIssue(
                    "html_client_rendered_shell",
                    "medium",
                    f"{page.url} looks like a client-rendered shell with limited fallback text.",
                    (EvidenceSpan("html", page.url, "Found <div id=\"root\"> with low readable text"),),
                    "Add SSR, prerendering, or crawlable fallback content.",
                )
            )

    average = int(sum(char_counts) / len(char_counts)) if char_counts else 0
    return HtmlExtractabilityCheck(len(pages), meaningful, average, tuple(evidence)), issues


def _parse_html(html: str) -> _ReadableHtmlParser:
    parser = _ReadableHtmlParser()
    parser.feed(html or "")
    parser.close()
    return parser


def _matching_lines(content: str, pattern: str) -> list[tuple[int, str]]:
    regex = re.compile(pattern, re.I)
    return [
        (index, line.strip())
        for index, line in enumerate(content.splitlines(), start=1)
        if regex.search(line)
    ]


def _score_issues(issues: Iterable[ExtractabilityIssue]) -> int:
    penalty = sum(SEVERITY_WEIGHTS.get(issue.severity, 0) for issue in issues)
    return max(0, min(100, 100 - penalty))


def same_domain(url: str, candidate: str) -> bool:
    """Return whether two URLs share a registrable-looking host suffix.

    This helper is conservative and avoids network lookups. It is useful for
    downstream filters that need to keep audit inputs scoped to one site.
    """

    left = urlparse(url).netloc.lower().removeprefix("www.")
    right = urlparse(candidate).netloc.lower().removeprefix("www.")
    return bool(left and right and (left == right or left.endswith(f".{right}") or right.endswith(f".{left}")))
