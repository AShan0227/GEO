"""Platform citation preference learning.

This module turns repeated citation observations into a cautious platform
profile. It does not claim to decode a black-box ranking function; it only
records evidence-backed selection, support, and absorption patterns.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any, Literal

from .models import clamp01


SourceOwner = Literal["brand", "competitor", "third_party", "unknown"]


@dataclass(frozen=True)
class CitationPreferenceObservation:
    platform: str
    query_category: str
    source_owner: SourceOwner
    source_kind: str
    citation_selected: bool
    claim_supported: bool
    answer_absorbed: bool
    confidence: float = 1.0
    rank_position: int | None = None
    evidence_ids: tuple[str, ...] = ()
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.platform.strip():
            raise ValueError("platform is required")
        if not self.query_category.strip():
            raise ValueError("query_category is required")
        if not self.source_kind.strip():
            raise ValueError("source_kind is required")
        object.__setattr__(self, "confidence", clamp01(self.confidence))


@dataclass(frozen=True)
class PlatformCitationProfile:
    platform: str
    query_category: str
    observation_count: int
    selection_rate: float
    support_rate: float
    absorption_rate: float
    average_rank_position: float | None
    source_owner_weights: dict[str, float]
    source_kind_weights: dict[str, float]
    certainty: Literal["low", "medium", "high"]
    evidence_ids: tuple[str, ...]

    @property
    def citation_absorption_score(self) -> float:
        return clamp01(self.selection_rate * 0.35 + self.support_rate * 0.3 + self.absorption_rate * 0.35)


@dataclass(frozen=True)
class PlatformSourceGap:
    platform: str
    query_category: str
    missing_source_owner: str
    competitor_advantage: float
    recommended_action_family: str
    explanation: str
    attribution_level: Literal["observed", "mechanism_supported"] = "observed"


def learn_platform_citation_profiles(
    observations: list[CitationPreferenceObservation],
) -> list[PlatformCitationProfile]:
    """Aggregate observations into platform/query-category profiles."""

    buckets: dict[tuple[str, str], list[CitationPreferenceObservation]] = defaultdict(list)
    for observation in observations:
        buckets[(observation.platform.lower(), observation.query_category)].append(observation)

    profiles: list[PlatformCitationProfile] = []
    for (platform, query_category), rows in sorted(buckets.items()):
        total_weight = _total_weight(rows)
        selection_rate = _weighted_rate(rows, lambda row: row.citation_selected)
        support_rate = _weighted_rate(rows, lambda row: row.claim_supported)
        absorption_rate = _weighted_rate(rows, lambda row: row.answer_absorbed)
        rank_values = [row.rank_position for row in rows if row.rank_position is not None]
        profiles.append(
            PlatformCitationProfile(
                platform=platform,
                query_category=query_category,
                observation_count=len(rows),
                selection_rate=selection_rate,
                support_rate=support_rate,
                absorption_rate=absorption_rate,
                average_rank_position=(sum(rank_values) / len(rank_values)) if rank_values else None,
                source_owner_weights=_category_weights(rows, "source_owner", total_weight),
                source_kind_weights=_category_weights(rows, "source_kind", total_weight),
                certainty=_certainty(len(rows), total_weight),
                evidence_ids=tuple(
                    evidence_id
                    for row in rows
                    for evidence_id in row.evidence_ids
                ),
            )
        )
    return profiles


def profile_for(
    profiles: list[PlatformCitationProfile],
    *,
    platform: str,
    query_category: str,
) -> PlatformCitationProfile | None:
    for profile in profiles:
        if profile.platform == platform.lower() and profile.query_category == query_category:
            return profile
    return None


def diagnose_platform_source_gap(
    *,
    platform: str,
    query_category: str,
    brand_profile: PlatformCitationProfile | None,
    competitor_profile: PlatformCitationProfile | None,
) -> PlatformSourceGap | None:
    """Compare brand and competitor profiles without overstating causality."""

    if competitor_profile is None:
        return None
    brand_score = brand_profile.citation_absorption_score if brand_profile else 0.0
    competitor_score = competitor_profile.citation_absorption_score
    advantage = competitor_score - brand_score
    if advantage <= 0.1:
        return None

    competitor_owner_weight = competitor_profile.source_owner_weights.get("competitor", 0.0)
    third_party_weight = competitor_profile.source_owner_weights.get("third_party", 0.0)
    if third_party_weight >= competitor_owner_weight:
        missing_owner = "third_party"
        action_family = "build_third_party_source"
    else:
        missing_owner = "brand"
        action_family = "strengthen_owned_source"

    return PlatformSourceGap(
        platform=platform.lower(),
        query_category=query_category,
        missing_source_owner=missing_owner,
        competitor_advantage=advantage,
        recommended_action_family=action_family,
        explanation=(
            f"{platform} shows a {advantage:.2f} citation absorption gap for {query_category}; "
            f"competitor evidence is selected, supported, or absorbed more often."
        ),
    )


def _weighted_rate(rows: list[CitationPreferenceObservation], predicate: Any) -> float:
    total = _total_weight(rows)
    if total <= 0:
        return 0.0
    return clamp01(sum(row.confidence for row in rows if predicate(row)) / total)


def _category_weights(rows: list[CitationPreferenceObservation], attr: str, total_weight: float) -> dict[str, float]:
    if total_weight <= 0:
        return {}
    weights: dict[str, float] = defaultdict(float)
    for row in rows:
        weights[str(getattr(row, attr))] += row.confidence
    return {key: clamp01(value / total_weight) for key, value in sorted(weights.items())}


def _total_weight(rows: list[CitationPreferenceObservation]) -> float:
    return sum(max(row.confidence, 0.01) for row in rows)


def _certainty(count: int, total_weight: float) -> Literal["low", "medium", "high"]:
    if count >= 30 and total_weight >= 20:
        return "high"
    if count >= 10 and total_weight >= 6:
        return "medium"
    return "low"
