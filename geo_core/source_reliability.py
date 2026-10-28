"""Source reliability scoring for the GEO sampling intelligence system."""

from __future__ import annotations

import hashlib
from dataclasses import asdict, dataclass, field
from typing import Any, Literal, Mapping

from .models import utc_now_iso


EvidenceTier = Literal["S", "A", "B", "C", "D"]
VerificationStatus = Literal["verified", "corroborated", "unverified", "contradicted"]

TIER_BASE_SCORE: dict[EvidenceTier, float] = {
    "S": 0.95,
    "A": 0.82,
    "B": 0.65,
    "C": 0.42,
    "D": 0.18,
}

SOURCE_KIND_TIERS: dict[str, EvidenceTier] = {
    "customer_log": "S",
    "search_console": "S",
    "bing_webmaster": "S",
    "cms_export": "S",
    "product_feed": "S",
    "server_log": "S",
    "ai_explicit_citation": "A",
    "raw_ai_answer": "A",
    "browser_screenshot": "A",
    "api_response": "A",
    "serp_api": "B",
    "official_site": "B",
    "third_party_media": "B",
    "industry_directory": "B",
    "public_web_snapshot": "B",
    "claim_overlap": "C",
    "content_similarity": "C",
    "answer_absorption": "C",
    "ai_self_report": "D",
}

TRUTH_POLICY = (
    "AI self-reported sources are leads, not evidence. A source may support deterministic GEO conclusions only after "
    "it is observed as an explicit citation, collected as a public or customer-controlled artifact, or corroborated by "
    "claim-source matching."
)


@dataclass(frozen=True)
class CollectionArtifact:
    source_id: str
    source_kind: str
    capture_method: str
    url: str | None = None
    title: str = ""
    raw_content: str = ""
    captured_at: str = field(default_factory=utc_now_iso)
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def content_hash(self) -> str:
        payload = "\n".join(
            (
                self.source_id,
                self.source_kind,
                self.capture_method,
                self.url or "",
                self.title,
                self.raw_content,
            )
        )
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class SourceObservation:
    source_id: str
    source_kind: str
    tier: EvidenceTier
    verification_status: VerificationStatus
    url: str | None = None
    platform: str | None = None
    claim_match_confidence: float = 0.0
    explicit_citation: bool = False
    customer_controlled: bool = False
    captured_at: str = field(default_factory=utc_now_iso)
    content_hash: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def reliability_score(self) -> float:
        return score_source_observation(self)

    @property
    def deterministic_allowed(self) -> bool:
        return self.reliability_score >= 0.6 and self.verification_status in {"verified", "corroborated"}


@dataclass(frozen=True)
class ReliabilityGateResult:
    passed: bool
    reliability_score: float
    deterministic_allowed: bool
    reasons: tuple[str, ...]
    tier_counts: dict[str, int]


def tier_for_source_kind(source_kind: str) -> EvidenceTier:
    return SOURCE_KIND_TIERS.get(source_kind, "C")


def observation_from_artifact(
    artifact: CollectionArtifact,
    *,
    verification_status: VerificationStatus = "verified",
    platform: str | None = None,
    claim_match_confidence: float = 0.0,
    explicit_citation: bool = False,
    customer_controlled: bool = False,
) -> SourceObservation:
    return SourceObservation(
        source_id=artifact.source_id,
        source_kind=artifact.source_kind,
        tier=tier_for_source_kind(artifact.source_kind),
        verification_status=verification_status,
        url=artifact.url,
        platform=platform,
        claim_match_confidence=claim_match_confidence,
        explicit_citation=explicit_citation,
        customer_controlled=customer_controlled,
        captured_at=artifact.captured_at,
        content_hash=artifact.content_hash,
        metadata=dict(artifact.metadata),
    )


def score_source_observation(observation: SourceObservation) -> float:
    score = TIER_BASE_SCORE[observation.tier]
    if observation.verification_status == "contradicted":
        return 0.0
    if observation.verification_status == "unverified":
        score *= 0.55
    if observation.verification_status == "corroborated":
        score += 0.08
    if observation.explicit_citation:
        score += 0.08
    if observation.customer_controlled:
        score += 0.08
    if observation.content_hash:
        score += 0.03
    score += min(max(observation.claim_match_confidence, 0.0), 1.0) * 0.12
    if observation.source_kind == "ai_self_report" and not (
        observation.explicit_citation or observation.claim_match_confidence >= 0.6
    ):
        score = min(score, 0.28)
    return round(min(max(score, 0.0), 1.0), 4)


def reliability_gate(
    observations: list[SourceObservation],
    *,
    min_score: float = 0.6,
    require_non_self_report: bool = True,
) -> ReliabilityGateResult:
    if not observations:
        return ReliabilityGateResult(False, 0.0, False, ("no source observations",), {})

    scores = [item.reliability_score for item in observations]
    score = round(sum(scores) / len(scores), 4)
    tier_counts: dict[str, int] = {}
    for item in observations:
        tier_counts[item.tier] = tier_counts.get(item.tier, 0) + 1

    reasons: list[str] = []
    if score < min_score:
        reasons.append(f"reliability score below threshold: {score:.2f} < {min_score:.2f}")
    if any(item.verification_status == "contradicted" for item in observations):
        reasons.append("at least one source observation is contradicted")
    if require_non_self_report and not any(item.source_kind != "ai_self_report" for item in observations):
        reasons.append("only AI self-reported source leads are present")

    passed = not reasons
    deterministic = passed and any(item.deterministic_allowed for item in observations)
    return ReliabilityGateResult(
        passed=passed,
        reliability_score=score,
        deterministic_allowed=deterministic,
        reasons=tuple(reasons),
        tier_counts=tier_counts,
    )


def serialize_reliability_report(observations: list[SourceObservation]) -> dict[str, Any]:
    gate = reliability_gate(observations)
    return {
        "schema_version": "geo.source_reliability.v1",
        "truth_policy": TRUTH_POLICY,
        "gate": asdict(gate),
        "observations": [asdict(item) | {"reliability_score": item.reliability_score} for item in observations],
    }


def source_observation_from_mapping(data: Mapping[str, Any]) -> SourceObservation:
    tier = str(data.get("tier") or tier_for_source_kind(str(data.get("source_kind", "unknown"))))
    if tier not in TIER_BASE_SCORE:
        tier = "C"
    return SourceObservation(
        source_id=str(data.get("source_id", "")),
        source_kind=str(data.get("source_kind", "unknown")),
        tier=tier,  # type: ignore[arg-type]
        verification_status=str(data.get("verification_status", "unverified")),  # type: ignore[arg-type]
        url=data.get("url"),
        platform=data.get("platform"),
        claim_match_confidence=float(data.get("claim_match_confidence", 0.0)),
        explicit_citation=bool(data.get("explicit_citation", False)),
        customer_controlled=bool(data.get("customer_controlled", False)),
        captured_at=str(data.get("captured_at") or utc_now_iso()),
        content_hash=data.get("content_hash"),
        metadata=dict(data.get("metadata", {})),
    )
