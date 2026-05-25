"""Action priority calculation."""

from __future__ import annotations

from .models import ActionCandidate, ActionPriority, Diagnosis


ACTION_PRIORITY_FORMULA = (
    "normalized_score = expected_value / max(cost + risk + time_delay + compliance_risk, 0.01); "
    "expected_value = p_effect * expected_lift * query_brand_value * brand_value * business_value * evidence_confidence"
)


ACTION_TEMPLATES: dict[str, dict[str, float | str]] = {
    "crawler_access_blocked": {
        "action_type": "fix_robots",
        "target_metric": "recommendation_share",
        "expected_mechanism": "Restore AI crawler access so brand facts can be retrieved during answer generation.",
        "p_effect": 0.7,
        "expected_lift": 0.08,
        "cost": 1.0,
        "risk": 0.1,
        "time_delay": 1.0,
    },
    "crawl_failure": {
        "action_type": "fix_robots",
        "target_metric": "recommendation_share",
        "expected_mechanism": "Restore AI crawler access so brand facts can be retrieved during answer generation.",
        "p_effect": 0.7,
        "expected_lift": 0.08,
        "cost": 1.0,
        "risk": 0.1,
        "time_delay": 1.0,
    },
    "structured_data_gap": {
        "action_type": "fix_schema",
        "target_metric": "citation_score",
        "expected_mechanism": "Expose canonical facts in structured data that AI systems can parse and cite.",
        "p_effect": 0.55,
        "expected_lift": 0.05,
        "cost": 1.5,
        "risk": 0.15,
        "time_delay": 2.0,
    },
    "extractability_failure": {
        "action_type": "add_ai_native_surface",
        "target_metric": "citation_score",
        "expected_mechanism": "Make important brand facts easier to crawl, parse, and extract.",
        "p_effect": 0.5,
        "expected_lift": 0.05,
        "cost": 1.5,
        "risk": 0.15,
        "time_delay": 2.0,
    },
    "competitor_source_advantage": {
        "action_type": "close_source_gap",
        "target_metric": "absolute_rank",
        "expected_mechanism": "Add citable evidence where competitors currently have stronger source support.",
        "p_effect": 0.45,
        "expected_lift": 0.06,
        "cost": 2.0,
        "risk": 0.25,
        "time_delay": 4.0,
    },
    "narrative_evidence_gap": {
        "action_type": "repair_claim_evidence",
        "target_metric": "narrative_quality",
        "expected_mechanism": "Replace unsupported or stale claims with evidence-backed facts and source spans.",
        "p_effect": 0.6,
        "expected_lift": 0.07,
        "cost": 1.25,
        "risk": 0.2,
        "time_delay": 2.0,
    },
    "low_ai_recommendation_visibility": {
        "action_type": "improve_recommendation_evidence",
        "target_metric": "recommendation_share",
        "expected_mechanism": "Publish clearer use-case and comparison evidence for prompts where the brand is absent.",
        "p_effect": 0.4,
        "expected_lift": 0.05,
        "cost": 1.75,
        "risk": 0.25,
        "time_delay": 3.0,
    },
    "weak_source_authority": {
        "action_type": "close_source_gap",
        "target_metric": "citation_quality",
        "expected_mechanism": "Build stronger citable third-party and authority sources where current answers rely on weak source types.",
        "p_effect": 0.42,
        "expected_lift": 0.05,
        "cost": 2.0,
        "risk": 0.25,
        "time_delay": 5.0,
    },
    "content_intent_mismatch": {
        "action_type": "improve_recommendation_evidence",
        "target_metric": "recommendation_share",
        "expected_mechanism": "Create query-matched FAQ, use-case, and comparison content for the exact prompts where the brand is missing or weak.",
        "p_effect": 0.48,
        "expected_lift": 0.06,
        "cost": 1.6,
        "risk": 0.2,
        "time_delay": 3.0,
    },
    "reputation_pollution": {
        "action_type": "repair_claim_evidence",
        "target_metric": "narrative_quality",
        "expected_mechanism": "Correct negative or inaccurate narrative with source-backed clarifications and safer approved claims.",
        "p_effect": 0.5,
        "expected_lift": 0.06,
        "cost": 1.8,
        "risk": 0.45,
        "time_delay": 4.0,
    },
    "freshness_gap": {
        "action_type": "repair_claim_evidence",
        "target_metric": "citation_quality",
        "expected_mechanism": "Refresh stale public facts and AI-native surfaces so platforms can pick up current product evidence.",
        "p_effect": 0.5,
        "expected_lift": 0.05,
        "cost": 1.4,
        "risk": 0.2,
        "time_delay": 2.0,
    },
    "platform_preference_mismatch": {
        "action_type": "close_source_gap",
        "target_metric": "absolute_rank",
        "expected_mechanism": "Shift source mix toward the platform-native surfaces that the target AI entry appears to absorb.",
        "p_effect": 0.4,
        "expected_lift": 0.05,
        "cost": 2.2,
        "risk": 0.3,
        "time_delay": 5.0,
    },
}


def compute_action_priority(action: ActionCandidate) -> ActionPriority:
    compliance_risk = action.compliance_risk if action.compliance_risk is not None else action.risk
    friction = action.cost + action.risk + action.time_delay + compliance_risk
    denominator = max(friction, 0.01)
    expected_value = (
        action.p_effect
        * action.expected_lift
        * action.query_brand_value
        * action.brand_value
        * action.business_value
        * action.evidence_confidence
    )
    score = expected_value / denominator
    return ActionPriority(
        action_id=action.action_id,
        score=score,
        explanation={
            "p_effect": action.p_effect,
            "expected_lift": action.expected_lift,
            "query_brand_value": action.query_brand_value,
            "brand_value": action.brand_value,
            "business_value": action.business_value,
            "evidence_confidence": action.evidence_confidence,
            "expected_value": expected_value,
            "cost": action.cost,
            "risk": action.risk,
            "compliance_risk": compliance_risk,
            "time_delay": action.time_delay,
            "friction": friction,
            "denominator": denominator,
            "normalized_score": score,
        },
    )


def rank_actions(actions: list[ActionCandidate]) -> list[ActionPriority]:
    priorities = [compute_action_priority(action) for action in actions]
    return sorted(priorities, key=lambda item: item.score, reverse=True)


def action_candidates_for_diagnoses(
    diagnoses: list[Diagnosis],
    *,
    query_brand_value: float = 1.0,
    brand_value: float = 1.0,
    business_value: float = 1.0,
    retest_after_days: int = 14,
) -> list[ActionCandidate]:
    """Create executable action candidates from deterministic diagnoses."""

    candidates: list[ActionCandidate] = []
    for diagnosis in diagnoses:
        if not diagnosis.deterministic or not diagnosis.evidence:
            continue
        if not diagnosis.evidence.require_for_deterministic_output():
            continue
        template = ACTION_TEMPLATES.get(diagnosis.failure_type)
        if not template:
            continue
        candidate = ActionCandidate(
            action_id=f"action_{template['action_type']}_{diagnosis.failure_type}",
            action_type=str(template["action_type"]),
            target_metric=str(template["target_metric"]),
            failure_type=diagnosis.failure_type,
            expected_mechanism=str(template["expected_mechanism"]),
            evidence=diagnosis.evidence,
            retest_after_days=retest_after_days,
            p_effect=float(template["p_effect"]),
            expected_lift=float(template["expected_lift"]),
            query_brand_value=query_brand_value,
            brand_value=brand_value,
            business_value=business_value,
            evidence_confidence=diagnosis.confidence,
            cost=float(template["cost"]),
            risk=float(template["risk"]),
            time_delay=float(template["time_delay"]),
        )
        validate_action_candidate(candidate)
        candidates.append(candidate)
    return candidates


def validate_action_candidate(action: ActionCandidate) -> None:
    if not action.failure_type:
        raise ValueError("action must bind failure type")
    if not action.target_metric:
        raise ValueError("action must bind target metric")
    if not action.expected_mechanism:
        raise ValueError("action must bind expected mechanism")
    if not action.evidence.require_for_deterministic_output():
        raise ValueError("action must bind evidence")
    if action.retest_after_days <= 0:
        raise ValueError("action must bind a retest plan")
