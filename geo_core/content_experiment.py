"""Content publishing experiments for black-box GEO learning.

Content volume is not a north-star metric. Large-scale publishing becomes useful
only when each publication is treated as an experiment with a hypothesis,
variables, visibility evidence, retest metrics, attribution, and learning.
"""

from __future__ import annotations

import csv
import io
import json
from dataclasses import asdict, dataclass, field, replace
from typing import Any, Literal, Mapping, Sequence

from .models import new_id, utc_now_iso


IndexStatus = Literal["unknown", "not_published", "published", "crawlable", "indexed", "ai_visible"]
AttributionStatus = Literal["uncertain", "observed", "mechanism_supported", "causal_likely"]
FeedbackStatus = Literal[
    "insufficient_retest",
    "no_crawl_no_index",
    "crawled_not_cited",
    "cited_no_rank_lift",
    "rank_lift_without_citation",
    "reputation_lift_only",
    "positive_rank_and_citation",
]

TRUTH_POLICY = (
    "Large-scale publishing is an experiment source, not proof of effectiveness. "
    "Do not claim causality without baseline, retest, mechanism evidence, and holdout or controlled rollout support."
)

FEEDBACK_CRAWLED_BUT_NOT_CITED = "crawled_not_cited"
FEEDBACK_CITED_BUT_NO_RANK_LIFT = "cited_no_rank_lift"
FEEDBACK_RANK_LIFT_WITHOUT_EXPLICIT_CITATION = "rank_lift_without_citation"
FEEDBACK_REPUTATION_IMPROVED_NO_RANK_LIFT = "reputation_lift_only"
FEEDBACK_NO_CRAWL_NO_INDEX = "no_crawl_no_index"


@dataclass(frozen=True)
class ExperimentMetricSnapshot:
    recommendation_share: float = 0.0
    absolute_rank_score: float = 0.0
    citation_quality: float = 0.0
    narrative_quality: float = 0.0
    evidence_confidence: float = 0.0

    def to_dict(self) -> dict[str, float]:
        return {
            "recommendation_share": round(_clamp01(self.recommendation_share), 4),
            "absolute_rank_score": round(_clamp01(self.absolute_rank_score), 4),
            "citation_quality": round(_clamp01(self.citation_quality), 4),
            "narrative_quality": round(_clamp01(self.narrative_quality), 4),
            "evidence_confidence": round(_clamp01(self.evidence_confidence), 4),
        }


@dataclass(frozen=True)
class ContentExperimentAction:
    action_id: str
    brand: str
    hypothesis: str
    query_family: str
    platform_target: str
    content_type: str
    channel: str
    variables_under_test: tuple[str, ...]
    publish_url: str = ""
    index_status: IndexStatus = "unknown"
    content_quality_score: float = 0.5
    baseline_metrics: ExperimentMetricSnapshot = field(default_factory=ExperimentMetricSnapshot)
    retest_metrics: ExperimentMetricSnapshot | None = None
    attribution_level: AttributionStatus = "uncertain"
    learning: str = ""
    ai_adoption_probability: float = 0.5
    expected_rank_lift: float = 0.1
    expected_citation_lift: float = 0.1
    query_business_value: float = 0.5
    information_gain: float = 0.5
    channel_authority: float = 0.5
    compliance_safety: float = 0.8
    production_cost: float = 1.0
    publish_friction: float = 1.0
    indexing_delay: float = 1.0
    saturation_risk: float = 0.2
    observed_ai_cited: bool = False
    observed_crawled: bool = False
    observed_indexed: bool = False
    created_at: str = field(default_factory=utc_now_iso)
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["variables_under_test"] = list(self.variables_under_test)
        payload["baseline_metrics"] = self.baseline_metrics.to_dict()
        payload["retest_metrics"] = self.retest_metrics.to_dict() if self.retest_metrics else None
        payload["truth_policy"] = TRUTH_POLICY
        return payload

    def render_json(self) -> str:
        return render_json(self)


@dataclass(frozen=True)
class ContentExperimentScore:
    action_id: str
    score: float
    numerator: float
    denominator: float
    formula: str
    factors: dict[str, float]
    missing_evidence: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "action_id": self.action_id,
            "score": self.score,
            "numerator": self.numerator,
            "denominator": self.denominator,
            "formula": self.formula,
            "factors": dict(self.factors),
            "formula_inputs": _formula_inputs(self.factors),
            "missing_evidence": list(self.missing_evidence),
            "truth_policy": TRUTH_POLICY,
        }

    def render_json(self) -> str:
        return render_json(self)


@dataclass(frozen=True)
class PublishPriority:
    action_id: str
    rank: int
    priority_score: float
    score: ContentExperimentScore
    recommendation: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "action_id": self.action_id,
            "rank": self.rank,
            "priority_score": self.priority_score,
            "score": self.score.to_dict(),
            "recommendation": self.recommendation,
            "truth_policy": TRUTH_POLICY,
        }

    def render_json(self) -> str:
        return render_json(self)


@dataclass(frozen=True)
class ExperimentFeedback:
    action_id: str
    status: FeedbackStatus
    reason: str
    next_action: str
    metric_lifts: dict[str, float]
    attribution_level: AttributionStatus
    can_update_methodology: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "action_id": self.action_id,
            "status": self.status,
            "reason": self.reason,
            "next_action": self.next_action,
            "metric_lifts": dict(self.metric_lifts),
            "attribution_level": self.attribution_level,
            "can_update_methodology": self.can_update_methodology,
            "can_claim_causality": self.can_claim_causality,
            "truth_policy": TRUTH_POLICY,
        }

    @property
    def can_claim_causality(self) -> bool:
        return self.attribution_level == "causal_likely" and bool(self.metric_lifts)

    def render_json(self) -> str:
        return render_json(self)


@dataclass(frozen=True)
class ActionExperimentLibrary:
    project_id: str
    brand: str
    actions: tuple[ContentExperimentAction, ...]
    generated_at: str = field(default_factory=utc_now_iso)
    library_id: str = field(default_factory=lambda: new_id("content_exp_lib"))

    def to_dict(self) -> dict[str, Any]:
        scores = rank_publish_actions(self.actions)
        feedback = tuple(classify_experiment_feedback(action) for action in self.actions)
        return {
            "schema_version": "hedgehog.content_experiment_library.v1",
            "library_id": self.library_id,
            "project_id": self.project_id,
            "brand": self.brand,
            "generated_at": self.generated_at,
            "summary": {
                "action_count": len(self.actions),
                "retest_count": sum(1 for item in self.actions if item.retest_metrics is not None),
                "ai_visible_count": sum(1 for item in self.actions if item.index_status == "ai_visible" or item.observed_ai_cited),
                "methodology_update_count": sum(1 for item in feedback if item.can_update_methodology),
            },
            "actions": [item.to_dict() for item in self.actions],
            "ranked_actions": [item.to_dict() for item in scores],
            "publish_priorities": [item.to_dict() for item in rank_publish_priorities(self.actions)],
            "feedback": [item.to_dict() for item in feedback],
            "truth_policy": TRUTH_POLICY,
        }

    def render_json(self) -> str:
        return render_json(self)


def score_content_experiment(action: ContentExperimentAction) -> ContentExperimentScore:
    factors = {
        "ai_adoption_probability": _clamp01(action.ai_adoption_probability),
        "expected_rank_lift": _clamp01(action.expected_rank_lift),
        "expected_citation_lift": _clamp01(action.expected_citation_lift),
        "query_business_value": _clamp01(action.query_business_value),
        "information_gain": _clamp01(action.information_gain),
        "content_quality_score": _clamp01(action.content_quality_score),
        "channel_authority": _clamp01(action.channel_authority),
        "compliance_safety": _clamp01(action.compliance_safety),
        "production_cost": max(action.production_cost, 0.0),
        "publish_friction": max(action.publish_friction, 0.0),
        "indexing_delay": max(action.indexing_delay, 0.0),
        "saturation_risk": max(action.saturation_risk, 0.0),
    }
    numerator = (
        factors["ai_adoption_probability"]
        * max(factors["expected_rank_lift"], 0.01)
        * max(factors["expected_citation_lift"], 0.01)
        * factors["query_business_value"]
        * factors["information_gain"]
        * factors["content_quality_score"]
        * factors["channel_authority"]
        * factors["compliance_safety"]
    )
    denominator = max(
        factors["production_cost"]
        + factors["publish_friction"]
        + factors["indexing_delay"]
        + factors["saturation_risk"],
        0.1,
    )
    missing = _missing_evidence(action)
    confidence_penalty = 0.8 if missing else 1.0
    score = numerator / denominator * confidence_penalty
    return ContentExperimentScore(
        action_id=action.action_id,
        score=round(score, 6),
        numerator=round(numerator, 6),
        denominator=round(denominator, 4),
        formula=(
            "AIAdoptionProbability*ExpectedRankLift*ExpectedCitationLift*QueryBusinessValue*"
            "InformationGain*ContentQualityScore*ChannelAuthority*ComplianceSafety/"
            "(Cost+PublishFriction+IndexDelay+SaturationRisk)"
        ),
        factors=factors,
        missing_evidence=missing,
    )


def rank_publish_actions(actions: Sequence[ContentExperimentAction]) -> tuple[ContentExperimentScore, ...]:
    return tuple(sorted((score_content_experiment(action) for action in actions), key=lambda item: item.score, reverse=True))


def rank_publish_priorities(actions: Sequence[ContentExperimentAction]) -> tuple[PublishPriority, ...]:
    scores = rank_publish_actions(actions)
    return tuple(
        PublishPriority(
            action_id=score.action_id,
            rank=index + 1,
            priority_score=score.score,
            score=score,
            recommendation=_priority_recommendation(score),
        )
        for index, score in enumerate(scores)
    )


def classify_experiment_feedback(
    action: ContentExperimentAction,
    *,
    lift_threshold: float = 0.03,
) -> ExperimentFeedback:
    if action.retest_metrics is None:
        return ExperimentFeedback(
            action.action_id,
            "insufficient_retest",
            "No retest metrics have been recorded, so this publication cannot update effectiveness claims.",
            "Run Day 7/14/30 retest with the same platform, query family, account state, and holdout queries.",
            metric_lifts={},
            attribution_level=action.attribution_level,
            can_update_methodology=False,
        )

    lifts = _metric_lifts(action.baseline_metrics, action.retest_metrics)
    rank_lift = lifts["absolute_rank_score"]
    citation_lift = lifts["citation_quality"]
    narrative_lift = lifts["narrative_quality"]
    cited = action.observed_ai_cited or citation_lift > lift_threshold
    visible = action.index_status in {"crawlable", "indexed", "ai_visible"} or action.observed_crawled or action.observed_indexed

    if not visible:
        status: FeedbackStatus = "no_crawl_no_index"
        reason = "The asset has no crawl/index visibility evidence; do not judge the content strategy yet."
        next_action = "Fix publication URL, robots/noindex, sitemap, IndexNow/Bing submission, and page rendering first."
    elif not cited and citation_lift <= lift_threshold and rank_lift <= lift_threshold:
        status = "crawled_not_cited"
        reason = "The asset is visible, but no citation or rank movement is observed."
        next_action = "Increase source authority, add evidence density, improve structure, or test a closer-to-entry channel."
    elif cited and rank_lift <= lift_threshold:
        status = "cited_no_rank_lift"
        reason = "AI appears to cite or reflect the asset, but absolute rank has not moved enough."
        next_action = "Treat as citation/narrative learning; combine with stronger category or third-party authority actions."
    elif rank_lift > lift_threshold and not cited:
        status = "rank_lift_without_citation"
        reason = "Rank improved without explicit citation; this may be hidden adoption or platform variance."
        next_action = "Repeat retest and inspect source graph before upgrading attribution."
    elif narrative_lift > lift_threshold and rank_lift <= lift_threshold:
        status = "reputation_lift_only"
        reason = "Narrative or reputation quality improved without rank lift."
        next_action = "Keep as a guardrail action, not a rank-growth action."
    else:
        status = "positive_rank_and_citation"
        reason = "Rank and citation/narrative signals improved together."
        next_action = "Update Strategy Memory according to attribution level and test adjacent query families."

    can_update = status in {"positive_rank_and_citation", "cited_no_rank_lift", "reputation_lift_only"} and action.attribution_level in {
        "observed",
        "mechanism_supported",
        "causal_likely",
    }
    return ExperimentFeedback(
        action.action_id,
        status,
        reason,
        next_action,
        metric_lifts=lifts,
        attribution_level=action.attribution_level,
        can_update_methodology=can_update,
    )


def build_content_experiment_library(
    *,
    project_id: str,
    brand: str,
    actions: Sequence[ContentExperimentAction],
) -> ActionExperimentLibrary:
    return ActionExperimentLibrary(project_id=project_id, brand=brand, actions=tuple(actions))


def build_content_experiment_plan(
    *,
    project_id: str,
    brand: str,
    publish_actions: Sequence[Mapping[str, Any]],
    platforms: Sequence[str] = ("doubao", "yuanbao", "deepseek", "kimi"),
    sample_policy: Mapping[str, Any] | None = None,
    evidence_boundary: Mapping[str, Any] | None = None,
) -> ActionExperimentLibrary:
    platform_target = ",".join(platforms) if platforms else "domestic_ai_entries"
    actions = build_actions_from_publish_queue(
        publish_actions,
        project_id=project_id,
        brand=brand,
        platform_target=platform_target,
    )
    return ActionExperimentLibrary(
        project_id=project_id,
        brand=brand,
        actions=tuple(
            replace(
                action,
                metadata={
                    **dict(action.metadata),
                    "sample_policy": dict(sample_policy or {}),
                    "evidence_boundary": dict(evidence_boundary or {}),
                },
            )
            for action in actions
        ),
    )


def classify_content_experiment_feedback(
    *,
    project_id: str,
    brand: str,
    actions: Sequence[Mapping[str, Any]],
    observations: Mapping[str, Any],
    retest_day: int = 7,
    sample_policy: Mapping[str, Any] | None = None,
    evidence_boundary: Mapping[str, Any] | None = None,
) -> ActionExperimentLibrary:
    action_objects = tuple(_action_from_mapping(item, project_id=project_id, brand=brand) for item in actions)
    observations_by_action = load_observations_by_action(observations)
    updated = apply_observations(action_objects, observations_by_action)
    return ActionExperimentLibrary(
        project_id=project_id,
        brand=brand,
        actions=tuple(
            replace(
                action,
                metadata={
                    **dict(action.metadata),
                    "retest_day": retest_day,
                    "sample_policy": dict(sample_policy or {}),
                    "evidence_boundary": dict(evidence_boundary or {}),
                },
            )
            for action in updated
        ),
    )


def render_content_experiment_plan_json(library: ActionExperimentLibrary) -> str:
    return render_content_experiment_json(library)


def render_content_experiment_plan_markdown(library: ActionExperimentLibrary) -> str:
    return render_content_experiment_markdown(library)


def render_content_experiment_feedback_json(library: ActionExperimentLibrary) -> str:
    return render_content_experiment_json(library)


def render_content_experiment_feedback_markdown(library: ActionExperimentLibrary) -> str:
    return render_content_experiment_markdown(library)


def build_actions_from_publish_queue(
    rows: Sequence[Mapping[str, Any]],
    *,
    project_id: str,
    brand: str,
    platform_target: str = "domestic_ai_entries",
) -> tuple[ContentExperimentAction, ...]:
    actions: list[ContentExperimentAction] = []
    for index, row in enumerate(rows, start=1):
        asset = str(row.get("asset") or row.get("path") or f"asset_{index}")
        target = str(row.get("publish_target") or row.get("channel") or "unknown")
        mechanism = str(row.get("ranking_mechanism") or row.get("mechanism") or "")
        variables = tuple(item for item in mechanism.split(";") if item)
        content_type = _content_type_from_asset(asset, target)
        channel = _channel_from_publish_target(target)
        query_family = _query_family_from_mechanism(mechanism, asset)
        defaults = _default_factors(channel, content_type, query_family, variables)
        action_id = str(row.get("action_id") or f"{project_id}_publish_{index:03d}")
        actions.append(
            ContentExperimentAction(
                action_id=action_id,
                brand=brand,
                hypothesis=(
                    f"Publishing {asset} to {target} may improve {mechanism or 'AI adoption'} "
                    f"for {query_family} queries."
                ),
                query_family=query_family,
                platform_target=platform_target,
                content_type=content_type,
                channel=channel,
                variables_under_test=variables or (content_type, channel),
                publish_url=str(row.get("published_url") or row.get("url") or ""),
                index_status="not_published" if not row.get("published_url") and not row.get("url") else "published",
                metadata={"source_publish_row": dict(row), "asset": asset, "project_id": project_id},
                **defaults,
            )
        )
    return tuple(actions)


def parse_publish_queue_text(text: str) -> tuple[dict[str, str], ...]:
    if not text.strip():
        return ()
    return tuple(dict(row) for row in csv.DictReader(io.StringIO(text)))


def load_observations_by_action(payload: Mapping[str, Any]) -> dict[str, Mapping[str, Any]]:
    observations = payload.get("observations", payload)
    if isinstance(observations, Mapping):
        return {str(key): value for key, value in observations.items() if isinstance(value, Mapping)}
    if isinstance(observations, Sequence) and not isinstance(observations, (str, bytes)):
        result = {}
        for item in observations:
            if isinstance(item, Mapping) and item.get("action_id"):
                result[str(item["action_id"])] = item
        return result
    return {}


def apply_observations(
    actions: Sequence[ContentExperimentAction],
    observations_by_action: Mapping[str, Mapping[str, Any]],
) -> tuple[ContentExperimentAction, ...]:
    updated: list[ContentExperimentAction] = []
    for action in actions:
        observation = observations_by_action.get(action.action_id)
        if not observation:
            updated.append(action)
            continue
        updated.append(_action_with_observation(action, observation))
    return tuple(updated)


def render_content_experiment_json(library: ActionExperimentLibrary) -> str:
    return render_json(library)


def render_json(value: Any) -> str:
    if hasattr(value, "to_dict"):
        payload = value.to_dict()
    elif hasattr(value, "__dataclass_fields__"):
        payload = asdict(value)
    else:
        payload = value
    return json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True)


def render_content_experiment_markdown(library: ActionExperimentLibrary) -> str:
    payload = library.to_dict()
    lines = [
        "# 内容发布动作实验库",
        "",
        f"- 项目：{library.project_id}",
        f"- 品牌：{library.brand}",
        f"- 动作数：{payload['summary']['action_count']}",
        f"- 已复测：{payload['summary']['retest_count']}",
        f"- 可更新方法论：{payload['summary']['methodology_update_count']}",
        "",
        "## 发布优先级",
        "",
        "| action_id | score | channel | content_type | query_family | hypothesis |",
        "|---|---:|---|---|---|---|",
    ]
    action_by_id = {action.action_id: action for action in library.actions}
    for score in payload["ranked_actions"]:
        action = action_by_id[str(score["action_id"])]
        hypothesis = action.hypothesis.replace("|", "/")[:100]
        lines.append(
            f"| {action.action_id} | {score['score']:.6f} | {action.channel} | {action.content_type} | "
            f"{action.query_family} | {hypothesis} |"
        )
    lines.extend(["", "## 反馈分类", "", "| action_id | status | next_action |", "|---|---|---|"])
    for item in payload["feedback"]:
        lines.append(f"| {item['action_id']} | {item['status']} | {item['next_action']} |")
    lines.extend(["", "## 真值边界", "", f"- {payload['truth_policy']}", ""])
    return "\n".join(lines)


def _action_with_observation(action: ContentExperimentAction, observation: Mapping[str, Any]) -> ContentExperimentAction:
    baseline = _snapshot_from_mapping(observation.get("baseline_metrics"), action.baseline_metrics)
    retest_raw = observation.get("retest_metrics")
    retest = _snapshot_from_mapping(retest_raw, None) if isinstance(retest_raw, Mapping) else action.retest_metrics
    constructor_payload = action.to_dict()
    constructor_payload.pop("truth_policy", None)
    return ContentExperimentAction(
        **{
            **constructor_payload,
            "variables_under_test": tuple(action.variables_under_test),
            "baseline_metrics": baseline,
            "retest_metrics": retest,
            "publish_url": str(observation.get("publish_url") or observation.get("url") or action.publish_url),
            "index_status": str(observation.get("index_status") or action.index_status),  # type: ignore[arg-type]
            "attribution_level": str(observation.get("attribution_level") or action.attribution_level),  # type: ignore[arg-type]
            "learning": str(observation.get("learning") or action.learning),
            "observed_ai_cited": bool(observation.get("observed_ai_cited", action.observed_ai_cited)),
            "observed_crawled": bool(observation.get("observed_crawled", action.observed_crawled)),
            "observed_indexed": bool(observation.get("observed_indexed", action.observed_indexed)),
            "metadata": {**dict(action.metadata), "observation": dict(observation)},
        }
    )


def _action_from_mapping(payload: Mapping[str, Any], *, project_id: str, brand: str) -> ContentExperimentAction:
    if "hypothesis" not in payload and ("asset" in payload or "publish_target" in payload):
        return build_actions_from_publish_queue((payload,), project_id=project_id, brand=brand)[0]
    variables = payload.get("variables_under_test", ())
    if isinstance(variables, str):
        variables_tuple = tuple(item for item in variables.split(";") if item)
    else:
        variables_tuple = tuple(str(item) for item in variables)
    return ContentExperimentAction(
        action_id=str(payload.get("action_id") or new_id("content_action")),
        brand=str(payload.get("brand") or brand),
        hypothesis=str(payload.get("hypothesis") or "Content publication experiment."),
        query_family=str(payload.get("query_family") or "general"),
        platform_target=str(payload.get("platform_target") or "domestic_ai_entries"),
        content_type=str(payload.get("content_type") or "content_asset"),
        channel=str(payload.get("channel") or payload.get("publish_target") or "prepared_package"),
        variables_under_test=variables_tuple or ("content_structure",),
        publish_url=str(payload.get("publish_url") or ""),
        index_status=str(payload.get("index_status") or "unknown"),  # type: ignore[arg-type]
        content_quality_score=float(payload.get("content_quality_score") or 0.5),
        baseline_metrics=_snapshot_from_mapping(payload.get("baseline_metrics"), ExperimentMetricSnapshot()),
        retest_metrics=_snapshot_from_mapping(payload.get("retest_metrics"), None)
        if isinstance(payload.get("retest_metrics"), Mapping)
        else None,
        attribution_level=str(payload.get("attribution_level") or "uncertain"),  # type: ignore[arg-type]
        learning=str(payload.get("learning") or ""),
        ai_adoption_probability=float(payload.get("ai_adoption_probability") or 0.5),
        expected_rank_lift=float(payload.get("expected_rank_lift") or 0.1),
        expected_citation_lift=float(payload.get("expected_citation_lift") or 0.1),
        query_business_value=float(payload.get("query_business_value") or 0.5),
        information_gain=float(payload.get("information_gain") or 0.5),
        channel_authority=float(payload.get("channel_authority") or 0.5),
        compliance_safety=float(payload.get("compliance_safety") or 0.8),
        production_cost=float(payload.get("production_cost") or 1.0),
        publish_friction=float(payload.get("publish_friction") or 1.0),
        indexing_delay=float(payload.get("indexing_delay") or 1.0),
        saturation_risk=float(payload.get("saturation_risk") or 0.2),
        observed_ai_cited=bool(payload.get("observed_ai_cited", False)),
        observed_crawled=bool(payload.get("observed_crawled", False)),
        observed_indexed=bool(payload.get("observed_indexed", False)),
        created_at=str(payload.get("created_at") or utc_now_iso()),
        metadata=dict(payload.get("metadata") or {}),
    )


def _snapshot_from_mapping(value: Any, default: ExperimentMetricSnapshot | None) -> ExperimentMetricSnapshot:
    if not isinstance(value, Mapping):
        return default or ExperimentMetricSnapshot()
    return ExperimentMetricSnapshot(
        recommendation_share=float(value.get("recommendation_share") or 0.0),
        absolute_rank_score=float(value.get("absolute_rank_score") or value.get("absolute_rank") or 0.0),
        citation_quality=float(value.get("citation_quality") or value.get("citation_score") or 0.0),
        narrative_quality=float(value.get("narrative_quality") or 0.0),
        evidence_confidence=float(value.get("evidence_confidence") or 0.0),
    )


def _metric_lifts(baseline: ExperimentMetricSnapshot, retest: ExperimentMetricSnapshot) -> dict[str, float]:
    base = baseline.to_dict()
    after = retest.to_dict()
    return {key: round(after[key] - base[key], 4) for key in base}


def _missing_evidence(action: ContentExperimentAction) -> tuple[str, ...]:
    missing: list[str] = []
    if not action.hypothesis:
        missing.append("hypothesis")
    if not action.variables_under_test:
        missing.append("variables_under_test")
    if not action.publish_url and action.index_status not in {"unknown", "not_published"}:
        missing.append("publish_url")
    if action.retest_metrics is None:
        missing.append("retest_metrics")
    return tuple(missing)


def _content_type_from_asset(asset: str, publish_target: str) -> str:
    lowered = f"{asset} {publish_target}".lower()
    if "schema" in lowered or "jsonld" in lowered:
        return "schema"
    if "llms" in lowered or "/ai/" in lowered:
        return "ai_native_surface"
    if "faq" in lowered:
        return "faq"
    if "media" in lowered:
        return "media_brief"
    if "community" in lowered or "qna" in lowered or "问答" in lowered:
        return "community_qna"
    if "guide" in lowered or "品类" in publish_target:
        return "category_page"
    if "fact" in lowered:
        return "fact_page"
    return "content_asset"


def _channel_from_publish_target(target: str) -> str:
    if any(term in target for term in ("官网", "CMS", "根目录", "head")):
        return "owned_site"
    if any(term in target for term in ("电商", "天猫", "京东", "抖音", "Amazon")):
        return "commerce"
    if any(term in target for term in ("媒体", "垂直")):
        return "authority_media"
    if any(term in target for term in ("社区", "知乎", "小红书", "问答")):
        return "community"
    return "prepared_package"


def _query_family_from_mechanism(mechanism: str, asset: str) -> str:
    text = f"{mechanism} {asset}".lower()
    if "conversion" in text or "v12" in text or "faq" in text:
        return "conversion"
    if "absolute_rank" in text or "category" in text or "guide" in text:
        return "category_share"
    if "narrative" in text or "entity" in text or "fact" in text:
        return "brand_mind"
    if "risk" in text or "negative" in text:
        return "risk_defense"
    return "general"


def _default_factors(
    channel: str,
    content_type: str,
    query_family: str,
    variables: Sequence[str],
) -> dict[str, float]:
    channel_authority = {
        "owned_site": 0.72,
        "commerce": 0.76,
        "authority_media": 0.82,
        "community": 0.62,
        "prepared_package": 0.45,
    }.get(channel, 0.5)
    adoption = {
        "owned_site": 0.58,
        "commerce": 0.55,
        "authority_media": 0.62,
        "community": 0.48,
        "prepared_package": 0.35,
    }.get(channel, 0.45)
    content_quality = {
        "schema": 0.72,
        "ai_native_surface": 0.74,
        "faq": 0.68,
        "category_page": 0.66,
        "fact_page": 0.64,
        "media_brief": 0.58,
        "community_qna": 0.52,
    }.get(content_type, 0.5)
    rank_lift = 0.18 if query_family in {"category_share", "comparison"} else 0.1
    citation_lift = 0.2 if content_type in {"schema", "ai_native_surface", "media_brief"} else 0.12
    business_value = 0.85 if query_family in {"conversion", "category_share"} else 0.55
    return {
        "ai_adoption_probability": adoption,
        "expected_rank_lift": rank_lift,
        "expected_citation_lift": citation_lift,
        "query_business_value": business_value,
        "information_gain": min(0.9, 0.45 + len(tuple(variables)) * 0.08),
        "content_quality_score": content_quality,
        "channel_authority": channel_authority,
        "compliance_safety": 0.72 if channel in {"authority_media", "community"} else 0.84,
        "production_cost": 1.7 if channel in {"authority_media", "community"} else 1.2,
        "publish_friction": 1.6 if channel in {"authority_media", "community"} else 0.9,
        "indexing_delay": 1.4 if channel in {"authority_media", "community"} else 0.8,
        "saturation_risk": 0.3 if channel == "community" else 0.18,
    }


def _formula_inputs(factors: Mapping[str, float]) -> dict[str, float]:
    return {
        "AIAdoptionProbability": round(float(factors["ai_adoption_probability"]), 6),
        "ExpectedRankLift": round(float(factors["expected_rank_lift"]), 6),
        "ExpectedCitationLift": round(float(factors["expected_citation_lift"]), 6),
        "QueryBusinessValue": round(float(factors["query_business_value"]), 6),
        "InformationGain": round(float(factors["information_gain"]), 6),
        "ContentQualityScore": round(float(factors["content_quality_score"]), 6),
        "ChannelAuthority": round(float(factors["channel_authority"]), 6),
        "ComplianceSafety": round(float(factors["compliance_safety"]), 6),
        "Cost": round(float(factors["production_cost"]), 6),
        "PublishFriction": round(float(factors["publish_friction"]), 6),
        "IndexDelay": round(float(factors["indexing_delay"]), 6),
        "SaturationRisk": round(float(factors["saturation_risk"]), 6),
    }


def _priority_recommendation(score: ContentExperimentScore) -> str:
    safety = score.factors["compliance_safety"]
    if safety < 0.65:
        return "hold_for_compliance_review"
    if "retest_metrics" in score.missing_evidence:
        return "publish_and_schedule_retest"
    if score.score >= 0.01:
        return "publish_first"
    return "defer_or_redesign_hypothesis"


def _clamp01(value: float) -> float:
    return max(0.0, min(1.0, float(value)))
