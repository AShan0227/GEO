"""Platform adoption function candidates from repeated AI-entry probes."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from typing import Any, Mapping, Sequence

from .models import utc_now_iso


@dataclass(frozen=True)
class PlatformAdoptionFunctionCandidate:
    platform: str
    sample_count: int
    status: str
    recommendation_rate: float
    top3_rate: float
    average_rank: float
    source_disclosure_rate: float
    visible_source_link_rate: float
    average_reference_count: float
    average_search_result_count: float
    weights: dict[str, float]
    dominant_signals: tuple[str, ...]
    action_bias: tuple[str, ...]
    retest_requirements: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["dominant_signals"] = list(self.dominant_signals)
        payload["action_bias"] = list(self.action_bias)
        payload["retest_requirements"] = list(self.retest_requirements)
        return payload


@dataclass(frozen=True)
class PlatformAdoptionFunctionReport:
    schema_version: str
    generated_at: str
    status: str
    query_scope: str
    candidates: tuple[PlatformAdoptionFunctionCandidate, ...]
    truth_policy: str = (
        "These are platform adoption-function candidates derived from repeated same-query observations. "
        "They guide action experiments, but they are not causal lift claims until treatment/holdout and retest evidence confirms them."
    )
    next_steps: tuple[str, ...] = field(default_factory=tuple)

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "generated_at": self.generated_at,
            "status": self.status,
            "query_scope": self.query_scope,
            "candidates": [item.to_dict() for item in self.candidates],
            "truth_policy": self.truth_policy,
            "next_steps": list(self.next_steps),
        }


def build_platform_adoption_function_report(
    blackbox_payload: Mapping[str, Any],
    source_disclosure_payload: Mapping[str, Any] | None = None,
    *,
    query_scope: str,
    required_samples: int = 30,
) -> PlatformAdoptionFunctionReport:
    summaries = {str(item.get("platform")): dict(item) for item in blackbox_payload.get("summaries", []) if isinstance(item, Mapping)}
    estimates = {str(item.get("platform")): dict(item) for item in blackbox_payload.get("weight_estimates", []) if isinstance(item, Mapping)}
    disclosures = {
        str(item.get("platform")): dict(item)
        for item in (source_disclosure_payload or {}).get("platform_summaries", [])
        if isinstance(item, Mapping)
    }
    platforms = sorted(set(summaries) | set(estimates) | set(disclosures))
    candidates: list[PlatformAdoptionFunctionCandidate] = []
    for platform in platforms:
        summary = summaries.get(platform, {})
        estimate = estimates.get(platform, {})
        disclosure = disclosures.get(platform, {})
        sample_count = int(summary.get("sample_count") or 0)
        weights = {str(k): float(v) for k, v in dict(estimate.get("weights") or {}).items()}
        source_disclosure_rate = float(summary.get("source_disclosure_rate") or disclosure.get("disclosure_rate") or 0.0)
        visible_source_link_rate = float(summary.get("visible_source_link_rate") or 0.0)
        candidate = PlatformAdoptionFunctionCandidate(
            platform=platform,
            sample_count=sample_count,
            status="candidate_ready" if sample_count >= required_samples else "underpowered",
            recommendation_rate=float(summary.get("recommendation_rate") or 0.0),
            top3_rate=float(summary.get("top3_rate") or 0.0),
            average_rank=float(summary.get("average_rank") or 99.0),
            source_disclosure_rate=source_disclosure_rate,
            visible_source_link_rate=visible_source_link_rate,
            average_reference_count=float(summary.get("average_reference_count") or disclosure.get("avg_reference_count") or 0.0),
            average_search_result_count=float(summary.get("average_search_result_count") or disclosure.get("avg_search_result_count") or 0.0),
            weights=weights,
            dominant_signals=_dominant_signals(weights, source_disclosure_rate, visible_source_link_rate),
            action_bias=_action_bias(platform, weights, source_disclosure_rate, visible_source_link_rate),
            retest_requirements=_retest_requirements(platform),
        )
        candidates.append(candidate)
    ready = [item for item in candidates if item.status == "candidate_ready"]
    status = "all_platform_candidates_ready" if candidates and len(ready) == len(candidates) else "partial_candidates"
    return PlatformAdoptionFunctionReport(
        schema_version="hedgehog.platform_adoption_function.v1",
        generated_at=utc_now_iso(),
        status=status,
        query_scope=query_scope,
        candidates=tuple(candidates),
        next_steps=(
            "Use candidates to choose treatment actions, not to claim lift.",
            "Run treatment/holdout publishing batches against the same query family.",
            "Retest Day 7/14/30 with the same prompt, platform, account pool, and source-disclosure capture.",
        ),
    )


def render_platform_adoption_function_json(report: PlatformAdoptionFunctionReport) -> str:
    return json.dumps(report.to_dict(), ensure_ascii=False, indent=2, sort_keys=True)


def render_platform_adoption_function_markdown(report: PlatformAdoptionFunctionReport) -> str:
    lines = [
        "# 平台采纳函数候选",
        "",
        f"- status: {report.status}",
        f"- query_scope: {report.query_scope}",
        "",
        report.truth_policy,
        "",
        "| platform | samples | rec_rate | top3 | avg_rank | source_disclosure | visible_link | top signals | action bias |",
        "|---|---:|---:|---:|---:|---:|---:|---|---|",
    ]
    for item in report.candidates:
        lines.append(
            f"| {item.platform} | {item.sample_count} | {item.recommendation_rate:.2f} | {item.top3_rate:.2f} | "
            f"{item.average_rank:.2f} | {item.source_disclosure_rate:.2f} | {item.visible_source_link_rate:.2f} | "
            f"{', '.join(item.dominant_signals)} | {'; '.join(item.action_bias)} |"
        )
    lines.extend(["", "## Retest Requirements", ""])
    for item in report.candidates:
        lines.append(f"- {item.platform}: {'; '.join(item.retest_requirements)}")
    lines.extend(["", "## Next Steps", ""])
    lines.extend(f"- {step}" for step in report.next_steps)
    lines.append("")
    return "\n".join(lines)


def _dominant_signals(weights: Mapping[str, float], disclosure_rate: float, visible_link_rate: float) -> tuple[str, ...]:
    ranked = [key for key, value in sorted(weights.items(), key=lambda item: -item[1]) if value >= 0.08]
    if disclosure_rate >= 0.9:
        ranked.append("source_disclosure_observable")
    if visible_link_rate >= 0.8:
        ranked.append("visible_source_links_observable")
    return tuple(dict.fromkeys(ranked[:5]))


def _action_bias(platform: str, weights: Mapping[str, float], disclosure_rate: float, visible_link_rate: float) -> tuple[str, ...]:
    actions: list[str] = []
    if weights.get("reputation_safety", 0.0) >= 0.25:
        actions.append("claim_boundary_and_reputation_repair")
    if weights.get("source_authority", 0.0) >= 0.18 or visible_link_rate >= 0.8:
        actions.append("third_party_citable_source_pack")
    if weights.get("entity_clarity", 0.0) >= 0.18:
        actions.append("owned_entity_and_category_fact_page")
    if disclosure_rate >= 0.9:
        actions.append("source_disclosure_trace_retest")
    if platform == "kimi" and "third_party_citable_source_pack" not in actions:
        actions.append("search_candidate_pool_expansion")
    if platform == "doubao" and "claim_boundary_and_reputation_repair" not in actions:
        actions.append("high_consistency_public_narrative")
    return tuple(dict.fromkeys(actions or ["continue_sampling_before_action"]))


def _retest_requirements(platform: str) -> tuple[str, ...]:
    base = [
        "same query text",
        "same account-pool policy",
        "main/source/weight turns in one conversation",
        "Day 7/14/30 retest after action",
    ]
    if platform in {"kimi", "deepseek"}:
        base.append("verify visible citation and source absorption")
    if platform == "doubao":
        base.append("track reference-count disclosure even when URLs are hidden")
    if platform == "yuanbao":
        base.append("track visible-link stability and rank variance")
    return tuple(base)
