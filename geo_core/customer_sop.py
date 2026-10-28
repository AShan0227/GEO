"""Customer project SOP for managed GEO delivery."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from typing import Literal


SopOwner = Literal["customer", "geo_ops", "geo_analyst", "web_engineer", "content_team", "account_owner"]


@dataclass(frozen=True)
class SopStep:
    step_id: str
    phase: str
    day: str
    owner: SopOwner
    name: str
    objective: str
    customer_inputs: tuple[str, ...]
    internal_actions: tuple[str, ...]
    outputs: tuple[str, ...]
    evidence_required: tuple[str, ...]
    exit_gate: str


CUSTOMER_PROJECT_SOP: tuple[SopStep, ...] = (
    SopStep(
        step_id="intake",
        phase="onboarding",
        day="Day -3 to Day 0",
        owner="account_owner",
        name="Brand intake and permission map",
        objective="Collect enough customer truth to avoid wrong entities, wrong claims, and unusable action plans.",
        customer_inputs=(
            "brand_name",
            "official_site",
            "products",
            "differentiators",
            "competitors",
            "priority_platforms",
            "must_not_say",
            "access",
        ),
        internal_actions=(
            "validate missing required fields",
            "mark auto-discoverable fields",
            "record publishing and approval boundaries",
        ),
        outputs=("customer_intake_record", "permission_matrix", "open_gap_list"),
        evidence_required=("intake_response",),
        exit_gate="Required brand, site, product, competitor, platform, and compliance fields are present or explicitly marked auto-discoverable.",
    ),
    SopStep(
        step_id="query_competitor_design",
        phase="experiment_design",
        day="Day 0",
        owner="geo_analyst",
        name="品效合一问题池和竞品池设计",
        objective="Prioritize brand-mind, conversion, and risk-defense questions instead of averaging every query.",
        customer_inputs=("target_queries", "competitors", "business_goal"),
        internal_actions=(
            "expand rough customer questions",
            "assign query type and query weight",
            "assign platform weight",
            "freeze competitor aliases",
        ),
        outputs=("query_plan", "competitor_alias_map", "sampling_protocol"),
        evidence_required=("intake_response", "query_plan"),
        exit_gate="Every sampled query has type, business value, brand value, platform coverage, and competitor set.",
    ),
    SopStep(
        step_id="day0_baseline",
        phase="measurement",
        day="Day 0",
        owner="geo_ops",
        name="Day 0 baseline",
        objective="Create an auditable baseline for recommendation share, absolute rank, narrative quality, and citations.",
        customer_inputs=(),
        internal_actions=(
            "run repeated platform sampling",
            "store raw answers and screenshots or raw payloads",
            "parse ranking and citations",
            "compute AI Brand Score",
        ),
        outputs=("baseline_snapshot", "raw_answer_archive", "brand_score_breakdown"),
        evidence_required=("sampling_run", "raw_answer"),
        exit_gate="Baseline has repeated samples per platform/query cell and raw answer evidence is stored.",
    ),
    SopStep(
        step_id="diagnosis",
        phase="diagnosis",
        day="Day 1 to Day 3",
        owner="geo_analyst",
        name="Evidence-backed failure diagnosis",
        objective="Explain why the brand is missing, misranked, misdescribed, or losing citations without subjective guesswork.",
        customer_inputs=("must_not_say",),
        internal_actions=(
            "run citation lab analysis",
            "run narrative quality guardrail",
            "run site adoption audit",
            "map claim-source support",
            "classify failure taxonomy",
        ),
        outputs=("diagnosis_report", "source_evidence_map", "claim_source_audit_chain"),
        evidence_required=("raw_answer", "citation", "claim_match", "crawl_result", "schema_check"),
        exit_gate="Every deterministic diagnosis has an EvidenceBundle and confidence score.",
    ),
    SopStep(
        step_id="action_weighting",
        phase="planning",
        day="Day 3 to Day 5",
        owner="geo_analyst",
        name="Action Weight Engine planning",
        objective="Choose the highest-value fixes across technical, schema, feed, content, third-party source, and reputation work.",
        customer_inputs=("access", "publishing_team"),
        internal_actions=(
            "score p_effect and expected_lift",
            "score query brand value and business value",
            "score execution cost and compliance risk",
            "create retest plan",
        ),
        outputs=("weighted_action_plan", "execution_packages", "approval_requests"),
        evidence_required=("diagnosis_report", "action_priority"),
        exit_gate="Every action has failure type, target metric, evidence before, owner, approval rule, and retest day.",
    ),
    SopStep(
        step_id="execution",
        phase="managed_execution",
        day="Day 5 to Day 21",
        owner="geo_ops",
        name="Managed information-environment repair",
        objective="Execute the fixes ourselves instead of only telling the customer what to do.",
        customer_inputs=("cms_access_or_contact", "human_fact_review", "publishing_approval"),
        internal_actions=(
            "repair robots, sitemap, canonical, schema, FAQ, and feeds",
            "publish AI Native Surface assets",
            "create citation-ready content tasks",
            "coordinate third-party source or reputation work",
            "record before/after evidence",
        ),
        outputs=("completed_action_queue", "published_surface_assets", "content_artifacts", "audit_log"),
        evidence_required=("surface_asset", "content_artifact", "schema_check", "crawl_result"),
        exit_gate="Completed actions include after-evidence or remain blocked with a named blocker.",
    ),
    SopStep(
        step_id="retest",
        phase="measurement",
        day="Day 7 / Day 14 / Day 30",
        owner="geo_ops",
        name="Retest and attribution",
        objective="Measure whether the action changed recommendation share, absolute rank, citations, or narrative quality.",
        customer_inputs=(),
        internal_actions=(
            "repeat the same sampling cells",
            "compare baseline vs retest",
            "separate holdout and platform volatility",
            "assign attribution level",
        ),
        outputs=("retest_result", "metric_delta", "attribution_note"),
        evidence_required=("sampling_run", "raw_answer", "retest_result"),
        exit_gate="Retest uses comparable sampling protocol and labels attribution as observed, mechanism-supported, or causal-likely.",
    ),
    SopStep(
        step_id="learning",
        phase="strategy_memory",
        day="Day 14 to Day 30+",
        owner="geo_analyst",
        name="Strategy memory update",
        objective="Turn each experiment into reusable learning about platform preference, content structure, and action effectiveness.",
        customer_inputs=(),
        internal_actions=(
            "store experiment result",
            "update platform citation profile",
            "update content methodology notes",
            "promote winning actions into next cycle",
        ),
        outputs=("strategy_memory_entry", "next_cycle_plan"),
        evidence_required=("retest_result", "claim_match", "action_priority"),
        exit_gate="Every learning entry points back to baseline, action, retest, and evidence chain.",
    ),
)


def build_customer_project_sop() -> dict[str, object]:
    return {
        "schema_version": "geo.customer_project_sop.v1",
        "north_star": ("ai_recommendation_share_lift", "absolute_ai_rank_lift"),
        "guardrail": "ai_narrative_quality_guardrail",
        "cadence": ("Day 0", "Day 7", "Day 14", "Day 30"),
        "steps": [asdict(step) for step in CUSTOMER_PROJECT_SOP],
    }


def generate_customer_project_sop_json() -> str:
    return json.dumps(build_customer_project_sop(), ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def generate_customer_project_sop_markdown() -> str:
    lines = [
        "# GEO 客户项目内部 SOP",
        "",
        "北极星：AI 推荐占有率提升 + 绝对 AI 排序提升；护栏：AI 描述质量不能变差。",
        "",
        "| 阶段 | 时间 | 负责人 | 目标 | 产出 | 退出门槛 |",
        "|---|---|---|---|---|---|",
    ]
    for step in CUSTOMER_PROJECT_SOP:
        lines.append(
            "| {phase} | {day} | {owner} | {objective} | {outputs} | {exit_gate} |".format(
                phase=step.phase,
                day=step.day,
                owner=step.owner,
                objective=step.objective,
                outputs=", ".join(step.outputs),
                exit_gate=step.exit_gate,
            )
        )
    lines.append("")
    return "\n".join(lines)
