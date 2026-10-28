"""Citation extraction, source matching, and citation trace lab."""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import asdict, dataclass, field
from typing import Any, Literal, Mapping, Sequence
from urllib.parse import urlparse

from .ai_source_interrogation import assess_self_reported_source_leads, extract_self_reported_source_leads
from .models import Citation, CitationAnalysis, Claim, ClaimSourceMatch, EvidenceSpan, RawAnswer, SourceSnapshot
from .source_disclosure_lab import observe_source_disclosure


URL_RE = re.compile(r"https?://[^\s\]\)>,;\"']*[A-Za-z0-9/#=_-]", re.IGNORECASE)
MARKDOWN_LINK_RE = re.compile(r"\[([^\]]+)\]\((https?://[^\)\s]+)\)")

TraceType = Literal["visible", "self_reported", "inferred", "verified"]

TRACE_WEIGHTS: dict[TraceType, float] = {
    "verified": 1.0,
    "visible": 0.8,
    "inferred": 0.45,
    "self_reported": 0.2,
}


@dataclass(frozen=True)
class CitationTrace:
    trace_id: str
    platform: str
    query_text: str
    url: str | None
    title: str
    trace_type: TraceType
    source_owner: str = "unknown"
    source_tier: str = "unknown"
    confidence: float = 0.0
    verification_status: str = "unknown"
    evidence_channel: str = "unknown"
    turn_kind: str = "main_probe"
    can_update_platform_weight: bool = False
    reasons: tuple[str, ...] = ()
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["reasons"] = list(self.reasons)
        return payload


@dataclass(frozen=True)
class CitationTraceLabReport:
    schema_version: str
    trace_count: int
    platform_counts: dict[str, int]
    trace_type_counts: dict[str, int]
    source_owner_counts: dict[str, int]
    account_counts: dict[str, int]
    query_counts: dict[str, int]
    platform_weight_eligible_count: int
    top_sources: tuple[dict[str, Any], ...]
    platform_source_matrix: tuple[dict[str, Any], ...]
    traces: tuple[CitationTrace, ...]
    truth_policy: str = (
        "Visible citations are observed evidence; verified citations outrank visible citations; "
        "inferred sources are hypotheses; AI self-reported sources are weak leads until verified."
    )

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "trace_count": self.trace_count,
            "platform_counts": dict(self.platform_counts),
            "trace_type_counts": dict(self.trace_type_counts),
            "source_owner_counts": dict(self.source_owner_counts),
            "account_counts": dict(self.account_counts),
            "query_counts": dict(self.query_counts),
            "platform_weight_eligible_count": self.platform_weight_eligible_count,
            "top_sources": [dict(item) for item in self.top_sources],
            "platform_source_matrix": [dict(item) for item in self.platform_source_matrix],
            "traces": [item.to_dict() for item in self.traces],
            "truth_policy": self.truth_policy,
            "evidence_priority": ["verified", "visible", "inferred", "self_reported"],
            "v2_additions": [
                "account-level trace counts",
                "query-level trace counts",
                "platform-source matrix for black-box adoption hypotheses",
            ],
        }


def _answer_text(answer: RawAnswer | str) -> str:
    return answer.text if isinstance(answer, RawAnswer) else answer


def _clean_url(url: str) -> str:
    return url.rstrip(".,;:!?)]}。！？；：")


def _domain(url: str | None) -> str:
    if not url:
        return ""
    return urlparse(url).netloc.lower().removeprefix("www.")


def _source_owner(url: str | None, brand_domains: set[str], competitor_domains: set[str]) -> str:
    domain = _domain(url)
    if domain in brand_domains:
        return "brand"
    if domain in competitor_domains:
        return "competitor"
    return "unknown"


def extract_explicit_citations(
    answer: RawAnswer | str,
    source_snapshots: list[SourceSnapshot] | None = None,
    *,
    brand_domains: set[str] | None = None,
    competitor_domains: set[str] | None = None,
) -> list[Citation]:
    text = _answer_text(answer)
    snapshots_by_url = {snapshot.url: snapshot for snapshot in source_snapshots or []}
    brand_domains = brand_domains or set()
    competitor_domains = competitor_domains or set()
    citations: list[Citation] = []
    seen: set[str] = set()
    markdown_titles: dict[tuple[int, str], str] = {}

    for match in MARKDOWN_LINK_RE.finditer(text):
        url = _clean_url(match.group(2).strip())
        markdown_titles[(match.start(2), url)] = match.group(1).strip()

    for match in URL_RE.finditer(text):
        url = _clean_url(match.group(0).strip())
        if url not in seen:
            snapshot = snapshots_by_url.get(url)
            citations.append(
                Citation(
                    url=url,
                    title=markdown_titles.get((match.start(), url), snapshot.title if snapshot else ""),
                    explicit=True,
                    evidence=EvidenceSpan(url, match.start(), match.start() + len(url)),
                    source_snapshot=snapshot,
                    attribution_level="observed",
                    certainty="certain",
                    source_owner=snapshot.owner if snapshot else _source_owner(url, brand_domains, competitor_domains),
                )
            )
            seen.add(url)

    return citations


def extract_claims(answer: RawAnswer | str, min_length: int = 8) -> list[Claim]:
    text = _answer_text(answer)
    claims: list[Claim] = []
    for start, sentence in _sentence_spans(text):
        clean = sentence.strip()
        if len(clean) >= min_length and not URL_RE.fullmatch(clean):
            leading_ws = len(sentence) - len(sentence.lstrip())
            clean_start = start + leading_ws
            claims.append(Claim(text=clean, evidence=EvidenceSpan(clean, clean_start, clean_start + len(clean))))
    return claims


def match_claims_to_sources(claims: list[Claim], sources: dict[str, str], *, inferred: bool = False) -> list[ClaimSourceMatch]:
    matches: list[ClaimSourceMatch] = []
    for claim in claims:
        claim_terms = _terms(claim.text)
        if not claim_terms:
            continue
        for source_id, source_text in sources.items():
            source_terms = _terms(source_text)
            overlap = sorted(set(claim_terms) & set(source_terms))
            confidence = len(overlap) / max(len(set(claim_terms)), 1)
            if confidence >= 0.25:
                matches.append(
                    ClaimSourceMatch(
                        claim_id=claim.claim_id,
                        source_id=source_id,
                        confidence=confidence,
                        inferred=inferred,
                        overlap_terms=overlap[:12],
                        evidence=claim.evidence,
                        attribution_level="inferred" if inferred else "observed",
                        certainty="uncertain" if inferred else "certain",
                    )
                )
    return matches


def match_claims_to_citations(
    claims: list[Claim],
    citations: list[Citation],
    candidate_sources: list[SourceSnapshot] | None = None,
) -> list[ClaimSourceMatch]:
    matches: list[ClaimSourceMatch] = []
    for claim in claims:
        for citation in citations:
            if citation.evidence and claim.evidence.start <= citation.evidence.start <= claim.evidence.end:
                inferred = not citation.explicit
                matches.append(
                    ClaimSourceMatch(
                        claim_id=claim.claim_id,
                        source_id=citation.citation_id,
                        confidence=citation.source_quality if inferred else 1.0,
                        inferred=inferred,
                        evidence=claim.evidence,
                        attribution_level="inferred" if inferred else "observed",
                        certainty="uncertain" if inferred else "certain",
                    )
                )

    if candidate_sources:
        explicit_urls = {citation.url for citation in citations if citation.url}
        source_texts = {
            source.source_id: f"{source.title} {source.text}"
            for source in candidate_sources
            if source.url not in explicit_urls
        }
        matches.extend(match_claims_to_sources(claims, source_texts, inferred=True))
    return matches


def inferred_citations(
    claims: list[Claim],
    candidate_sources: list[SourceSnapshot],
    explicit_citations: list[Citation] | None = None,
    *,
    min_confidence: float = 0.25,
) -> list[Citation]:
    explicit_urls = {citation.url for citation in explicit_citations or [] if citation.url}
    citations: list[Citation] = []
    for source in candidate_sources:
        if source.url in explicit_urls:
            continue
        for match in match_claims_to_sources(claims, {source.source_id: f"{source.title} {source.text}"}, inferred=True):
            if match.confidence >= min_confidence:
                claim = next(claim for claim in claims if claim.claim_id == match.claim_id)
                citations.append(
                    Citation(
                        url=source.url,
                        title=source.title,
                        explicit=False,
                        evidence=claim.evidence,
                        source_snapshot=source,
                        source_quality=match.confidence,
                        attribution_level="inferred",
                        certainty="uncertain",
                        source_owner=source.owner,
                    )
                )
                break
    return citations


def analyze_citations(
    answer: RawAnswer | str,
    candidate_sources: list[SourceSnapshot] | None = None,
    *,
    brand_domains: set[str] | None = None,
    competitor_domains: set[str] | None = None,
) -> CitationAnalysis:
    explicit = extract_explicit_citations(
        answer,
        candidate_sources,
        brand_domains=brand_domains,
        competitor_domains=competitor_domains,
    )
    claims = extract_claims(answer)
    implicit = inferred_citations(claims, candidate_sources or [], explicit)
    matches = match_claims_to_citations(claims, [*explicit, *implicit])
    return CitationAnalysis(
        citations=[*explicit, *implicit],
        claims=claims,
        claim_source_matches=matches,
        citation_score=citation_score(explicit, matches),
    )


def build_citation_trace_lab(
    captures: Sequence[Any],
    *,
    candidate_sources: Sequence[SourceSnapshot] = (),
    brand_domains: set[str] | None = None,
    competitor_domains: set[str] | None = None,
) -> CitationTraceLabReport:
    """Build the observable citation trace lab from captures and source leads.

    The lab separates what the UI visibly cited, what the model self-reported,
    what can only be inferred from claim overlap, and what is independently
    verified by collected source snapshots. It reports evidence classes rather
    than pretending to know the platform's private search/ranking function.
    """

    brand_domains = brand_domains or set()
    competitor_domains = competitor_domains or set()
    verified_urls = {source.url for source in candidate_sources if source.url}
    snapshots_by_url = {source.url: source for source in candidate_sources if source.url}
    traces: list[CitationTrace] = []
    seen: set[tuple[str, str, str, str, str, str]] = set()

    for capture in captures:
        platform = _capture_value(capture, "platform", "unknown")
        query_text = _capture_value(capture, "query_text", "")
        answer_text = _capture_value(capture, "answer_text", _capture_value(capture, "text", ""))
        turn_kind = _capture_value(capture, "turn_kind", "main_probe")
        evidence_channel = _capture_value(capture, "capture_mode", _capture_value(capture, "evidence_channel", "unknown"))
        native_citations = tuple(_capture_value(capture, "citations", ()) or ())
        account_id = str(_capture_metadata_value(capture, "account_id", "") or _capture_value(capture, "account_state", "unknown"))
        session_id = str(_capture_value(capture, "session_id", "") or "")
        explicit = extract_explicit_citations(
            answer_text,
            list(candidate_sources),
            brand_domains=brand_domains,
            competitor_domains=competitor_domains,
        )
        explicit_by_url = {citation.url: citation for citation in explicit if citation.url}
        for url in native_citations:
            if url and url not in explicit_by_url:
                snapshot = snapshots_by_url.get(str(url))
                explicit_by_url[str(url)] = Citation(
                    url=str(url),
                    title=snapshot.title if snapshot else "",
                    explicit=True,
                    source_snapshot=snapshot,
                    attribution_level="observed",
                    certainty="certain",
                    source_owner=snapshot.owner if snapshot else _source_owner(str(url), brand_domains, competitor_domains),
                )

        for url in _source_disclosure_urls_from_capture(capture):
            if url and url not in explicit_by_url:
                snapshot = snapshots_by_url.get(str(url))
                explicit_by_url[str(url)] = Citation(
                    url=str(url),
                    title=snapshot.title if snapshot else "",
                    explicit=True,
                    source_snapshot=snapshot,
                    attribution_level="observed",
                    certainty="certain",
                    source_owner=snapshot.owner if snapshot else _source_owner(str(url), brand_domains, competitor_domains),
                )

        for citation in explicit_by_url.values():
            if not citation.url:
                continue
            trace_type: TraceType = "verified" if citation.url in verified_urls else "visible"
            _append_trace(
                traces,
                seen,
                CitationTrace(
                    trace_id=f"trace_{len(traces)+1:05d}",
                    platform=platform,
                    query_text=query_text,
                    url=citation.url,
                    title=citation.title,
                    trace_type=trace_type,
                    source_owner=citation.source_owner,
                    source_tier=_source_tier(citation.url),
                    confidence=TRACE_WEIGHTS[trace_type],
                    verification_status="verified_snapshot" if trace_type == "verified" else "visible_in_answer",
                    evidence_channel=evidence_channel,
                    turn_kind=turn_kind,
                    can_update_platform_weight=(
                        trace_type in {"visible", "verified"}
                        and turn_kind in {"", "main_probe", "single_turn"}
                        and _is_target_ai_channel(evidence_channel)
                    ),
                    reasons=("Explicit URL/citation was visible in the AI answer, native citation list, or source-disclosure UI.",),
                    metadata={"citation_id": citation.citation_id, "account_id": account_id, "session_id": session_id},
                ),
            )

        analysis = analyze_citations(
            answer_text,
            list(candidate_sources),
            brand_domains=brand_domains,
            competitor_domains=competitor_domains,
        )
        for citation in analysis.citations:
            if citation.explicit or not citation.url:
                continue
            _append_trace(
                traces,
                seen,
                CitationTrace(
                    trace_id=f"trace_{len(traces)+1:05d}",
                    platform=platform,
                    query_text=query_text,
                    url=citation.url,
                    title=citation.title,
                    trace_type="inferred",
                    source_owner=citation.source_owner,
                    source_tier=_source_tier(citation.url),
                    confidence=citation.source_quality * TRACE_WEIGHTS["inferred"],
                    verification_status="claim_overlap_inferred",
                    evidence_channel=evidence_channel,
                    turn_kind=turn_kind,
                    can_update_platform_weight=False,
                    reasons=("Answer claim overlaps with candidate source text, but no visible citation was shown.",),
                    metadata={"citation_id": citation.citation_id, "account_id": account_id, "session_id": session_id},
                ),
            )

        if turn_kind == "source_interrogation":
            leads = extract_self_reported_source_leads(answer_text, platform=platform)
            assessments = assess_self_reported_source_leads(
                leads,
                explicit_citation_urls=set(explicit_by_url),
                verified_urls=verified_urls,
            )
            for assessment in assessments:
                lead = assessment.lead
                _append_trace(
                    traces,
                    seen,
                    CitationTrace(
                        trace_id=f"trace_{len(traces)+1:05d}",
                        platform=platform,
                        query_text=query_text,
                        url=lead.url,
                        title=lead.title,
                        trace_type="self_reported",
                        source_owner=_source_owner(lead.url, brand_domains, competitor_domains) if lead.url else "unknown",
                        source_tier=_source_tier(lead.url),
                        confidence=assessment.reliability_observation.reliability_score * TRACE_WEIGHTS["self_reported"],
                        verification_status=assessment.status,
                        evidence_channel=evidence_channel,
                        turn_kind=turn_kind,
                        can_update_platform_weight=False,
                        reasons=assessment.reasons,
                        metadata={"lead_id": lead.lead_id, "raw_text": lead.raw_text, "account_id": account_id, "session_id": session_id},
                    ),
                )

    return _trace_report(traces)


def render_citation_trace_lab_json(report: CitationTraceLabReport) -> str:
    import json

    return json.dumps(report.to_dict(), ensure_ascii=False, indent=2, sort_keys=True)


def render_citation_trace_lab_markdown(report: CitationTraceLabReport) -> str:
    lines = [
        "# Citation Trace Lab",
        "",
        f"- trace_count: {report.trace_count}",
        f"- platform_weight_eligible_count: {report.platform_weight_eligible_count}",
        f"- trace_type_counts: {report.trace_type_counts}",
        f"- source_owner_counts: {report.source_owner_counts}",
        f"- account_counts: {report.account_counts}",
        "",
        "## Evidence Priority",
        "",
        "1. verified",
        "2. visible",
        "3. inferred",
        "4. self_reported",
        "",
        "## Top Sources",
        "",
    ]
    if report.top_sources:
        lines.extend(f"- {item['url']}: {item['count']} trace(s), best={item['best_trace_type']}" for item in report.top_sources)
    else:
        lines.append("- none")
    lines.extend(["", "## Truth Policy", "", f"- {report.truth_policy}", ""])
    return "\n".join(lines)


def citation_score(citations: list[Citation], claim_matches: list[ClaimSourceMatch]) -> float:
    if not citations and not claim_matches:
        return 0.0
    selected = min(len(citations), 5) / 5
    supported = min(sum(1 for match in claim_matches if match.confidence >= 0.4), 5) / 5
    quality = sum(c.source_quality for c in citations) / len(citations) if citations else 0.0
    return min(1.0, selected * 0.35 + supported * 0.45 + quality * 0.2)


def _capture_value(capture: Any, key: str, default: Any) -> Any:
    if isinstance(capture, Mapping):
        return capture.get(key, default)
    return getattr(capture, key, default)


def _capture_metadata_value(capture: Any, key: str, default: Any) -> Any:
    metadata = _capture_value(capture, "metadata", {})
    if isinstance(metadata, Mapping):
        return metadata.get(key, default)
    return default


def _source_disclosure_urls_from_capture(capture: Any) -> tuple[str, ...]:
    """Extract source URLs from page snapshots when the answer text omits them.

    Domestic AI entries often expose citations in side panels or search cards.
    Those links may not be copied into answer_text, so Citation Trace must use
    the Source Disclosure layer as observable UI evidence.
    """

    if isinstance(capture, Mapping):
        return ()
    try:
        observation = observe_source_disclosure(capture)
    except (AttributeError, OSError, TypeError, ValueError):
        return ()
    return tuple(observation.visible_source_urls)


def _append_trace(traces: list[CitationTrace], seen: set[tuple[str, str, str, str, str, str]], trace: CitationTrace) -> None:
    key = (
        trace.platform,
        trace.trace_type,
        trace.url or "",
        trace.turn_kind,
        trace.query_text,
        str(trace.metadata.get("account_id") or ""),
    )
    if key in seen:
        return
    traces.append(trace)
    seen.add(key)


def _trace_report(traces: list[CitationTrace]) -> CitationTraceLabReport:
    platform_counts = Counter(trace.platform for trace in traces)
    trace_type_counts = Counter(trace.trace_type for trace in traces)
    source_owner_counts = Counter(trace.source_owner for trace in traces)
    account_counts = Counter(str(trace.metadata.get("account_id") or "unknown") for trace in traces)
    query_counts = Counter(trace.query_text for trace in traces)
    by_url: dict[str, list[CitationTrace]] = {}
    for trace in traces:
        if trace.url:
            by_url.setdefault(trace.url, []).append(trace)
    top_sources = tuple(
        {
            "url": url,
            "count": len(items),
            "best_trace_type": _best_trace_type(items),
            "platforms": sorted({item.platform for item in items}),
            "source_owner": _best_owner(items),
        }
        for url, items in sorted(by_url.items(), key=lambda item: (-len(item[1]), item[0]))[:20]
    )
    matrix = tuple(
        {
            "platform": platform,
            "url": url,
            "count": len(items),
            "best_trace_type": _best_trace_type(items),
            "source_owner": _best_owner(items),
            "weight_eligible_count": sum(1 for item in items if item.can_update_platform_weight),
            "accounts": sorted({str(item.metadata.get("account_id") or "unknown") for item in items}),
            "queries": sorted({item.query_text for item in items}),
        }
        for (platform, url), items in sorted(
            _group_by_platform_source(traces).items(),
            key=lambda item: (-len(item[1]), item[0][0], item[0][1]),
        )[:80]
    )
    return CitationTraceLabReport(
        schema_version="hedgehog.citation_trace_lab.v2",
        trace_count=len(traces),
        platform_counts=dict(sorted(platform_counts.items())),
        trace_type_counts=dict(sorted(trace_type_counts.items())),
        source_owner_counts=dict(sorted(source_owner_counts.items())),
        account_counts=dict(sorted(account_counts.items())),
        query_counts=dict(sorted(query_counts.items())),
        platform_weight_eligible_count=sum(1 for trace in traces if trace.can_update_platform_weight),
        top_sources=top_sources,
        platform_source_matrix=matrix,
        traces=tuple(traces),
    )


def _group_by_platform_source(traces: Sequence[CitationTrace]) -> dict[tuple[str, str], list[CitationTrace]]:
    grouped: dict[tuple[str, str], list[CitationTrace]] = {}
    for trace in traces:
        if trace.url:
            grouped.setdefault((trace.platform, trace.url), []).append(trace)
    return grouped


def _best_trace_type(items: Sequence[CitationTrace]) -> str:
    order = {"verified": 4, "visible": 3, "inferred": 2, "self_reported": 1}
    return max((item.trace_type for item in items), key=lambda value: order.get(value, 0))


def _best_owner(items: Sequence[CitationTrace]) -> str:
    owners = [item.source_owner for item in items if item.source_owner != "unknown"]
    return owners[0] if owners else "unknown"


def _is_target_ai_channel(channel: str) -> bool:
    return channel in {"web_or_app_ui", "target_ai_ui_or_api", "provider_api"}


def _source_tier(url: str | None) -> str:
    domain = _domain(url)
    if not domain:
        return "unknown"
    if any(item in domain for item in ("gov", "edu")):
        return "S"
    if any(item in domain for item in ("tmall", "jd", "amazon", "taobao", "douyin")):
        return "A"
    if any(item in domain for item in ("zhihu", "xiaohongshu", "weixin", "bilibili", "36kr", "sina")):
        return "B"
    return "C"


def _sentence_spans(text: str) -> list[tuple[int, str]]:
    spans: list[tuple[int, str]] = []
    pattern = re.compile(r".+?(?:[。！？!?](?=\s|$)|\.(?=\s+[A-Z\u4e00-\u9fff]|$)|\n|$)", re.S)
    for match in pattern.finditer(text):
        sentence = match.group(0)
        if sentence.strip():
            spans.append((match.start(), sentence))
    if not spans and text.strip():
        spans.append((0, text.strip()))
    return spans


def _terms(text: str) -> list[str]:
    words = re.findall(r"[\w\u4e00-\u9fff]{2,}", text.lower())
    counts = Counter(words)
    return [word for word, _ in counts.most_common(80)]
