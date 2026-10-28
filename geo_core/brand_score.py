"""AI Brand Score formula and deterministic aggregation."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping


AI_BRAND_SCORE_FORMULA = "AI Brand Score = Σ(QueryWeight × PlatformWeight × OutcomeScore × Confidence)"
DEFAULT_MISSING_CONFIDENCE = 0.5

OUTCOME_COMPONENT_WEIGHTS: dict[str, float] = {
    "recommendation": 0.30,
    "rank": 0.20,
    "narrative": 0.20,
    "citation": 0.15,
    "competitor_delta": 0.15,
}

DEFAULT_PLATFORM_WEIGHTS: dict[str, float] = {
    "chatgpt": 1.00,
    "perplexity": 0.90,
    "google_ai_overviews": 0.85,
    "gemini": 0.85,
    "claude": 0.80,
    "deepseek": 0.80,
    "doubao": 0.75,
}


@dataclass(frozen=True)
class OutcomeScore:
    """Normalized answer outcome components, each scored from 0 to 1."""

    recommendation: float = 0.0
    rank: float = 0.0
    narrative: float = 0.0
    citation: float = 0.0
    competitor_delta: float = 0.0

    def __post_init__(self) -> None:
        for component in OUTCOME_COMPONENT_WEIGHTS:
            value = getattr(self, component)
            if value < 0 or value > 1:
                raise ValueError(f"{component} must be between 0 and 1")

    @property
    def components(self) -> dict[str, float]:
        return {
            "recommendation": self.recommendation,
            "rank": self.rank,
            "narrative": self.narrative,
            "citation": self.citation,
            "competitor_delta": self.competitor_delta,
        }

    @property
    def total(self) -> float:
        return round(
            sum(
                self.components[component] * weight
                for component, weight in OUTCOME_COMPONENT_WEIGHTS.items()
            ),
            4,
        )

    @classmethod
    def from_rank_position(
        cls,
        *,
        rank_position: int | None,
        max_rank: int = 10,
        recommendation: float = 0.0,
        narrative: float = 0.0,
        citation: float = 0.0,
        competitor_delta: float = 0.0,
    ) -> "OutcomeScore":
        if max_rank < 2:
            raise ValueError("max_rank must be at least 2")
        if rank_position is None or rank_position < 1:
            rank_score = 0.0
        else:
            rank_score = 1.0 - min(rank_position - 1, max_rank - 1) / (max_rank - 1)
        return cls(
            recommendation=recommendation,
            rank=rank_score,
            narrative=narrative,
            citation=citation,
            competitor_delta=competitor_delta,
        )


@dataclass(frozen=True)
class ScoreObservation:
    query_id: str
    platform: str
    outcome: OutcomeScore
    query_weight: float | Any = 1.0
    platform_weight: float | None = None
    confidence: float | None = None
    query_text: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class AIBrandScoreResult:
    total_score: float
    breakdown: list[dict[str, Any]]
    formula: str = AI_BRAND_SCORE_FORMULA
    component_weights: dict[str, float] = field(default_factory=lambda: dict(OUTCOME_COMPONENT_WEIGHTS))
    raw_denominator: float = 0.0

    @property
    def weighted_average(self) -> float:
        if self.raw_denominator <= 0:
            return 0.0
        return round(self.total_score / self.raw_denominator, 4)

    @property
    def score_100(self) -> float:
        return round(self.weighted_average * 100, 2)


BrandScoreObservation = ScoreObservation


def compute_ai_brand_score(
    observations: list[ScoreObservation],
    *,
    platform_weights: Mapping[str, float] | None = None,
    missing_confidence: float = DEFAULT_MISSING_CONFIDENCE,
) -> AIBrandScoreResult:
    """Apply AI Brand Score = Σ(QueryWeight × PlatformWeight × OutcomeScore × Confidence)."""

    if missing_confidence < 0 or missing_confidence > 1:
        raise ValueError("missing_confidence must be between 0 and 1")

    active_platform_weights = dict(DEFAULT_PLATFORM_WEIGHTS)
    if platform_weights:
        active_platform_weights.update({key.lower(): float(value) for key, value in platform_weights.items()})

    total = 0.0
    denominator = 0.0
    breakdown: list[dict[str, Any]] = []

    for observation in observations:
        query_weight = _coerce_query_weight(observation.query_weight)
        platform_weight = _effective_platform_weight(observation, active_platform_weights)
        confidence, confidence_source = _effective_confidence(observation.confidence, missing_confidence)
        outcome_score = observation.outcome.total
        contribution = round(query_weight * platform_weight * outcome_score * confidence, 6)
        total += contribution
        denominator += query_weight * platform_weight * confidence

        breakdown.append(
            {
                "query_id": observation.query_id,
                "query_text": observation.query_text,
                "platform": observation.platform,
                "query_weight": query_weight,
                "platform_weight": platform_weight,
                "outcome_score": outcome_score,
                "confidence": confidence,
                "confidence_source": confidence_source,
                "contribution": contribution,
                "outcome_components": observation.outcome.components,
                "formula_terms": {
                    "QueryWeight": query_weight,
                    "PlatformWeight": platform_weight,
                    "OutcomeScore": outcome_score,
                    "Confidence": confidence,
                },
                "metadata": dict(observation.metadata),
            }
        )

    return AIBrandScoreResult(
        total_score=round(total, 6),
        breakdown=breakdown,
        raw_denominator=round(denominator, 6),
    )


def platform_weight_for(platform: str, platform_weights: Mapping[str, float] | None = None) -> float:
    active = dict(DEFAULT_PLATFORM_WEIGHTS)
    if platform_weights:
        active.update({key.lower(): float(value) for key, value in platform_weights.items()})
    return _clamp_positive(active.get(platform.lower(), 1.0))


def _effective_platform_weight(
    observation: ScoreObservation,
    active_platform_weights: Mapping[str, float],
) -> float:
    if observation.platform_weight is not None:
        return _clamp_positive(float(observation.platform_weight))
    return _clamp_positive(active_platform_weights.get(observation.platform.lower(), 1.0))


def _coerce_query_weight(query_weight: float | Any) -> float:
    if hasattr(query_weight, "total"):
        return _clamp_positive(float(query_weight.total))
    return _clamp_positive(float(query_weight))


def _effective_confidence(confidence: float | None, missing_confidence: float) -> tuple[float, str]:
    if confidence is None:
        return missing_confidence, "missing_default_downweighted"
    return _clamp01(float(confidence)), "observed"


def _clamp01(value: float) -> float:
    return min(1.0, max(0.0, value))


def _clamp_positive(value: float) -> float:
    if value < 0:
        raise ValueError("weights must be non-negative")
    return value
