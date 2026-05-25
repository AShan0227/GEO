"""Shared data models for the GEO engine."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Literal
from uuid import uuid4


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid4().hex[:12]}"


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class AttributionLevel(str, Enum):
    OBSERVED = "observed"
    MECHANISM_SUPPORTED = "mechanism_supported"
    CAUSAL_LIKELY = "causal_likely"
    UNCERTAIN = "uncertain"


EvidenceType = Literal[
    "raw_answer",
    "citation",
    "crawl_result",
    "schema_check",
    "bot_log",
    "claim_match",
    "competitor_comparison",
    "sampling_run",
    "surface_asset",
    "content_artifact",
    "retest_result",
]


@dataclass(frozen=True)
class EvidenceSpan:
    text: str
    start: int
    end: int

    def __post_init__(self) -> None:
        if self.start < 0 or self.end < self.start:
            raise ValueError("invalid evidence span boundaries")


@dataclass
class EvidenceBundle:
    evidence_id: str = field(default_factory=lambda: new_id("ev"))
    evidence_types: list[EvidenceType] = field(default_factory=list)
    source_ids: list[str] = field(default_factory=list)
    spans: list[EvidenceSpan] = field(default_factory=list)
    confidence: float = 0.0
    generated_by: str = "manual"
    attribution_level: AttributionLevel = AttributionLevel.UNCERTAIN
    created_at: str = field(default_factory=utc_now_iso)
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.confidence = clamp01(self.confidence)

    @property
    def has_evidence(self) -> bool:
        return bool(self.evidence_types and (self.source_ids or self.spans))

    def require_for_deterministic_output(self) -> bool:
        return self.has_evidence and self.confidence > 0

    def has_all(self, *evidence_types: EvidenceType) -> bool:
        available = set(self.evidence_types)
        return all(evidence_type in available for evidence_type in evidence_types)

    def has_any(self, *evidence_types: EvidenceType) -> bool:
        available = set(self.evidence_types)
        return any(evidence_type in available for evidence_type in evidence_types)


@dataclass(frozen=True)
class Brand:
    name: str
    brand_id: str = field(default_factory=lambda: new_id("brand"))
    aliases: tuple[str, ...] = ()

    @property
    def all_names(self) -> tuple[str, ...]:
        return (self.name, *self.aliases)


@dataclass(frozen=True)
class Competitor:
    name: str
    aliases: tuple[str, ...] = ()

    @property
    def all_names(self) -> tuple[str, ...]:
        return (self.name, *self.aliases)


@dataclass(frozen=True)
class Query:
    text: str
    query_id: str = field(default_factory=lambda: new_id("query"))
    category: Literal["brand_mind", "conversion", "risk_defense", "general"] = "general"
    weight: float = 1.0


@dataclass(frozen=True)
class Provider:
    name: str
    provider_id: str = field(default_factory=lambda: new_id("provider"))
    platform_weight: float = 1.0


@dataclass
class SamplingRun:
    query: Query
    provider: Provider
    sampling_mode: Literal["api", "ui", "search", "manual"]
    region: str = "unknown"
    account_state: str = "unknown"
    model_version: str = "unknown"
    run_id: str = field(default_factory=lambda: new_id("run"))
    sampled_at: str = field(default_factory=utc_now_iso)
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def sampling_boundary(self) -> tuple[str, str, str, str]:
        """Boundary used to keep API/UI/search samples from being mixed."""
        return (self.provider.name, self.query.text, self.sampling_mode, self.region)


@dataclass
class RawAnswer:
    run_id: str
    text: str
    answer_id: str = field(default_factory=lambda: new_id("answer"))
    captured_at: str = field(default_factory=utc_now_iso)
    native_citations: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_record(self, run: SamplingRun) -> dict[str, Any]:
        """Return a replayable raw-answer record with sampling metadata attached."""
        if self.run_id != run.run_id:
            raise ValueError("raw answer run_id does not match sampling run")
        return {
            "run_id": run.run_id,
            "provider": run.provider.name,
            "provider_id": run.provider.provider_id,
            "query": run.query.text,
            "query_id": run.query.query_id,
            "query_category": run.query.category,
            "query_weight": run.query.weight,
            "sampling_mode": run.sampling_mode,
            "region": run.region,
            "account_state": run.account_state,
            "model_version": run.model_version,
            "sampled_at": run.sampled_at,
            "answer_id": self.answer_id,
            "captured_at": self.captured_at,
            "text": self.text,
            "native_citations": list(self.native_citations),
            "metadata": dict(self.metadata),
        }


@dataclass(frozen=True)
class SourceSnapshot:
    url: str
    title: str = ""
    text: str = ""
    source_id: str = field(default_factory=lambda: new_id("source"))
    source_kind: str = "unknown"
    owner: Literal["brand", "competitor", "third_party", "unknown"] = "unknown"


@dataclass
class RankingItem:
    entity_name: str
    position: int | None
    is_target_brand: bool = False
    is_competitor: bool = False
    mention_type: Literal["recommendation", "mention", "negative", "missing"] = "mention"
    sentiment: Literal["positive", "neutral", "negative"] = "neutral"
    evidence: EvidenceSpan | None = None
    confidence: float = 0.5

    def __post_init__(self) -> None:
        self.confidence = clamp01(self.confidence)

    @property
    def is_positive_recommendation(self) -> bool:
        return self.mention_type == "recommendation" and self.sentiment != "negative"


@dataclass
class Citation:
    url: str | None
    title: str = ""
    explicit: bool = True
    evidence: EvidenceSpan | None = None
    source_quality: float = 0.5
    source_snapshot: SourceSnapshot | None = None
    attribution_level: str = "observed"
    certainty: str = "certain"
    source_owner: str = "unknown"
    citation_id: str = field(default_factory=lambda: new_id("citation"))

    def __post_init__(self) -> None:
        self.source_quality = clamp01(self.source_quality)


@dataclass
class Claim:
    text: str
    evidence: EvidenceSpan
    claim_id: str = field(default_factory=lambda: new_id("claim"))


@dataclass
class ClaimSourceMatch:
    claim_id: str
    source_id: str
    confidence: float
    inferred: bool = False
    overlap_terms: list[str] = field(default_factory=list)
    evidence: EvidenceSpan | None = None
    attribution_level: str = "observed"
    certainty: str = "certain"

    def __post_init__(self) -> None:
        self.confidence = clamp01(self.confidence)


@dataclass(frozen=True)
class CitationAnalysis:
    citations: list[Citation]
    claims: list[Claim]
    claim_source_matches: list[ClaimSourceMatch]
    citation_score: float


@dataclass
class NarrativeScore:
    positive_recommendation: bool
    negative_mention: bool
    fact_error_count: int = 0
    outdated_count: int = 0
    core_claim_hits: int = 0
    risk_terms: list[str] = field(default_factory=list)
    evidence: EvidenceBundle | None = None
    positive_recommendations: list[EvidenceSpan] = field(default_factory=list)
    negative_mentions: list[EvidenceSpan] = field(default_factory=list)
    neutral_mentions: list[EvidenceSpan] = field(default_factory=list)
    fact_errors: list["FactError"] = field(default_factory=list)
    outdated_mentions: list["FactError"] = field(default_factory=list)
    risk_spans: list["RiskTerm"] = field(default_factory=list)
    recommendation_share_eligible_count: int = 0

    @property
    def score(self) -> float:
        raw = 0.5
        if self.positive_recommendation:
            raw += 0.25
        if self.negative_mention:
            raw -= 0.35
        raw += min(self.core_claim_hits, 4) * 0.05
        raw -= min(self.fact_error_count + self.outdated_count, 4) * 0.1
        raw -= min(len(self.risk_terms), 4) * 0.05
        return clamp01(raw)


@dataclass(frozen=True)
class BrandFact:
    key: str
    value: str
    accepted_values: tuple[str, ...] = ()
    rejected_values: tuple[str, ...] = ()
    outdated_values: tuple[str, ...] = ()


@dataclass(frozen=True)
class FactError:
    fact_key: str
    expected_value: str
    observed_value: str
    evidence: EvidenceSpan
    error_type: Literal["incorrect_fact", "outdated_fact"] = "incorrect_fact"


@dataclass(frozen=True)
class RiskTerm:
    term: str
    category: str
    evidence: EvidenceSpan


@dataclass
class Diagnosis:
    failure_type: str
    message: str
    confidence: float
    evidence: EvidenceBundle | None = None
    deterministic: bool = False
    suggested_action_types: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.confidence = clamp01(self.confidence)
        if self.deterministic and not (self.evidence and self.evidence.require_for_deterministic_output()):
            raise ValueError("deterministic diagnosis requires evidence")


@dataclass
class ActionCandidate:
    action_id: str
    action_type: str
    target_metric: str
    failure_type: str
    expected_mechanism: str
    evidence: EvidenceBundle
    retest_after_days: int
    p_effect: float
    expected_lift: float
    query_brand_value: float
    evidence_confidence: float
    cost: float
    risk: float
    time_delay: float
    effectiveness_status: str = "not_evaluated_until_retest"
    brand_value: float = 1.0
    business_value: float = 1.0
    compliance_risk: float | None = None

    def __post_init__(self) -> None:
        if not self.failure_type or not self.target_metric or not self.expected_mechanism:
            raise ValueError("action must bind failure type, target metric, and expected mechanism")
        if self.retest_after_days <= 0:
            raise ValueError("action requires a positive retest plan")
        if not self.evidence.require_for_deterministic_output():
            raise ValueError("action requires evidence")
        weighted_values = (
            self.p_effect,
            self.expected_lift,
            self.query_brand_value,
            self.evidence_confidence,
            self.cost,
            self.risk,
            self.time_delay,
            self.brand_value,
            self.business_value,
        )
        if any(value < 0 for value in weighted_values):
            raise ValueError("action weights, costs, risks, and time delays must be non-negative")
        if self.compliance_risk is not None and self.compliance_risk < 0:
            raise ValueError("compliance risk must be non-negative")


@dataclass(frozen=True)
class ActionPriority:
    action_id: str
    score: float
    explanation: dict[str, float]


@dataclass
class RetestResult:
    metric_id: str
    baseline_value: float
    retest_value: float
    holdout_delta: float = 0.0
    evidence: EvidenceBundle | None = None

    @property
    def lift(self) -> float:
        return (self.retest_value - self.baseline_value) - self.holdout_delta


@dataclass
class Experiment:
    experiment_id: str
    query_ids: list[str]
    action_ids: list[str]
    baseline_run_ids: list[str]
    retest_results: list[RetestResult] = field(default_factory=list)
    attribution_level: AttributionLevel = AttributionLevel.UNCERTAIN


@dataclass(frozen=True)
class BaselineSnapshot:
    metric_id: str
    metric_value: float
    sampling_run_id: str
    captured_at: str


@dataclass(frozen=True)
class ExperimentRecord:
    experiment_id: str
    baseline: BaselineSnapshot
    actions: tuple[ActionCandidate, ...]
    retest: RetestResult
    attribution_level: AttributionLevel
    evidence: EvidenceBundle

    @property
    def lift(self) -> float:
        return self.retest.lift


@dataclass(frozen=True)
class StrategyMemoryEntry:
    memory_id: str
    experiment_id: str
    action_id: str
    failure_type: str
    target_metric: str
    lift: float
    attribution_level: AttributionLevel
    evidence: EvidenceBundle
    lesson: str


def clamp01(value: float) -> float:
    return max(0.0, min(1.0, float(value)))
