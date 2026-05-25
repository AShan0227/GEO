"""Evidence-backed failure diagnosis."""

from __future__ import annotations

from .models import Diagnosis, EvidenceBundle
from .site_adoption_audit import SiteAdoptionAuditResult


DIAGNOSIS_ACTION_MAP: dict[str, list[str]] = {
    "crawler_access_blocked": ["fix_robots", "fix_access_rules"],
    "crawl_failure": ["fix_robots", "fix_access_rules"],
    "structured_data_gap": ["fix_schema", "add_json_ld"],
    "extractability_failure": ["fix_schema", "clean_html", "add_ai_native_surface"],
    "entity_confusion": ["repair_entity_facts", "align_brand_aliases", "update_organization_schema"],
    "evidence_gap": ["add_case_evidence", "add_pricing_or_specs", "publish_fact_sheet"],
    "weak_source_authority": ["build_third_party_source", "add_authoritative_citations"],
    "competitor_source_advantage": ["close_source_gap", "create_comparison_evidence"],
    "content_intent_mismatch": ["create_use_case_page", "create_comparison_page", "add_query_matched_faq"],
    "reputation_pollution": ["repair_negative_sources", "publish_review_evidence", "correct_outdated_negative_claims"],
    "freshness_gap": ["refresh_public_fact_sheet", "update_prices_cases_and_specs"],
    "platform_preference_mismatch": ["adapt_source_mix_for_platform", "add_platform_native_sources"],
    "compliance_risk": ["rewrite_risky_claims", "legal_review", "add_compliance_disclaimers"],
    "narrative_evidence_gap": ["repair_claim_evidence", "refresh_public_fact_sheet"],
    "low_ai_recommendation_visibility": ["improve_recommendation_evidence", "expand_citable_sources"],
}


def uncertain_diagnosis(message: str = "证据不足，暂不能判断。") -> Diagnosis:
    return Diagnosis(failure_type="uncertain", message=message, confidence=0.0, deterministic=False)


def diagnose_site_adoption(audit: SiteAdoptionAuditResult, evidence: EvidenceBundle | None) -> list[Diagnosis]:
    if not evidence or not evidence.require_for_deterministic_output():
        return [uncertain_diagnosis()]

    diagnoses: list[Diagnosis] = []
    crawlable = not audit.crawl_result.blocked_ai_bots
    schema_valid = audit.schema_check.valid
    extractability_ratio = audit.extractability_score / 100

    if not crawlable:
        diagnoses.append(
            Diagnosis(
                failure_type="crawl_failure",
                message="AI bot or search crawler may be blocked by robots or access rules.",
                confidence=0.85,
                evidence=evidence,
                deterministic=True,
                suggested_action_types=["fix_robots", "fix_access_rules"],
            )
        )
    if not schema_valid:
        diagnoses.append(
            Diagnosis(
                failure_type="extractability_failure",
                message="Structured data is missing or incomplete.",
                confidence=0.8,
                evidence=evidence,
                deterministic=True,
                suggested_action_types=["fix_schema", "add_json_ld"],
            )
        )
    if extractability_ratio < 0.7:
        diagnoses.append(
            Diagnosis(
                failure_type="extractability_failure",
                message="Visible HTML text is weak or hard to extract.",
                confidence=0.75,
                evidence=evidence,
                deterministic=True,
                suggested_action_types=["clean_html", "add_ai_native_surface"],
            )
        )
    return diagnoses or [
        Diagnosis(
            failure_type="no_site_adoption_failure_detected",
            message="No deterministic site adoption failure detected from current evidence.",
            confidence=0.65,
            evidence=evidence,
            deterministic=True,
        )
    ]


def diagnose_failure(evidence: EvidenceBundle | None) -> list[Diagnosis]:
    """Diagnose general GEO failure causes from an EvidenceBundle."""

    if not evidence or not evidence.require_for_deterministic_output():
        return [uncertain_diagnosis("No EvidenceBundle was supplied, so the diagnosis is uncertain.")]

    diagnoses: list[Diagnosis] = []
    metadata = evidence.metadata or {}
    evidence_types = set(evidence.evidence_types)

    if {"crawl_result", "bot_log"} & evidence_types and (
        metadata.get("blocked")
        or metadata.get("disallowed")
        or _number_at_least(metadata.get("http_status"), 400)
    ):
        diagnoses.append(
            _diagnosis(
                "crawler_access_blocked",
                "Crawler or bot access evidence indicates AI retrieval may be blocked or degraded.",
                0.85,
                evidence,
            )
        )

    if "schema_check" in evidence_types and (
        metadata.get("missing")
        or metadata.get("invalid")
        or _number_below(metadata.get("coverage"), 0.8)
    ):
        diagnoses.append(
            _diagnosis(
                "structured_data_gap",
                "Schema evidence shows missing, invalid, or incomplete structured data.",
                0.8,
                evidence,
            )
        )

    if "schema_check" in evidence_types and (
        metadata.get("entity_confusion")
        or metadata.get("brand_alias_conflict")
        or metadata.get("wrong_company")
        or metadata.get("inconsistent_entity")
    ):
        diagnoses.append(
            _diagnosis(
                "entity_confusion",
                "Entity evidence shows brand, product, alias, category, or company identity confusion.",
                0.78,
                evidence,
            )
        )

    if {"claim_match", "content_artifact"} & evidence_types and (
        metadata.get("evidence_gap")
        or _number_above(metadata.get("missing_case_studies"), 0)
        or _number_above(metadata.get("missing_pricing"), 0)
        or _number_above(metadata.get("missing_faq"), 0)
        or _number_above(metadata.get("missing_proof_points"), 0)
    ):
        diagnoses.append(
            _diagnosis(
                "evidence_gap",
                "Brand information lacks enough cases, pricing, FAQ, proof points, or verifiable public evidence.",
                0.74,
                evidence,
            )
        )

    if {"citation", "competitor_comparison"} & evidence_types and (
        metadata.get("weak_sources")
        or _number_above(metadata.get("source_authority_delta"), 0)
        or _number_below(metadata.get("third_party_source_count"), metadata.get("competitor_third_party_source_count", -1))
    ):
        diagnoses.append(
            _diagnosis(
                "weak_source_authority",
                "Source evidence shows weaker third-party, media, community, directory, or authority coverage than the comparison set.",
                0.74,
                evidence,
            )
        )

    if "competitor_comparison" in evidence_types and (
        _number_above(metadata.get("competitor_citation_delta"), 0)
        or _number_above(metadata.get("competitor_rank_delta"), 0)
        or metadata.get("competitor_has_unique_sources")
    ):
        diagnoses.append(
            _diagnosis(
                "competitor_source_advantage",
                "Competitor comparison evidence shows stronger source or citation coverage for competitors.",
                0.78,
                evidence,
            )
        )

    if {"raw_answer", "content_artifact"} & evidence_types and (
        metadata.get("query_intent_mismatch")
        or metadata.get("content_gap_for_query")
        or _number_above(metadata.get("unanswered_priority_queries"), 0)
    ):
        diagnoses.append(
            _diagnosis(
                "content_intent_mismatch",
                "Content evidence does not match the user intent behind priority brand, conversion, or risk-defense queries.",
                0.72,
                evidence,
            )
        )

    if {"raw_answer", "citation", "claim_match"} & evidence_types and (
        metadata.get("reputation_pollution")
        or _number_above(metadata.get("negative_mention_rate"), 0.2)
        or _number_above(metadata.get("complaint_source_count"), 0)
    ):
        diagnoses.append(
            _diagnosis(
                "reputation_pollution",
                "AI answers or cited sources show negative, complaint, or low-quality reputation signals that may be amplified.",
                0.72,
                evidence,
            )
        )

    if {"claim_match", "content_artifact"} & evidence_types and (
        metadata.get("freshness_gap")
        or _number_above(metadata.get("outdated_claims"), 0)
        or _number_above(metadata.get("stale_updated_at_days"), 180)
    ):
        diagnoses.append(
            _diagnosis(
                "freshness_gap",
                "Public facts appear stale or outdated relative to the current product, price, case, or positioning.",
                0.72,
                evidence,
            )
        )

    if {"citation", "competitor_comparison"} & evidence_types and (
        metadata.get("platform_preference_gap")
        or metadata.get("source_owner_gap")
        or metadata.get("platform_gap")
    ):
        diagnoses.append(
            _diagnosis(
                "platform_preference_mismatch",
                "Platform-specific evidence suggests the current source mix does not match the AI entry's citation or absorption pattern.",
                0.7,
                evidence,
            )
        )

    if {"claim_match", "content_artifact", "schema_check"} & evidence_types and (
        metadata.get("compliance_risk")
        or _number_above(metadata.get("risky_claims"), 0)
        or _number_above(metadata.get("compliance_flags"), 0)
    ):
        diagnoses.append(
            _diagnosis(
                "compliance_risk",
                "Claims or structured facts contain regulated, exaggerated, or platform-sensitive wording that needs review.",
                0.7,
                evidence,
            )
        )

    if "claim_match" in evidence_types and (
        _number_above(metadata.get("unsupported_claims"), 0)
        or _number_above(metadata.get("fact_errors"), 0)
        or _number_above(metadata.get("outdated_claims"), 0)
    ):
        diagnoses.append(
            _diagnosis(
                "narrative_evidence_gap",
                "Claim-match evidence indicates unsupported, outdated, or inaccurate brand claims.",
                0.76,
                evidence,
            )
        )

    if "raw_answer" in evidence_types and (
        metadata.get("brand_missing")
        or _number_below(metadata.get("recommendation_rate"), 0.2)
        or _number_above(metadata.get("average_rank"), 5)
    ):
        diagnoses.append(
            _diagnosis(
                "low_ai_recommendation_visibility",
                "Raw answer evidence shows weak or missing positive recommendation visibility.",
                0.72,
                evidence,
            )
        )

    return diagnoses or [uncertain_diagnosis("Evidence exists, but no deterministic diagnosis rule matched it.")]


def map_diagnosis_to_actions(diagnosis: Diagnosis) -> list[str]:
    return DIAGNOSIS_ACTION_MAP.get(diagnosis.failure_type, [])


def _diagnosis(failure_type: str, message: str, confidence: float, evidence: EvidenceBundle) -> Diagnosis:
    return Diagnosis(
        failure_type=failure_type,
        message=message,
        confidence=confidence * evidence.confidence,
        evidence=evidence,
        deterministic=True,
        suggested_action_types=DIAGNOSIS_ACTION_MAP[failure_type],
    )


def _number_above(value, threshold: float) -> bool:
    return isinstance(value, (int, float)) and value > threshold


def _number_at_least(value, threshold: float) -> bool:
    return isinstance(value, (int, float)) and value >= threshold


def _number_below(value, threshold: float) -> bool:
    return isinstance(value, (int, float)) and value < threshold
