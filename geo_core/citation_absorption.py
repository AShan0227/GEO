"""Citation absorption measurement for Hedgehog V3.

Selection answers "was a source cited or visible?" Absorption asks whether the
source actually influenced generated language, evidence, structure, or claims.
"""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from typing import Any, Sequence
from urllib.parse import urlparse

from .models import SourceSnapshot, clamp01, utc_now_iso
from .platform_preference import CitationPreferenceObservation
from .real_project_runner import LiveCaptureRecord


@dataclass(frozen=True)
class CitationAbsorptionMeasurement:
    platform: str
    query_text: str
    source_url: str
    source_owner: str
    source_kind: str
    citation_selected: bool
    language_overlap: float
    evidence_overlap: float
    structure_overlap: float
    claim_support: float
    absorption_score: float
    absorption_level: str
    reasons: tuple[str, ...]
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["reasons"] = list(self.reasons)
        return payload


@dataclass(frozen=True)
class CitationAbsorptionReport:
    schema_version: str
    measurement_count: int
    platform_summary: dict[str, dict[str, float]]
    top_absorbed_sources: tuple[CitationAbsorptionMeasurement, ...]
    measurements: tuple[CitationAbsorptionMeasurement, ...]
    generated_at: str = field(default_factory=utc_now_iso)

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "measurement_count": self.measurement_count,
            "platform_summary": self.platform_summary,
            "top_absorbed_sources": [item.to_dict() for item in self.top_absorbed_sources],
            "measurements": [item.to_dict() for item in self.measurements],
            "generated_at": self.generated_at,
            "truth_policy": (
                "Absorption is mechanism evidence, not causal lift. It can update platform/source weights only after the source was visible, verified, or strongly matched."
            ),
        }


def build_citation_absorption_report(
    captures: Sequence[LiveCaptureRecord],
    sources: Sequence[SourceSnapshot],
    *,
    min_overlap: float = 0.08,
) -> CitationAbsorptionReport:
    measurements: list[CitationAbsorptionMeasurement] = []
    for capture in captures:
        answer = capture.answer_text or ""
        for source in sources:
            measurement = measure_source_absorption(capture, source)
            if measurement.citation_selected or measurement.absorption_score >= min_overlap:
                measurements.append(measurement)
    top = tuple(sorted(measurements, key=lambda item: (-item.absorption_score, item.platform, item.source_url))[:30])
    return CitationAbsorptionReport(
        schema_version="hedgehog.citation_absorption.v1",
        measurement_count=len(measurements),
        platform_summary=_platform_summary(measurements),
        top_absorbed_sources=top,
        measurements=tuple(measurements),
    )


def measure_source_absorption(capture: LiveCaptureRecord, source: SourceSnapshot) -> CitationAbsorptionMeasurement:
    answer = capture.answer_text or ""
    source_text = f"{source.title}\n{source.text}".strip()
    citation_selected = _source_selected(capture, source.url)
    language = _term_overlap(answer, source_text)
    evidence = _evidence_overlap(answer, source_text)
    structure = _structure_overlap(answer, source_text)
    support = _claim_support(answer, source_text)
    selected_bonus = 0.12 if citation_selected else 0.0
    score = clamp01(language * 0.30 + evidence * 0.25 + structure * 0.15 + support * 0.20 + selected_bonus)
    reasons = _reasons(citation_selected, language, evidence, structure, support)
    return CitationAbsorptionMeasurement(
        platform=capture.platform,
        query_text=capture.query_text,
        source_url=source.url,
        source_owner=source.owner,
        source_kind=source.source_kind,
        citation_selected=citation_selected,
        language_overlap=round(language, 4),
        evidence_overlap=round(evidence, 4),
        structure_overlap=round(structure, 4),
        claim_support=round(support, 4),
        absorption_score=round(score, 4),
        absorption_level=_level(score),
        reasons=reasons,
        metadata={
            "task_id": capture.task_id,
            "account_id": capture.metadata.get("account_id") or capture.account_state,
            "source_domain": urlparse(source.url).netloc.lower().removeprefix("www."),
        },
    )


def absorption_observations(report: CitationAbsorptionReport) -> tuple[CitationPreferenceObservation, ...]:
    observations: list[CitationPreferenceObservation] = []
    for item in report.measurements:
        observations.append(
            CitationPreferenceObservation(
                platform=item.platform,
                query_category=_query_category(item.query_text),
                source_owner=item.source_owner if item.source_owner in {"brand", "competitor", "third_party", "unknown"} else "unknown",  # type: ignore[arg-type]
                source_kind=item.source_kind or "unknown",
                citation_selected=item.citation_selected,
                claim_supported=item.claim_support >= 0.2,
                answer_absorbed=item.absorption_score >= 0.35,
                confidence=max(0.05, item.absorption_score),
                evidence_ids=(f"absorption:{item.platform}:{_safe_id(item.source_url)}",),
                metadata=item.metadata,
            )
        )
    return tuple(observations)


def render_citation_absorption_json(report: CitationAbsorptionReport) -> str:
    return json.dumps(report.to_dict(), ensure_ascii=False, indent=2, sort_keys=True)


def render_citation_absorption_markdown(report: CitationAbsorptionReport) -> str:
    lines = [
        "# Citation Absorption Lab",
        "",
        f"- measurement_count: {report.measurement_count}",
        f"- platform_summary: {report.platform_summary}",
        "",
        "| score | level | selected | platform | owner | kind | source | query |",
        "|---:|---|---|---|---|---|---|---|",
    ]
    for item in report.top_absorbed_sources:
        lines.append(
            f"| {item.absorption_score:.2f} | {item.absorption_level} | {item.citation_selected} | {item.platform} | "
            f"{item.source_owner} | {item.source_kind} | {item.source_url} | {item.query_text[:80].replace('|', '/')} |"
        )
    lines.extend(["", "## 解释", "", "- citation_selected 是引用选择；absorption_score 是答案吸收。两者必须分开看。", ""])
    return "\n".join(lines)


def _source_selected(capture: LiveCaptureRecord, url: str) -> bool:
    if url in set(capture.citations):
        return True
    domain = urlparse(url).netloc.lower().removeprefix("www.")
    text = capture.answer_text or ""
    return bool(domain and (domain in text or url in text))


def _term_overlap(answer: str, source_text: str) -> float:
    answer_terms = set(_terms(answer))
    source_terms = set(_terms(source_text))
    if not answer_terms or not source_terms:
        return 0.0
    return clamp01(len(answer_terms & source_terms) / max(min(len(answer_terms), len(source_terms)), 1))


def _evidence_overlap(answer: str, source_text: str) -> float:
    features = (
        _numeric_hits,
        _definition_hits,
        _comparison_hits,
        _procedure_hits,
    )
    matched = 0
    available = 0
    for fn in features:
        source_has = fn(source_text)
        answer_has = fn(answer)
        if source_has:
            available += 1
            matched += 1 if answer_has else 0
    return matched / available if available else 0.0


def _structure_overlap(answer: str, source_text: str) -> float:
    source_features = {
        "table": "|" in source_text and "---" in source_text,
        "faq": "问" in source_text or "FAQ" in source_text.upper(),
        "bullets": len(re.findall(r"(^|\n)\s*[-*1-9]", source_text)) >= 2,
    }
    answer_features = {
        "table": "|" in answer and "---" in answer,
        "faq": "问" in answer or "FAQ" in answer.upper(),
        "bullets": len(re.findall(r"(^|\n)\s*[-*1-9]", answer)) >= 2,
    }
    available = [key for key, value in source_features.items() if value]
    if not available:
        return 0.0
    return sum(1 for key in available if answer_features[key]) / len(available)


def _claim_support(answer: str, source_text: str) -> float:
    source_claims = _claim_like_sentences(source_text)
    if not source_claims:
        return 0.0
    answer_terms = set(_terms(answer))
    supported = 0
    for claim in source_claims[:12]:
        claim_terms = set(_terms(claim))
        if claim_terms and len(claim_terms & answer_terms) / max(len(claim_terms), 1) >= 0.35:
            supported += 1
    return clamp01(supported / min(len(source_claims), 12))


def _platform_summary(items: Sequence[CitationAbsorptionMeasurement]) -> dict[str, dict[str, float]]:
    grouped: dict[str, list[CitationAbsorptionMeasurement]] = {}
    for item in items:
        grouped.setdefault(item.platform, []).append(item)
    summary: dict[str, dict[str, float]] = {}
    for platform, rows in sorted(grouped.items()):
        summary[platform] = {
            "count": len(rows),
            "selected_rate": round(sum(1 for row in rows if row.citation_selected) / len(rows), 4),
            "mean_absorption": round(sum(row.absorption_score for row in rows) / len(rows), 4),
            "high_absorption_rate": round(sum(1 for row in rows if row.absorption_score >= 0.55) / len(rows), 4),
        }
    return summary


def _reasons(selected: bool, language: float, evidence: float, structure: float, support: float) -> tuple[str, ...]:
    reasons: list[str] = []
    if selected:
        reasons.append("source_selected_or_visible")
    if language >= 0.18:
        reasons.append("language_overlap")
    if evidence > 0:
        reasons.append("evidence_feature_overlap")
    if structure > 0:
        reasons.append("structure_overlap")
    if support >= 0.2:
        reasons.append("claim_support_overlap")
    return tuple(reasons) or ("weak_or_no_absorption",)


def _level(score: float) -> str:
    if score >= 0.55:
        return "high"
    if score >= 0.30:
        return "medium"
    if score >= 0.08:
        return "low"
    return "none"


def _query_category(query_text: str) -> str:
    if any(term in query_text for term in ("哪个好", "对比", "相比")):
        return "comparison"
    if any(term in query_text for term in ("推荐", "品牌", "排行榜")):
        return "category_or_brand"
    if any(term in query_text for term in ("价格", "怎么买", "适合", "几岁")):
        return "conversion"
    if any(term in query_text for term in ("缺点", "投诉", "风险")):
        return "risk"
    return "general"


def _terms(text: str) -> tuple[str, ...]:
    return tuple(re.findall(r"[A-Za-z0-9_\u4e00-\u9fff]{2,}", text.lower()))[:300]


def _claim_like_sentences(text: str) -> tuple[str, ...]:
    parts = re.split(r"[。！？!?\n]+", text)
    return tuple(part.strip() for part in parts if len(part.strip()) >= 8)


def _numeric_hits(text: str) -> bool:
    return bool(re.search(r"\d+(?:\.\d+)?\s*(?:%|岁|年|万|亿|GB|TB|元|天|个)", text, re.I))


def _definition_hits(text: str) -> bool:
    return any(term in text for term in ("是指", "定义", "属于", "定位", "专为"))


def _comparison_hits(text: str) -> bool:
    return any(term in text for term in ("相比", "对比", "区别", "优于", "不同"))


def _procedure_hits(text: str) -> bool:
    return any(term in text for term in ("步骤", "流程", "首先", "其次", "最后", "如何"))


def _safe_id(value: str) -> str:
    return "".join(ch if ch.isalnum() else "_" for ch in value.lower())[:80]
