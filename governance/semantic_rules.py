"""Semantic gate checks for implemented GEO features.

The regular governance checker validates registry shape and file existence.
These rules add a lightweight semantic guard: key release features must contain
the actual functions, constants, and domain terms promised by the product plan.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class SemanticRule:
    feature_id: str
    file_path: str
    required_terms: tuple[str, ...]
    message: str


SEMANTIC_RULES: tuple[SemanticRule, ...] = (
    SemanticRule(
        "query_strategy",
        "geo_core/query_strategy.py",
        ("brand_mind", "conversion", "risk_defense", "SamplingProtocol", "DEFAULT_CADENCE_DAYS", "sampling_cells_for_plan"),
        "query_strategy must implement 品效合一 question types and Day 0/7/14/30 sampling protocol.",
    ),
    SemanticRule(
        "product_identity_hedgehog",
        "geo_core/product_identity.py",
        ("PRODUCT_CN_NAME", "刺猬", "PRODUCT_EN_NAME", "Hedgehog", "product_display_name"),
        "product_identity_hedgehog must define the final product name 刺猬 / Hedgehog.",
    ),
    SemanticRule(
        "sensitive_data_hygiene",
        "geo_core/sensitive_data.py",
        ("SensitiveFinding", "LocalSecretManifestRecord", "redact_sensitive_text", "sanitize_payload", "extract_docx_text", "assert_customer_visible_text_is_sanitized"),
        "sensitive_data_hygiene must scan, redact, and manifest account/phone/email/API/password fields before customer-visible output.",
    ),
    SemanticRule(
        "brand_score_engine",
        "geo_core/brand_score.py",
        ("AI_BRAND_SCORE_FORMULA", "compute_ai_brand_score", "OutcomeScore", "competitor_delta", "missing_default_downweighted"),
        "brand_score_engine must implement the AI Brand Score formula and confidence downweighting.",
    ),
    SemanticRule(
        "systematic_evaluation_loop",
        "geo_core/evaluation_system.py",
        ("build_systematic_evaluation_framework", "BlackBoxCitationSignal", "speed_to_impact", "compare_cycles", "build_domestic_real_execution_pack", "BrandRankingWeightModel"),
        "systematic_evaluation_loop must connect north-star scoring, black-box citation signals, speed-to-impact, and domestic real execution packs.",
    ),
    SemanticRule(
        "platform_preference_learning",
        "geo_core/platform_preference.py",
        ("CitationPreferenceObservation", "learn_platform_citation_profiles", "citation_absorption_score", "answer_absorbed"),
        "platform_preference_learning must separate citation selection, support, and answer absorption.",
    ),
    SemanticRule(
        "action_catalog",
        "geo_core/action_catalog.py",
        ("ACTION_CATALOG", "robots_allow_oai_searchbot", "robots_allow_perplexitybot", "schema_product", "comparison_page", "brand_fact_sheet"),
        "action_catalog must include granular technical, schema, feed, and content actions.",
    ),
    SemanticRule(
        "action_weight_engine",
        "geo_core/action_weight_engine.py",
        ("ACTION_PRIORITY_FORMULA", "brand_value", "business_value", "compliance_risk", "expected_value", "normalized_score"),
        "action_weight_engine must implement the final-plan mathematical priority formula.",
    ),
    SemanticRule(
        "failure_diagnosis_engine",
        "geo_core/failure_diagnosis.py",
        ("entity_confusion", "evidence_gap", "weak_source_authority", "content_intent_mismatch", "reputation_pollution", "freshness_gap", "platform_preference_mismatch", "compliance_risk"),
        "failure_diagnosis_engine must cover the final plan's detailed failure taxonomy.",
    ),
    SemanticRule(
        "content_methodology",
        "geo_core/content_methodology.py",
        ("FACTOR_WEIGHTS", "real_experience", "third_party_proof", "human_required_fields", "machine_tasks"),
        "content_methodology must score good content beyond publishing volume and expose human-machine workflow fields.",
    ),
    SemanticRule(
        "execution_planner",
        "geo_core/execution_planner.py",
        ("build_execution_plan", "PACKAGE_TYPES", "blocked_reason", "evidence_before", "retest_day"),
        "execution_planner must convert actions into executable, evidence-backed, retestable packages.",
    ),
    SemanticRule(
        "ai_native_surface_builder",
        "geo_core/ai_native_surface.py",
        ("/llms-full.txt", "/ai/brand.json", "/ai/product.json", "/ai/comparison.md", "/ai/feeds/products.json"),
        "ai_native_surface_builder must generate the full AI-native asset set from the final plan.",
    ),
    SemanticRule(
        "sqlite_storage",
        "geo_core/storage.py",
        ("source_snapshots", "claims", "claim_source_matches", "save_source_snapshot", "save_claim", "save_claim_source_match", "load_claim_source_matches"),
        "sqlite_storage must persist the full source snapshot, claim, and claim-source audit chain.",
    ),
    SemanticRule(
        "project_workflow",
        "geo_core/project_workflow.py",
        ("save_source_snapshot", "save_claim", "save_claim_source_match", "\"claims\"", "\"claim_source_matches\"", "\"source_snapshots\""),
        "project_workflow must create and replay the claim-source audit chain during ingest.",
    ),
    SemanticRule(
        "reporting",
        "geo_core/reporting.py",
        ("Claim Source Audit Chain", "claim_source_matches", "source_snapshots", "_audit_chain_lines"),
        "reporting must expose the claim-source audit chain in JSON and Markdown.",
    ),
    SemanticRule(
        "dashboard",
        "geo_core/dashboard.py",
        ("Claim Source Audit Chain", "claim_source_matches", "source_snapshots", "_audit_items"),
        "dashboard must render the claim-source audit chain for customer-visible review.",
    ),
    SemanticRule(
        "customer_project_sop",
        "geo_core/customer_sop.py",
        ("CUSTOMER_PROJECT_SOP", "day0_baseline", "diagnosis", "execution", "retest", "learning", "evidence_required", "exit_gate"),
        "customer_project_sop must encode the managed delivery loop with evidence gates.",
    ),
    SemanticRule(
        "source_reliability",
        "geo_core/source_reliability.py",
        ("TRUTH_POLICY", "EvidenceTier", "SOURCE_KIND_TIERS", "ai_self_report", "reliability_gate", "deterministic_allowed"),
        "source_reliability must score source tiers and block AI self-report from deterministic conclusions.",
    ),
    SemanticRule(
        "ai_source_interrogation",
        "geo_core/ai_source_interrogation.py",
        ("SELF_REPORT_PROMPT", "SelfReportedSourceLead", "lead_only", "corroborated", "explicitly_cited", "AI self-reported sources are leads"),
        "ai_source_interrogation must turn AI source self-disclosure into verifiable leads, not evidence.",
    ),
    SemanticRule(
        "sampling_intelligence",
        "geo_core/sampling_intelligence.py",
        ("DEFAULT_CHANNELS", "ai_sampling", "serp_api", "public_web_crawl", "customer_connector", "manual_capture", "DEFAULT_OPERATOR_REQUIREMENTS", "company_phone", "search_api_keys"),
        "sampling_intelligence must define stable collection channels and the operator preparation checklist.",
    ),
    SemanticRule(
        "research_collector_free_first",
        "geo_core/research_collector.py",
        ("GPTCliResearchCollector", "FreeSearchCollector", "WebAppCapture", "record_web_app_capture", "manual_fallback", "FREE_FIRST_REPLACEMENT_MAP"),
        "research_collector_free_first must implement GPT CLI, free/public, web/app snapshot, and Human-in-the-loop fallback collection.",
    ),
    SemanticRule(
        "free_public_data_sources",
        "geo_core/free_data_sources.py",
        ("common_crawl", "searxng_self_hosted", "google_search_console", "free live SERP coverage is not reliable enough", "paid SERP APIs"),
        "free_public_data_sources must distinguish free discovery from reliable commercial SERP evidence.",
    ),
    SemanticRule(
        "customer_connectors",
        "geo_core/customer_connectors.py",
        ("search_console", "bing_webmaster", "ga4", "server_logs", "product_feed", "closed_loop_rule"),
        "customer_connectors must cover the first-party systems needed for closed-loop verification.",
    ),
    SemanticRule(
        "ai_entry_access",
        "geo_core/ai_entry_access.py",
        ("chatgpt", "doubao", "kimi", "yuanbao", "deepseek", "perplexity", "gemini", "MANUAL_SAMPLING_SOP"),
        "ai_entry_access must cover real AI accounts, API keys, platform metadata, and manual sampling SOP.",
    ),
    SemanticRule(
        "production_saas_infrastructure",
        "geo_core/saas_production.py",
        ("user_auth", "tenant_isolation", "secret_management", "scheduled_retests", "capture_storage", "billing", "raw API keys"),
        "production_saas_infrastructure must cover auth, tenant isolation, secrets, jobs, captures, audit/RBAC, and billing.",
    ),
    SemanticRule(
        "auto_execution_engine",
        "geo_core/auto_execution_engine.py",
        ("HumanInterventionRequest", "ExecutionPermissionSet", "execute_information_environment_repairs", "auto_executed", "human_required", "build_ai_native_surface"),
        "auto_execution_engine must prepare concrete information-environment repairs and route only necessary decisions to humans.",
    ),
    SemanticRule(
        "simulation_harness_100_rounds",
        "geo_core/simulation_harness.py",
        ("DEFAULT_SIMULATION_ROUNDS", "DEFAULT_GROUP_SIZE", "run_simulation_campaign", "SimulationGroupReview", "optimizations_applied", "plan_comparison"),
        "simulation_harness_100_rounds must run grouped end-to-end tests with review and iterative optimization.",
    ),
    SemanticRule(
        "engineering_validation_300_tasks",
        "geo_core/engineering_validation.py",
        (
            "DEFAULT_VALIDATION_TASKS",
            "build_300_validation_tasks",
            "BenchmarkReference",
            "OpenSourceProjectComparison",
            "run_300_validation_campaign",
            "source_project_ids",
            "stress_resilience",
        ),
        "engineering_validation_300_tasks must run the 300-task validation matrix with benchmarks, source-code comparison, and stress checks.",
    ),
    SemanticRule(
        "iteration_stress_1000_rounds",
        "geo_core/engineering_validation.py",
        (
            "DEFAULT_ITERATION_STRESS_ROUNDS",
            "run_1000_iteration_campaign",
            "IterationBatchReview",
            "IterationStressCampaignReport",
            "optimizer_state_after",
            "validation_tasks_per_batch",
            "operational_issue_counts",
        ),
        "iteration_stress_1000_rounds must run 10x100 iterative stress batches and carry optimization state forward.",
    ),
    SemanticRule(
        "pre_real_stress_500_rounds",
        "geo_core/engineering_validation.py",
        ("DEFAULT_PRE_REAL_STRESS_ROUNDS", "DEFAULT_PRE_REAL_BATCH_ROUNDS", "write_500_pre_real_report", "generate_500_pre_real_markdown", "真实验证边界"),
        "pre_real_stress_500_rounds must expose a dedicated 500-round pre-real validation report.",
    ),
    SemanticRule(
        "real_validation_readiness",
        "geo_core/real_validation_readiness.py",
        ("MINIMUM_REAL_VALIDATION_FIELDS", "EXECUTION_CLOSED_LOOP_FIELDS", "AI_SAMPLING_ROUTE_FIELDS", "assess_real_validation_payload", "ready_for_day0_baseline"),
        "real_validation_readiness must validate real brand payloads before Day 0 baseline and execution.",
    ),
    SemanticRule(
        "drift_monitor",
        "governance/drift_monitor.py",
        ("FINAL_PLAN_CAPABILITIES", "blocked_external", "customer_project_sop", "assess_plan_coverage", "CapabilityCoverage"),
        "drift_monitor must compare final-plan capabilities against registry, files, tests, and external blockers.",
    ),
    SemanticRule(
        "governance_harness",
        "governance/check_governance.py",
        ("GovernanceChecker", "check_features", "check_implementation_contracts", "check_drift_rules"),
        "governance_harness must validate feature, implementation, metric, evidence, and drift contracts.",
    ),
)


def check_semantic_rules(registry: dict[str, Any], repo_root: Path) -> list[str]:
    """Return semantic gate errors for implemented features."""

    implemented = {
        item.get("feature_id")
        for item in registry.get("implementation_contracts", [])
        if item.get("implementation_status") == "implemented"
    }
    errors: list[str] = []
    for rule in SEMANTIC_RULES:
        if rule.feature_id not in implemented:
            continue
        target = repo_root / rule.file_path
        if not target.exists():
            errors.append(f"semantic rule {rule.feature_id} missing file: {rule.file_path}")
            continue
        text = target.read_text(encoding="utf-8")
        missing = [term for term in rule.required_terms if term not in text]
        if missing:
            errors.append(f"{rule.message} Missing terms: {', '.join(missing)}")
    return errors
