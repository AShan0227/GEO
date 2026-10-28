"""Search candidate pool reconstruction for Hedgehog V3.

The lab records what an AI entry could have seen before generation: traditional
search results, AI visible citations, ecommerce/category pages, community
answers, and owned/competitor pages. It is not proof of platform internals; it
is the candidate universe used by Citation Trace, absorption, and action design.
"""

from __future__ import annotations

import csv
import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Mapping, Sequence
from urllib.parse import urlparse

from .models import SourceSnapshot, clamp01, utc_now_iso


@dataclass(frozen=True)
class SearchCandidateRecord:
    query_text: str
    url: str
    title: str = ""
    snippet: str = ""
    platform: str = "candidate_pool"
    source_channel: str = "search"
    rank_position: int | None = None
    owner: str = "unknown"
    source_kind: str = "unknown"
    fetched: bool = False
    candidate_weight: float = 0.0
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class SearchCandidateGap:
    query_text: str
    platform: str
    gap_type: str
    severity: float
    explanation: str
    recommended_next_lab: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class SearchCandidateLabReport:
    schema_version: str
    candidate_count: int
    query_count: int
    platform_counts: dict[str, int]
    owner_share: dict[str, float]
    channel_share: dict[str, float]
    top_candidates: tuple[SearchCandidateRecord, ...]
    gaps: tuple[SearchCandidateGap, ...]
    generated_at: str = field(default_factory=utc_now_iso)

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "candidate_count": self.candidate_count,
            "query_count": self.query_count,
            "platform_counts": dict(self.platform_counts),
            "owner_share": dict(self.owner_share),
            "channel_share": dict(self.channel_share),
            "top_candidates": [item.to_dict() for item in self.top_candidates],
            "gaps": [item.to_dict() for item in self.gaps],
            "generated_at": self.generated_at,
            "truth_policy": (
                "Search candidates are a reconstructed visible universe, not proof that a private AI platform used a source. "
                "Only visible/verified citation and absorption evidence can update platform weights."
            ),
            "v3_role": "feeds Citation Trace Lab, Citation Absorption Lab, controlled content variables, and action experiments",
        }


def load_search_candidate_csv(path: Path) -> tuple[dict[str, str], ...]:
    with path.open("r", encoding="utf-8", newline="") as handle:
        return tuple(dict(row) for row in csv.DictReader(handle))


def search_candidates_from_rows(
    rows: Sequence[Mapping[str, Any]],
    *,
    owned_domains: Sequence[str] = (),
    competitor_domains: Sequence[str] = (),
) -> tuple[SearchCandidateRecord, ...]:
    candidates: list[SearchCandidateRecord] = []
    for row in rows:
        url = str(row.get("url") or row.get("source_url") or "").strip()
        if not url:
            continue
        rank = _optional_int(row.get("rank_position") or row.get("rank") or row.get("position"))
        owner = str(row.get("owner") or row.get("source_owner") or "").strip() or _owner_for_url(
            url,
            owned_domains=owned_domains,
            competitor_domains=competitor_domains,
        )
        source_channel = str(row.get("source_channel") or row.get("channel") or row.get("engine") or "search")
        source_kind = str(row.get("source_kind") or row.get("kind") or _source_kind_for_url(url, source_channel))
        query_text = str(row.get("query_text") or row.get("query") or "")
        candidate = SearchCandidateRecord(
            query_text=query_text,
            url=url,
            title=str(row.get("title") or ""),
            snippet=str(row.get("snippet") or row.get("description") or ""),
            platform=str(row.get("platform") or row.get("ai_platform") or "candidate_pool"),
            source_channel=source_channel,
            rank_position=rank,
            owner=owner,
            source_kind=source_kind,
            fetched=str(row.get("fetched") or "").lower() in {"1", "true", "yes", "y"},
            metadata={key: value for key, value in row.items() if key not in {"url", "source_url"}},
        )
        candidates.append(_with_weight(candidate))
    return tuple(candidates)


def source_snapshots_from_candidates(candidates: Sequence[SearchCandidateRecord]) -> tuple[SourceSnapshot, ...]:
    return tuple(
        SourceSnapshot(
            url=item.url,
            title=item.title,
            text=f"{item.title}\n{item.snippet}".strip(),
            source_id=f"candidate:{_safe_id(item.url)}",
            source_kind=item.source_kind,
            owner=item.owner if item.owner in {"brand", "competitor", "third_party", "unknown"} else "unknown",  # type: ignore[arg-type]
        )
        for item in candidates
    )


def build_search_candidate_lab(
    candidates: Sequence[SearchCandidateRecord],
    *,
    ai_visible_urls: Sequence[str] = (),
) -> SearchCandidateLabReport:
    visible = {item.rstrip("/") for item in ai_visible_urls if item}
    enriched = tuple(_with_weight(item, visible_urls=visible) for item in candidates)
    top = tuple(sorted(enriched, key=lambda item: (-item.candidate_weight, item.rank_position or 9999, item.url))[:30])
    return SearchCandidateLabReport(
        schema_version="hedgehog.search_candidate_lab.v1",
        candidate_count=len(enriched),
        query_count=len({item.query_text for item in enriched if item.query_text}),
        platform_counts=_counts(item.platform for item in enriched),
        owner_share=_share(item.owner for item in enriched),
        channel_share=_share(item.source_channel for item in enriched),
        top_candidates=top,
        gaps=_detect_gaps(enriched),
    )


def render_search_candidate_json(report: SearchCandidateLabReport) -> str:
    return json.dumps(report.to_dict(), ensure_ascii=False, indent=2, sort_keys=True)


def render_search_candidate_markdown(report: SearchCandidateLabReport) -> str:
    lines = [
        "# Search Candidate Lab",
        "",
        f"- candidate_count: {report.candidate_count}",
        f"- query_count: {report.query_count}",
        f"- owner_share: {report.owner_share}",
        f"- channel_share: {report.channel_share}",
        "",
        "| weight | owner | channel | rank | url | title |",
        "|---:|---|---|---:|---|---|",
    ]
    for item in report.top_candidates:
        rank = item.rank_position if item.rank_position is not None else ""
        lines.append(f"| {item.candidate_weight:.2f} | {item.owner} | {item.source_channel} | {rank} | {item.url} | {item.title[:80].replace('|', '/')} |")
    lines.extend(["", "## Gaps", ""])
    if report.gaps:
        lines.extend(f"- {gap.gap_type} [{gap.platform}] severity={gap.severity:.2f}: {gap.explanation}" for gap in report.gaps)
    else:
        lines.append("- none")
    lines.append("")
    return "\n".join(lines)


def _with_weight(candidate: SearchCandidateRecord, *, visible_urls: set[str] | None = None) -> SearchCandidateRecord:
    visible_urls = visible_urls or set()
    rank_score = 0.0
    if candidate.rank_position is not None:
        rank_score = clamp01((11 - min(candidate.rank_position, 10)) / 10)
    owner_score = {"brand": 0.8, "third_party": 0.75, "competitor": 0.7, "unknown": 0.45}.get(candidate.owner, 0.45)
    channel_score = {
        "ai_visible_citation": 1.0,
        "search": 0.7,
        "ecommerce": 0.75,
        "community": 0.65,
        "official_site": 0.85,
        "media": 0.72,
    }.get(candidate.source_channel, 0.55)
    visible_score = 1.0 if candidate.url.rstrip("/") in visible_urls else 0.0
    fetched_score = 0.1 if candidate.fetched else 0.0
    weight = clamp01(rank_score * 0.3 + owner_score * 0.2 + channel_score * 0.25 + visible_score * 0.2 + fetched_score)
    return SearchCandidateRecord(**{**candidate.to_dict(), "candidate_weight": round(weight, 4)})


def _detect_gaps(candidates: Sequence[SearchCandidateRecord]) -> tuple[SearchCandidateGap, ...]:
    gaps: list[SearchCandidateGap] = []
    by_key: dict[tuple[str, str], list[SearchCandidateRecord]] = {}
    for item in candidates:
        by_key.setdefault((item.platform, item.query_text), []).append(item)
    for (platform, query_text), rows in sorted(by_key.items()):
        owners = _share(row.owner for row in rows)
        if owners.get("brand", 0.0) == 0.0 and (owners.get("competitor", 0.0) or owners.get("third_party", 0.0)):
            gaps.append(
                SearchCandidateGap(
                    query_text=query_text,
                    platform=platform,
                    gap_type="owned_source_missing_from_candidate_pool",
                    severity=0.8,
                    explanation="Candidate pool has competitor/third-party sources but no brand-owned source.",
                    recommended_next_lab="controlled_content_lab_or_owned_surface_repair",
                )
            )
        if owners.get("competitor", 0.0) > owners.get("brand", 0.0) + 0.25:
            gaps.append(
                SearchCandidateGap(
                    query_text=query_text,
                    platform=platform,
                    gap_type="competitor_candidate_advantage",
                    severity=round(min(1.0, owners.get("competitor", 0.0) - owners.get("brand", 0.0)), 4),
                    explanation="Competitor-owned sources occupy a larger reconstructed candidate share than brand sources.",
                    recommended_next_lab="citation_absorption_lab_then_action_experiment_library",
                )
            )
    return tuple(gaps)


def _owner_for_url(url: str, *, owned_domains: Sequence[str], competitor_domains: Sequence[str]) -> str:
    domain = urlparse(url).netloc.lower().removeprefix("www.")
    if any(domain.endswith(item.lower().removeprefix("www.")) for item in owned_domains):
        return "brand"
    if any(domain.endswith(item.lower().removeprefix("www.")) for item in competitor_domains):
        return "competitor"
    return "third_party" if domain else "unknown"


def _source_kind_for_url(url: str, channel: str) -> str:
    domain = urlparse(url).netloc.lower()
    if any(item in domain for item in ("jd", "tmall", "taobao", "douyin", "amazon")):
        return "ecommerce"
    if any(item in domain for item in ("zhihu", "xiaohongshu", "weixin", "bilibili", "reddit")):
        return "community"
    if channel == "official_site":
        return "official_site"
    return channel or "unknown"


def _optional_int(value: Any) -> int | None:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _counts(values: Sequence[str] | Any) -> dict[str, int]:
    counts: dict[str, int] = {}
    for value in values:
        key = str(value or "unknown")
        counts[key] = counts.get(key, 0) + 1
    return dict(sorted(counts.items()))


def _share(values: Sequence[str] | Any) -> dict[str, float]:
    counts = _counts(tuple(values))
    total = sum(counts.values()) or 1
    return {key: round(value / total, 4) for key, value in counts.items()}


def _safe_id(value: str) -> str:
    return "".join(ch if ch.isalnum() else "_" for ch in value.lower())[:80]
