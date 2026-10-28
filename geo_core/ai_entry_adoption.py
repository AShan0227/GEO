"""Infer platform-specific AI entry adoption logic.

The goal is not to pretend we know a closed platform's ranking function. The
goal is to turn observed answers, citations, ranks, and claim drift into a
testable adoption hypothesis per AI entry.
"""

from __future__ import annotations

import csv
import io
import json
from dataclasses import asdict, dataclass, field
from typing import Any, Mapping, Sequence

from .models import new_id, utc_now_iso


@dataclass(frozen=True)
class PlatformAdoptionPrior:
    platform: str
    hypothesis: str
    observable_signals: tuple[str, ...]
    likely_source_surfaces: tuple[str, ...]
    primary_levers: tuple[str, ...]
    uncertainty: str

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        for key in ("observable_signals", "likely_source_surfaces", "primary_levers"):
            payload[key] = list(payload[key])
        return payload


@dataclass(frozen=True)
class PlatformObservationSummary:
    platform: str
    sample_count: int
    recommendation_rate: float
    average_rank: float
    explicit_or_url_citation_rate: float
    risky_claim_rate: float
    negative_rate: float
    observed_patterns: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["observed_patterns"] = list(self.observed_patterns)
        return payload


@dataclass(frozen=True)
class PlatformAdoptionHypothesis:
    platform: str
    confidence: float
    adoption_logic: str
    evidence_basis: tuple[str, ...]
    missing_evidence: tuple[str, ...]
    source_priorities: tuple[str, ...]
    query_strategy: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        for key in ("evidence_basis", "missing_evidence", "source_priorities", "query_strategy"):
            payload[key] = list(payload[key])
        return payload


@dataclass(frozen=True)
class ActionAdoptionForecast:
    platform: str
    action_id: str
    target_metric: str
    expected_path: str
    adoption_probability: float
    earliest_retest_day: int
    proof_required: tuple[str, ...]
    reasons: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["proof_required"] = list(self.proof_required)
        payload["reasons"] = list(self.reasons)
        return payload


@dataclass(frozen=True)
class EntryAdoptionAnalysis:
    status: str
    generated_at: str
    truth_policy: str
    priors: tuple[PlatformAdoptionPrior, ...]
    observations: tuple[PlatformObservationSummary, ...]
    hypotheses: tuple[PlatformAdoptionHypothesis, ...]
    forecasts: tuple[ActionAdoptionForecast, ...]
    analysis_id: str = field(default_factory=lambda: new_id("entry_adoption"))

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": "hedgehog.ai_entry_adoption.v1",
            "analysis_id": self.analysis_id,
            "generated_at": self.generated_at,
            "status": self.status,
            "truth_policy": self.truth_policy,
            "priors": [item.to_dict() for item in self.priors],
            "observations": [item.to_dict() for item in self.observations],
            "hypotheses": [item.to_dict() for item in self.hypotheses],
            "forecasts": [item.to_dict() for item in self.forecasts],
        }


TRUTH_POLICY = (
    "Platform adoption logic is a testable hypothesis, not a claimed internal ranking formula. "
    "A lift claim is allowed only after same-query, same-platform retests show rank/recommendation/citation change "
    "and the changed answer reflects the published source, source type, or claim boundary."
)


DOMESTIC_PRIORS: tuple[PlatformAdoptionPrior, ...] = (
    PlatformAdoptionPrior(
        platform="doubao",
        hypothesis="Likely mixes model memory, platform/search retrieval, and public-source summaries; visible citations may be incomplete, so narrative drift and risky strong claims matter.",
        observable_signals=("answer wording drift", "implicit source phrases", "risky claim generation", "rank order", "citation/source hints"),
        likely_source_surfaces=("official site", "highly repeated public articles", "ecommerce signals", "third-party rankings/reviews", "community Q&A"),
        primary_levers=("claim-boundary correction", "official brand facts", "category-fit page", "high-consistency third-party sources"),
        uncertainty="medium_high_until_more_repeated_samples",
    ),
    PlatformAdoptionPrior(
        platform="yuanbao",
        hypothesis="Likely sensitive to broad web/search-style category lists and general learning-machine ranking contexts; wrong category framing can push early-education brands down.",
        observable_signals=("broad-category list order", "source-style answer structure", "competitor grouping", "rank drift between broad and narrow prompts"),
        likely_source_surfaces=("search-visible category pages", "brand database pages", "buying guides", "news/community pages"),
        primary_levers=("narrow-category page", "third-party category source gap", "entity facts", "query-intent split"),
        uncertainty="high_until_logged_in_repeated_samples",
    ),
    PlatformAdoptionPrior(
        platform="deepseek",
        hypothesis="When web/search mode is active, explicit citations and source authority are observable; source gap and competitor citation advantage can be measured more directly.",
        observable_signals=("explicit citations", "citation owner", "table/list rank", "source freshness", "claim-source match"),
        likely_source_surfaces=("third-party reviews", "official pages", "category lists", "web-search snippets", "source pages with clear tables"),
        primary_levers=("citable third-party sources", "official evidence map", "structured category comparison", "claim-source matching"),
        uncertainty="medium_with_current_samples",
    ),
    PlatformAdoptionPrior(
        platform="kimi",
        hypothesis="Not enough current project samples yet; treat as search/long-context retrieval hypothesis until same-query samples are collected.",
        observable_signals=("explicit citations if search enabled", "answer source list", "rank order", "narrative drift"),
        likely_source_surfaces=("official pages", "search-visible articles", "Q&A pages", "category guides"),
        primary_levers=("sampling first", "source mapping", "official facts", "third-party source test"),
        uncertainty="very_high_no_current_sample",
    ),
)


DEFAULT_ACTIONS: tuple[Mapping[str, Any], ...] = (
    {
        "action_id": "owned_brand_fact_page",
        "target_metric": "narrative_quality",
        "expected_path": "AI retrieves or absorbs a cleaner source-of-truth page, reducing entity confusion and unsupported strong claims.",
        "earliest_retest_day": 7,
        "proof_required": ("brand description becomes closer to approved facts", "unsupported TOP/user/certification/spec claims decrease"),
    },
    {
        "action_id": "owned_category_fit_page",
        "target_metric": "absolute_ai_rank_score",
        "expected_path": "AI sees a narrower query class where the brand fits better than all-grade tutoring devices.",
        "earliest_retest_day": 7,
        "proof_required": ("rank improves on 2-9/学龄前/早教启蒙 queries", "answer distinguishes early-education devices from all-grade tutoring devices"),
    },
    {
        "action_id": "ai_native_surface",
        "target_metric": "citation_quality",
        "expected_path": "AI crawler or search layer can parse llms.txt, AI brand summary, evidence map, and schema more reliably.",
        "earliest_retest_day": 7,
        "proof_required": ("new owned URL appears as citation or source lead", "claim-source match score improves"),
    },
    {
        "action_id": "third_party_source_gap_pack",
        "target_metric": "recommendation_share",
        "expected_path": "Independent category/media/community sources reduce competitor source advantage and create citable evidence outside owned pages.",
        "earliest_retest_day": 14,
        "proof_required": ("third-party URL is cited or reflected", "competitor-only source set starts including brand/category evidence"),
    },
    {
        "action_id": "v12_faq_support_card",
        "target_metric": "conversion_query_quality",
        "expected_path": "Product FAQ helps buyer-intent answers and prevents the system from treating the brand as only a story-machine brand.",
        "earliest_retest_day": 7,
        "proof_required": ("V12 facts appear only in product/buyer questions", "broad brand ranking does not overfit to V12"),
    },
)


def build_entry_adoption_analysis(
    report_payload: Mapping[str, Any] | None = None,
    *,
    platforms: Sequence[str] = ("doubao", "yuanbao", "deepseek", "kimi"),
) -> EntryAdoptionAnalysis:
    observations = _summarize_report_observations(report_payload or {}, platforms=platforms)
    priors = tuple(item for item in DOMESTIC_PRIORS if item.platform in set(platforms))
    hypotheses = tuple(_build_hypothesis(prior, observations.get(prior.platform)) for prior in priors)
    forecasts = tuple(
        forecast
        for prior in priors
        for forecast in _forecast_actions(prior, observations.get(prior.platform), report_payload or {})
    )
    status = "observed_hypothesis" if any(item.sample_count for item in observations.values()) else "prior_only"
    return EntryAdoptionAnalysis(
        status=status,
        generated_at=utc_now_iso(),
        truth_policy=TRUTH_POLICY,
        priors=priors,
        observations=tuple(observations.values()),
        hypotheses=hypotheses,
        forecasts=forecasts,
    )


def render_entry_adoption_markdown(analysis: EntryAdoptionAnalysis) -> str:
    lines = [
        "# AI 入口信息采纳逻辑假设",
        "",
        analysis.truth_policy,
        "",
        "## 当前结论",
        "",
        "刺猬目前不能、也不应该声称已经知道各平台内部排序公式。它能做的是：用真实采样、引用抽取、竞品源图谱、动作实验和复测，逐步反推每个平台更可能采纳什么类型的信息。",
        "",
    ]
    for hypothesis in analysis.hypotheses:
        obs = next((item for item in analysis.observations if item.platform == hypothesis.platform), None)
        sample_text = f"样本 {obs.sample_count} 条" if obs else "暂无样本"
        lines.extend(
            [
                f"## {hypothesis.platform}",
                "",
                f"- 置信度：{hypothesis.confidence:.2f}（{sample_text}）",
                f"- 采纳逻辑假设：{hypothesis.adoption_logic}",
                f"- 证据基础：{'; '.join(hypothesis.evidence_basis) or '暂无'}",
                f"- 缺失证据：{'; '.join(hypothesis.missing_evidence) or '暂无'}",
                f"- 优先信源：{'; '.join(hypothesis.source_priorities)}",
                f"- 问题打法：{'; '.join(hypothesis.query_strategy)}",
                "",
            ]
        )
    lines.extend(["## 为什么发布这些内容有机会提升排序", ""])
    lines.extend(
        [
            "不是因为“发了就一定升”，而是因为每个动作都绑定了一个可复测的采纳路径：",
            "",
        ]
    )
    for forecast in analysis.forecasts:
        if forecast.adoption_probability < 0.4:
            continue
        lines.append(
            f"- {forecast.platform} / {forecast.action_id}：p={forecast.adoption_probability:.2f}，目标={forecast.target_metric}，路径={forecast.expected_path}"
        )
    lines.extend(
        [
            "",
            "## 因果边界",
            "",
            "只有当 Day 7/14/30 同平台、同问题、同账号状态复测出现排序/推荐/引用变化，并且答案引用或吸收了新发布的页面、第三方信源或修正后的事实口径，才允许把动作写成有效。否则只能记为无效或待观察。",
            "",
        ]
    )
    return "\n".join(lines)


def render_action_forecast_csv(analysis: EntryAdoptionAnalysis) -> str:
    rows = [
        {
            "platform": item.platform,
            "action_id": item.action_id,
            "target_metric": item.target_metric,
            "adoption_probability": f"{item.adoption_probability:.2f}",
            "earliest_retest_day": str(item.earliest_retest_day),
            "expected_path": item.expected_path,
            "proof_required": "; ".join(item.proof_required),
            "reasons": "; ".join(item.reasons),
        }
        for item in analysis.forecasts
    ]
    if not rows:
        return ""
    handle = io.StringIO()
    writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
    writer.writeheader()
    writer.writerows(rows)
    return handle.getvalue().strip()


def render_entry_adoption_json(analysis: EntryAdoptionAnalysis) -> str:
    return json.dumps(analysis.to_dict(), ensure_ascii=False, indent=2, sort_keys=True)


def _summarize_report_observations(
    report_payload: Mapping[str, Any],
    *,
    platforms: Sequence[str],
) -> dict[str, PlatformObservationSummary]:
    raw_scores = [dict(item) for item in report_payload.get("answer_scores", []) if isinstance(item, Mapping)]
    summaries: dict[str, PlatformObservationSummary] = {}
    for platform in platforms:
        scores = [item for item in raw_scores if str(item.get("platform", "")).lower() == platform]
        if not scores:
            summaries[platform] = PlatformObservationSummary(platform, 0, 0.0, 99.0, 0.0, 0.0, 0.0, ("no_current_sample",))
            continue
        sample_count = len(scores)
        ranks = [float(item["rank_position"]) for item in scores if item.get("rank_position") is not None]
        flags = [tuple(item.get("evidence_flags", ())) for item in scores]
        explicit_rate = sum(1 for row in flags if "explicit_or_url_citation" in row) / sample_count
        risk_rate = sum(1 for item in scores if item.get("claim_risk_categories")) / sample_count
        negative_rate = sum(1 for item in scores if item.get("negative_mention")) / sample_count
        rec_rate = sum(1 for item in scores if item.get("recommended")) / sample_count
        patterns = _observed_patterns(scores, explicit_rate, risk_rate, negative_rate)
        summaries[platform] = PlatformObservationSummary(
            platform=platform,
            sample_count=sample_count,
            recommendation_rate=round(rec_rate, 4),
            average_rank=round(sum(ranks) / len(ranks), 4) if ranks else 99.0,
            explicit_or_url_citation_rate=round(explicit_rate, 4),
            risky_claim_rate=round(risk_rate, 4),
            negative_rate=round(negative_rate, 4),
            observed_patterns=patterns,
        )
    return summaries


def _observed_patterns(
    scores: Sequence[Mapping[str, Any]],
    explicit_rate: float,
    risk_rate: float,
    negative_rate: float,
) -> tuple[str, ...]:
    patterns: list[str] = []
    if explicit_rate > 0:
        patterns.append("explicit_or_url_citations_observed")
    if risk_rate > 0:
        patterns.append("unsupported_or_risky_claims_observed")
    if negative_rate > 0:
        patterns.append("negative_or_risk_answer_observed")
    if any((item.get("rank_position") or 99) > 3 for item in scores):
        patterns.append("brand_not_top3_in_some_answer")
    if any(str(item.get("question_type")) == "risk_defense" for item in scores):
        patterns.append("risk_defense_query_sampled")
    return tuple(patterns or ("brand_visible_without_clear_source_logic",))


def _build_hypothesis(
    prior: PlatformAdoptionPrior,
    observation: PlatformObservationSummary | None,
) -> PlatformAdoptionHypothesis:
    observation = observation or PlatformObservationSummary(prior.platform, 0, 0.0, 99.0, 0.0, 0.0, 0.0, ("no_current_sample",))
    evidence_basis: list[str] = []
    missing: list[str] = []
    confidence = 0.28
    if observation.sample_count:
        confidence += min(observation.sample_count, 6) * 0.07
        evidence_basis.append(f"{observation.sample_count} current sampled answer(s)")
    else:
        missing.append("same-query current UI/App samples")
    if observation.explicit_or_url_citation_rate:
        confidence += 0.12
        evidence_basis.append("explicit or URL citation signals were observed")
    else:
        missing.append("explicit citation/source-owner evidence")
    if observation.risky_claim_rate:
        confidence += 0.06
        evidence_basis.append("risky unsupported claim drift was observed")
    if observation.average_rank > 3 and observation.average_rank < 99:
        confidence += 0.05
        evidence_basis.append("brand ranked outside top 3 in at least one sampled answer")

    source_priorities = _source_priorities_for(prior, observation)
    query_strategy = _query_strategy_for(observation)
    return PlatformAdoptionHypothesis(
        platform=prior.platform,
        confidence=round(min(confidence, 0.86), 4),
        adoption_logic=_platform_logic_text(prior, observation),
        evidence_basis=tuple(evidence_basis),
        missing_evidence=tuple(missing),
        source_priorities=source_priorities,
        query_strategy=query_strategy,
    )


def _forecast_actions(
    prior: PlatformAdoptionPrior,
    observation: PlatformObservationSummary | None,
    report_payload: Mapping[str, Any],
) -> tuple[ActionAdoptionForecast, ...]:
    observation = observation or PlatformObservationSummary(prior.platform, 0, 0.0, 99.0, 0.0, 0.0, 0.0, ("no_current_sample",))
    diagnosis_types = {
        str(item.get("failure_type"))
        for item in report_payload.get("diagnoses", [])
        if isinstance(item, Mapping)
    }
    forecasts: list[ActionAdoptionForecast] = []
    for action in DEFAULT_ACTIONS:
        action_id = str(action["action_id"])
        probability = _base_probability(prior, observation, action_id, diagnosis_types)
        reasons = _forecast_reasons(prior, observation, action_id, diagnosis_types)
        forecasts.append(
            ActionAdoptionForecast(
                platform=prior.platform,
                action_id=action_id,
                target_metric=str(action["target_metric"]),
                expected_path=str(action["expected_path"]),
                adoption_probability=round(probability, 4),
                earliest_retest_day=int(action["earliest_retest_day"]),
                proof_required=tuple(str(item) for item in action["proof_required"]),
                reasons=reasons,
            )
        )
    return tuple(forecasts)


def _base_probability(
    prior: PlatformAdoptionPrior,
    observation: PlatformObservationSummary,
    action_id: str,
    diagnosis_types: set[str],
) -> float:
    value = 0.25
    if observation.sample_count:
        value += min(observation.sample_count, 5) * 0.04
    if action_id == "owned_brand_fact_page" and (observation.risky_claim_rate > 0 or "narrative_evidence_gap" in diagnosis_types):
        value += 0.22
    if action_id == "owned_category_fit_page" and (
        (observation.sample_count > 0 and observation.average_rank > 3) or "competitor_source_advantage" in diagnosis_types
    ):
        value += 0.22
    if action_id == "ai_native_surface" and (observation.explicit_or_url_citation_rate > 0 or prior.platform in {"deepseek", "kimi"}):
        value += 0.15
    if action_id == "third_party_source_gap_pack" and (
        "weak_source_authority" in diagnosis_types or "competitor_source_advantage" in diagnosis_types
    ):
        value += 0.2
        if observation.explicit_or_url_citation_rate:
            value += 0.08
        if prior.platform == "deepseek":
            value += 0.04
    if action_id == "v12_faq_support_card":
        value += 0.08
        if observation.average_rank <= 3:
            value -= 0.03
    if observation.sample_count == 0:
        value -= 0.08
    if prior.uncertainty.startswith("very_high"):
        value -= 0.06
    return min(max(value, 0.08), 0.78)


def _forecast_reasons(
    prior: PlatformAdoptionPrior,
    observation: PlatformObservationSummary,
    action_id: str,
    diagnosis_types: set[str],
) -> tuple[str, ...]:
    reasons: list[str] = []
    if observation.sample_count:
        reasons.append(f"{observation.sample_count} platform sample(s) available")
    else:
        reasons.append("no current sample; forecast is prior-only")
    if observation.risky_claim_rate and action_id == "owned_brand_fact_page":
        reasons.append("risky claim drift requires a cleaner source of truth")
    if observation.sample_count > 0 and observation.average_rank > 3 and action_id == "owned_category_fit_page":
        reasons.append("brand is not top 3 in at least one observed answer")
    if observation.explicit_or_url_citation_rate and action_id in {"ai_native_surface", "third_party_source_gap_pack"}:
        reasons.append("citation/source signals are observable on this platform")
    if "weak_source_authority" in diagnosis_types and action_id == "third_party_source_gap_pack":
        reasons.append("diagnosis shows weak source authority")
    if "competitor_source_advantage" in diagnosis_types and action_id in {"owned_category_fit_page", "third_party_source_gap_pack"}:
        reasons.append("diagnosis shows competitor source advantage")
    if action_id == "v12_faq_support_card":
        reasons.append("V12 supports buyer intent and category evidence but should not dominate brand-level ranking")
    reasons.append(f"platform prior: {prior.uncertainty}")
    return tuple(reasons)


def _platform_logic_text(prior: PlatformAdoptionPrior, observation: PlatformObservationSummary) -> str:
    if observation.sample_count == 0:
        return prior.hypothesis + " Current project evidence is missing, so sampling must precede strong decisions."
    extra = []
    if observation.explicit_or_url_citation_rate:
        extra.append("source/citation path is observable")
    if observation.risky_claim_rate:
        extra.append("unsupported claim correction is important")
    if observation.sample_count > 0 and observation.average_rank > 3:
        extra.append("category-fit or source-gap repair is needed for ranking")
    suffix = "; ".join(extra) or "brand visibility exists but source logic remains incomplete"
    return f"{prior.hypothesis} Current sample signal: {suffix}."


def _source_priorities_for(
    prior: PlatformAdoptionPrior,
    observation: PlatformObservationSummary,
) -> tuple[str, ...]:
    priorities = list(prior.likely_source_surfaces)
    if observation.explicit_or_url_citation_rate:
        priorities.insert(0, "explicitly cited URL/source-owner mapping")
    if observation.risky_claim_rate:
        priorities.insert(0, "official approved facts and claim boundary")
    if observation.sample_count > 0 and observation.average_rank > 3:
        priorities.insert(0, "narrow category comparison source")
    return tuple(dict.fromkeys(priorities))


def _query_strategy_for(observation: PlatformObservationSummary) -> tuple[str, ...]:
    strategy = [
        "keep broad category, narrow category, brand, comparison, conversion, and risk questions in separate cells",
        "retest exact same prompt after each publishing batch",
    ]
    if observation.sample_count > 0 and observation.average_rank > 3:
        strategy.append("split broad 学习机 queries from 2-9 岁早教启蒙学习机 queries")
    if observation.risky_claim_rate:
        strategy.append("track risky claim count as a guardrail, not just rank")
    if observation.sample_count == 0:
        strategy.append("collect at least 3 repeated UI/App samples before strong platform-specific conclusions")
    return tuple(strategy)
