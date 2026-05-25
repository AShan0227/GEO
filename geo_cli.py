#!/usr/bin/env python3
"""Command line wrapper for Hedgehog GEO reports, dashboards, and demo storage."""

from __future__ import annotations

import argparse
import csv
import importlib
import json
import sqlite3
import sys
from contextlib import closing
from dataclasses import asdict, is_dataclass
from pathlib import Path
from typing import Any

from geo_core.auto_execution_engine import ExecutionPermissionSet, execute_information_environment_repairs
from geo_core.ai_entry_access import generate_ai_entry_access_json, generate_ai_entry_access_markdown
from geo_core.ai_native_surface import EvidenceSource, build_ai_native_surface
from geo_core.blackbox_probe import (
    analyze_blackbox_capture_records,
    analyze_blackbox_probe_report,
    build_blackbox_probe_tasks,
    build_same_query_probe_tasks,
    render_blackbox_probe_json,
    render_blackbox_probe_markdown,
    write_blackbox_probe_tasks,
)
from geo_core.browser_ui_executor import (
    BrowserExecutionConfig,
    prepare_browser_login,
    render_browser_login_markdown,
    render_browser_sampling_json,
    render_browser_sampling_markdown,
    run_browser_sampling_from_csv,
)
from geo_core.browser_account_pool import (
    load_account_pool,
    prepare_login_with_account_pool,
    render_account_pool_run_json,
    render_account_pool_run_markdown,
    run_browser_conversations_with_account_pool,
    run_browser_sampling_with_account_pool,
    write_account_pool_template,
)
from geo_core.citation_lab import (
    build_citation_trace_lab,
    render_citation_trace_lab_json,
    render_citation_trace_lab_markdown,
)
from geo_core.customer_connectors import (
    generate_customer_connector_json,
    generate_customer_connector_markdown,
    parse_bing_webmaster_csv,
    parse_ga4_csv,
    parse_product_feed_csv,
    parse_search_console_csv,
    parse_server_log_csv,
)
from geo_core.content_experiment import (
    apply_observations,
    build_actions_from_publish_queue,
    build_content_experiment_library,
    load_observations_by_action,
    parse_publish_queue_text,
    render_content_experiment_json,
    render_content_experiment_markdown,
)
from geo_core.action_experiment_design import (
    build_publish_experiment_design,
    load_publish_queue_csv,
    render_publish_experiment_json,
    render_publish_experiment_markdown,
)
from geo_core.action_experiment_loop import (
    build_action_experiment_loop,
    render_action_experiment_loop_json,
    render_action_experiment_loop_markdown,
    write_action_queue_csv,
)
from geo_core.customer_intake import generate_customer_one_pager, generate_intake_json_schema_text
from geo_core.customer_sop import generate_customer_project_sop_json, generate_customer_project_sop_markdown
from geo_core.citation_absorption import (
    build_citation_absorption_report,
    render_citation_absorption_json,
    render_citation_absorption_markdown,
)
from geo_core.controlled_content_lab import (
    build_controlled_content_lab_plan,
    render_controlled_content_json,
    render_controlled_content_markdown,
)
from geo_core.dashboard import write_dashboard_html
from geo_core.evaluation_system import (
    build_domestic_real_execution_pack,
    write_day0_sampling_tasks,
    write_evaluation_framework,
    write_real_execution_pack,
)
from geo_core.free_data_sources import generate_free_public_data_sources_json, generate_free_public_data_sources_markdown
from geo_core.engineering_validation import (
    run_1000_iteration_campaign,
    run_300_validation_campaign,
    write_500_pre_real_report,
    write_1000_iteration_report,
    write_engineering_validation_report,
)
from geo_core.intake_autofill import generate_brand_onboarding_next_question, parse_official_site_html
from geo_core.intelligence_campaign import (
    build_campaign_plan,
    run_campaign_round,
    write_campaign_plan,
    write_campaign_round,
)
from geo_core.hedgehog_v3_plan import build_hedgehog_v3_plan, render_hedgehog_v3_json, render_hedgehog_v3_markdown
from geo_core.live_boost import build_huohuotu_live_boost_package, write_live_boost_package
from geo_core.mechanism_discovery import (
    build_mechanism_discovery_plan,
    build_mechanism_wave_tasks,
    render_mechanism_discovery_json,
    render_mechanism_discovery_markdown,
    write_query_blueprint_csv,
)
from geo_core.sampling_intelligence import (
    assess_intelligence_readiness,
    generate_operator_requirements_json,
    generate_operator_requirements_markdown,
)
from geo_core.saas_production import generate_production_saas_json
from geo_core.simulation_harness import run_simulation_campaign, write_simulation_report
from geo_core.project_workflow import (
    OfflineAnswerInput,
    create_project,
    ingest_offline_answers,
    record_retest_result,
)
from geo_core.product_identity import product_display_name
from geo_core.product_gap_audit import (
    audit_product_design_coverage,
    render_product_gap_audit_json,
    render_product_gap_audit_markdown,
)
from geo_core.post_publish_audit import (
    build_post_publish_audit,
    parse_publish_queue_csv,
    render_post_publish_json,
    render_post_publish_markdown,
)
from geo_core.reporting import (
    load_project_data,
    persist_report_export,
    write_json_export,
    write_markdown_report,
)
from geo_core.real_validation_readiness import (
    assess_real_validation_payload,
    generate_real_validation_template_json,
)
from geo_core.real_project_runner import (
    LiveCaptureRecord,
    build_real_project_report,
    load_capture_records,
    load_day0_tasks_csv,
    proxy_captures_from_gpt_cli,
    write_capture_record,
    write_real_project_report,
)
from geo_core.retest_runner import compare_real_project_runs, render_retest_json, render_retest_markdown
from geo_core.sample_variance import build_sample_variance_report, render_sample_variance_json, render_sample_variance_markdown
from geo_core.same_query_distribution import (
    build_same_query_distribution_report,
    render_same_query_distribution_json,
    render_same_query_distribution_markdown,
)
from geo_core.source_disclosure_lab import (
    build_source_disclosure_report,
    render_source_disclosure_json,
    render_source_disclosure_markdown,
)
from geo_core.platform_adoption_function import (
    build_platform_adoption_function_report,
    render_platform_adoption_function_json,
    render_platform_adoption_function_markdown,
)
from geo_core.platform_function_analysis import (
    build_platform_function_v1_report,
    render_platform_function_v1_json,
    render_platform_function_v1_markdown,
)
from geo_core.platform_function_experiment import (
    assess_platform_function_phase_one_gate,
    build_platform_function_phase_two_plan,
    build_platform_function_task_rows,
    completed_task_ids_from_capture_dir,
    load_platform_function_task_csv,
    render_phase_one_gate_markdown,
    render_phase_two_plan_markdown,
    select_stratified_main_tranche,
    write_cell_deepening_tranche_csv,
    write_valid_capture_index,
    summarize_platform_function_tasks,
    write_stratified_tranche_csv,
    write_platform_function_experiment_files,
)
from geo_core.platform_function_ops import (
    build_account_health_ledger,
    build_platform_rate_limit_report,
    merge_valid_capture_dirs,
    render_account_health_json,
    render_account_health_markdown,
    render_human_verification_worklist_json,
    render_human_verification_worklist_markdown,
    render_phase_two_task_plan_json,
    render_phase_two_task_plan_markdown,
    render_rate_limit_json,
    render_rate_limit_markdown,
    render_retry_plan_json,
    render_retry_plan_markdown,
    render_valid_capture_merge_json,
    write_account_health_csv,
    write_conversation_retry_plan,
    write_human_verification_worklist,
    write_phase_two_same_query_tasks,
    write_rate_limit_csv,
)
from geo_core.search_candidate_lab import (
    build_search_candidate_lab,
    load_search_candidate_csv,
    render_search_candidate_json,
    render_search_candidate_markdown,
    search_candidates_from_rows,
)
from geo_core.saas_runtime import build_project_runtime_state
from geo_core.research_collector import (
    FreeSearchCollector,
    GPTCliResearchCollector,
    ResearchCollectionOrchestrator,
    ResearchQuery,
    record_web_app_capture,
)
from geo_core.saas_models import (
    ActionQueueItem,
    ApprovalRequest,
    AuditLogEntry,
    BrandProject,
    IntakeResponse,
    SaaSUser,
    SubscriptionPlan,
    Workspace,
    WorkspaceMembership,
    WorkspaceRole,
)
from geo_core.saas_repository import SaaSRepository, atomic as saas_atomic
from geo_core.models import SourceSnapshot
from geo_core.sensitive_data import build_sensitive_data_report, load_text_for_sensitive_scan
from geo_core.storage import init_db as init_core_db, save_surface_asset


REPO_ROOT = Path(__file__).resolve().parent
DEFAULT_DB = REPO_ROOT / "outputs" / "geo.sqlite3"
DEFAULT_SAAS_DB = REPO_ROOT / "outputs" / "geo_saas.sqlite3"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=f"{product_display_name()} offline product CLI")
    subparsers = parser.add_subparsers(dest="command", required=True)

    init_parser = subparsers.add_parser("init-db", help="Initialize local Hedgehog GEO SQLite storage.")
    init_parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    init_parser.add_argument("--project-name", default=f"{product_display_name(include_category=False)} Demo Project")

    ingest_parser = subparsers.add_parser("ingest-sample", help="Ingest deterministic sample data.")
    ingest_parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    ingest_parser.add_argument("--brand-file", type=Path, default=REPO_ROOT / "examples" / "sample-brand.yaml")

    intake_parser = subparsers.add_parser("intake-template", help="Write the customer intake one-pager and SaaS schema.")
    intake_parser.add_argument("--out", type=Path, default=REPO_ROOT / "templates" / "reports" / "customer-intake-checklist.md")
    intake_parser.add_argument("--json-out", type=Path, default=REPO_ROOT / "templates" / "reports" / "customer-intake-schema.json")

    sop_parser = subparsers.add_parser("project-sop", help="Write the internal customer project SOP template.")
    sop_parser.add_argument("--out", type=Path, default=REPO_ROOT / "templates" / "reports" / "customer-project-sop.md")
    sop_parser.add_argument("--json-out", type=Path, default=REPO_ROOT / "templates" / "reports" / "customer-project-sop.json")

    intelligence_parser = subparsers.add_parser(
        "intelligence-requirements",
        help="Write the sampling intelligence operator checklist and schema.",
    )
    intelligence_parser.add_argument(
        "--out",
        type=Path,
        default=REPO_ROOT / "templates" / "reports" / "sampling-intelligence-checklist.md",
    )
    intelligence_parser.add_argument(
        "--json-out",
        type=Path,
        default=REPO_ROOT / "templates" / "reports" / "sampling-intelligence-schema.json",
    )
    intelligence_parser.add_argument(
        "--provided",
        type=Path,
        help="Optional JSON readiness input for accounts, keys, permissions, and operator resources.",
    )

    free_sources_parser = subparsers.add_parser("free-data-sources", help="Write the free/open public data source strategy.")
    free_sources_parser.add_argument("--out", type=Path, default=REPO_ROOT / "templates" / "reports" / "free-data-sources.md")
    free_sources_parser.add_argument("--json-out", type=Path, default=REPO_ROOT / "templates" / "reports" / "free-data-sources.json")

    connectors_parser = subparsers.add_parser("customer-connectors", help="Write customer connector and permission requirements.")
    connectors_parser.add_argument("--out", type=Path, default=REPO_ROOT / "templates" / "reports" / "customer-connectors.md")
    connectors_parser.add_argument("--json-out", type=Path, default=REPO_ROOT / "templates" / "reports" / "customer-connectors.json")

    ai_entry_parser = subparsers.add_parser("ai-entry-requirements", help="Write real AI entry account/API/manual sampling requirements.")
    ai_entry_parser.add_argument("--out", type=Path, default=REPO_ROOT / "templates" / "reports" / "ai-entry-requirements.md")
    ai_entry_parser.add_argument("--json-out", type=Path, default=REPO_ROOT / "templates" / "reports" / "ai-entry-requirements.json")

    research_parser = subparsers.add_parser("research-collect", help="Run free-first GPT CLI, public page, web/app, and manual collection.")
    research_parser.add_argument("--query", required=True)
    research_parser.add_argument("--brand", default="")
    research_parser.add_argument("--market", default="unknown")
    research_parser.add_argument("--gpt-cli-cmd", help="Optional GPT CLI command. If omitted, GEO_GPT_CLI_CMD is used.")
    research_parser.add_argument("--free-search-cmd", help="Optional free search command. If omitted, GEO_FREE_SEARCH_CMD is used.")
    research_parser.add_argument("--seed-page", action="append", default=[], help="Seed public page as URL=local_html_file.")
    research_parser.add_argument("--web-app-platform", default="manual")
    research_parser.add_argument("--web-app-answer-file", type=Path)
    research_parser.add_argument("--screenshot", help="Optional screenshot path captured from the real AI app/web UI.")
    research_parser.add_argument("--page-snapshot", help="Optional page snapshot path captured from the real AI app/web UI.")
    research_parser.add_argument("--citation", action="append", default=[], help="Explicit citation URL observed in the AI app/web answer.")
    research_parser.add_argument("--out", type=Path, default=REPO_ROOT / "outputs" / "research-collection.json")

    auto_repair_parser = subparsers.add_parser("auto-repair", help="Generate and route automatic information-environment repairs.")
    auto_repair_parser.add_argument("--brand-file", type=Path, default=REPO_ROOT / "examples" / "sample-brand.yaml")
    auto_repair_parser.add_argument("--action", action="append", default=[], help="Action catalog id. Defaults to AI surface, schema, feed, and content repairs.")
    auto_repair_parser.add_argument("--allow-website-edit", action="store_true")
    auto_repair_parser.add_argument("--allow-schema-update", action="store_true")
    auto_repair_parser.add_argument("--allow-feed-update", action="store_true")
    auto_repair_parser.add_argument("--allow-content-publish", action="store_true")
    auto_repair_parser.add_argument("--allow-third-party-publish", action="store_true")
    auto_repair_parser.add_argument("--no-customer-approval-required", action="store_true")
    auto_repair_parser.add_argument("--artifact-dir", type=Path, default=REPO_ROOT / "outputs" / "auto-repair" / "artifacts")
    auto_repair_parser.add_argument("--out", type=Path, default=REPO_ROOT / "outputs" / "auto-repair" / "run.json")

    evaluation_parser = subparsers.add_parser("evaluation-framework", help="Write the systematic Hedgehog evaluation and iteration framework.")
    evaluation_parser.add_argument("--out", type=Path, default=REPO_ROOT / "outputs" / "evaluation" / "evaluation-framework.md")
    evaluation_parser.add_argument("--json-out", type=Path, default=REPO_ROOT / "outputs" / "evaluation" / "evaluation-framework.json")

    execution_pack_parser = subparsers.add_parser("real-execution-pack", help="Write a domestic real-project execution pack.")
    execution_pack_parser.add_argument("--project-id", default="seed-001-huohuotu")
    execution_pack_parser.add_argument("--brand", default="火火兔 / Alilo")
    execution_pack_parser.add_argument("--core-product", default="火火兔 V12 早教学习机")
    execution_pack_parser.add_argument("--competitor", action="append", default=["牛听听", "学而思智能", "斑马", "洪恩 ihuman", "贝恩施"])
    execution_pack_parser.add_argument("--out", type=Path, default=REPO_ROOT / "outputs" / "real-validation" / "huohuotu-real-execution-pack.md")
    execution_pack_parser.add_argument("--json-out", type=Path, default=REPO_ROOT / "outputs" / "real-validation" / "huohuotu-real-execution-pack.json")

    day0_tasks_parser = subparsers.add_parser("day0-sampling-tasks", help="Write a Day 0 domestic AI sampling task sheet.")
    day0_tasks_parser.add_argument("--project-id", default="seed-001-huohuotu")
    day0_tasks_parser.add_argument("--brand", default="火火兔 / Alilo")
    day0_tasks_parser.add_argument("--core-product", default="火火兔 V12 早教学习机")
    day0_tasks_parser.add_argument("--competitor", action="append", default=["牛听听", "学而思智能", "斑马", "洪恩 ihuman", "贝恩施"])
    day0_tasks_parser.add_argument("--queries-per-platform", type=int, default=8)
    day0_tasks_parser.add_argument("--rounds-per-query", type=int, default=3)
    day0_tasks_parser.add_argument("--out", type=Path, default=REPO_ROOT / "outputs" / "real-validation" / "huohuotu-day0-sampling-tasks.md")
    day0_tasks_parser.add_argument("--csv-out", type=Path, default=REPO_ROOT / "outputs" / "real-validation" / "huohuotu-day0-sampling-tasks.csv")

    record_capture_parser = subparsers.add_parser("record-capture", help="Record one real AI app/web capture as auditable local evidence.")
    record_capture_parser.add_argument("--tasks-csv", type=Path, default=REPO_ROOT / "outputs" / "real-validation" / "huohuotu-day0-sampling-tasks.csv")
    record_capture_parser.add_argument("--task-id", required=True)
    record_capture_parser.add_argument("--answer-file", type=Path, required=True)
    record_capture_parser.add_argument("--allow-ad-hoc", action="store_true", help="Allow a capture whose task_id is not in the Day 0 task sheet.")
    record_capture_parser.add_argument("--project-id", default="seed-001-huohuotu")
    record_capture_parser.add_argument("--platform")
    record_capture_parser.add_argument("--query-text")
    record_capture_parser.add_argument("--question-type", default="unknown")
    record_capture_parser.add_argument("--sampling-mode", default="ui")
    record_capture_parser.add_argument("--round-index", type=int, default=1)
    record_capture_parser.add_argument("--session-id")
    record_capture_parser.add_argument("--turn-index", type=int)
    record_capture_parser.add_argument("--turn-kind")
    record_capture_parser.add_argument("--probe-family", default="")
    record_capture_parser.add_argument("--variable-under-test", default="")
    record_capture_parser.add_argument("--capture-mode", default="web_or_app_ui")
    record_capture_parser.add_argument("--account-state", default="controlled_account")
    record_capture_parser.add_argument("--region", default="CN")
    record_capture_parser.add_argument("--language", default="zh-CN")
    record_capture_parser.add_argument("--model-version", default="unknown")
    record_capture_parser.add_argument("--citation", action="append", default=[])
    record_capture_parser.add_argument("--screenshot")
    record_capture_parser.add_argument("--page-snapshot")
    record_capture_parser.add_argument("--out", type=Path, default=REPO_ROOT / "outputs" / "real-validation" / "captures" / "capture.json")

    real_run_parser = subparsers.add_parser("real-project-run", help="Run the local real-project scoring, diagnosis, and repair loop.")
    real_run_parser.add_argument("--project-id", default="seed-001-huohuotu")
    real_run_parser.add_argument("--brand-file", type=Path, default=REPO_ROOT / "case-studies" / "seed-001-huohuotu" / "brand.yaml")
    real_run_parser.add_argument("--tasks-csv", type=Path, default=REPO_ROOT / "outputs" / "real-validation" / "huohuotu-day0-sampling-tasks.csv")
    real_run_parser.add_argument("--capture-json", action="append", type=Path, default=[])
    real_run_parser.add_argument("--capture-dir", type=Path)
    real_run_parser.add_argument("--proxy-gpt-cli-limit", type=int, default=0)
    real_run_parser.add_argument("--gpt-cli-cmd", help="Optional GPT CLI command for proxy pipeline tests. If omitted, GEO_GPT_CLI_CMD is used.")
    real_run_parser.add_argument("--allow-website-edit", action="store_true")
    real_run_parser.add_argument("--allow-schema-update", action="store_true")
    real_run_parser.add_argument("--allow-feed-update", action="store_true")
    real_run_parser.add_argument("--allow-content-publish", action="store_true")
    real_run_parser.add_argument("--allow-third-party-publish", action="store_true")
    real_run_parser.add_argument("--no-customer-approval-required", action="store_true")
    real_run_parser.add_argument("--out", type=Path, default=REPO_ROOT / "outputs" / "real-validation" / "huohuotu-real-project-run.md")
    real_run_parser.add_argument("--json-out", type=Path, default=REPO_ROOT / "outputs" / "real-validation" / "huohuotu-real-project-run.json")
    real_run_parser.add_argument("--artifact-dir", type=Path, default=REPO_ROOT / "outputs" / "real-validation" / "huohuotu-repair-artifacts")

    live_boost_parser = subparsers.add_parser("live-boost-pack", help="Write a deployable owned-site, third-party, publish, and retest package for live ranking lift.")
    live_boost_parser.add_argument("--project-id", default="seed-001-huohuotu")
    live_boost_parser.add_argument("--updated-at", default="2026-05-14")
    live_boost_parser.add_argument("--real-run-json", type=Path, default=REPO_ROOT / "outputs" / "real-validation" / "huohuotu-real-project-run.json")
    live_boost_parser.add_argument("--out-dir", type=Path, default=REPO_ROOT / "outputs" / "real-validation" / "huohuotu-live-boost")

    blackbox_plan_parser = subparsers.add_parser("blackbox-probe-plan", help="Write adaptive repeated AI-entry black-box probing tasks.")
    blackbox_plan_parser.add_argument("--project-id", default="seed-001-huohuotu")
    blackbox_plan_parser.add_argument("--platform", action="append", default=[])
    blackbox_plan_parser.add_argument("--sessions-per-platform", type=int, default=100)
    blackbox_plan_parser.add_argument("--out", type=Path, default=REPO_ROOT / "outputs" / "real-validation" / "huohuotu-blackbox-probe-plan.md")
    blackbox_plan_parser.add_argument("--csv-out", type=Path, default=REPO_ROOT / "outputs" / "real-validation" / "huohuotu-blackbox-probe-plan.csv")

    same_query_plan_parser = subparsers.add_parser(
        "same-query-probe-plan",
        help="Write repeated same-query multi-turn tasks for platform variance and source-disclosure stability.",
    )
    same_query_plan_parser.add_argument("--project-id", default="seed-001-huohuotu")
    same_query_plan_parser.add_argument("--platform", action="append", default=[])
    same_query_plan_parser.add_argument("--query-text", required=True)
    same_query_plan_parser.add_argument("--repeats-per-platform", type=int, default=30)
    same_query_plan_parser.add_argument("--probe-family", default="same_query_repeat")
    same_query_plan_parser.add_argument("--question-type", default="category_share")
    same_query_plan_parser.add_argument("--variable-under-test", default="same_query_variance")
    same_query_plan_parser.add_argument("--session-offset", type=int, default=0)
    same_query_plan_parser.add_argument("--out", type=Path, default=REPO_ROOT / "outputs" / "intelligence-campaign" / "same-query-probe-plan.md")
    same_query_plan_parser.add_argument("--csv-out", type=Path, default=REPO_ROOT / "outputs" / "intelligence-campaign" / "same-query-probe-plan.csv")

    mechanism_plan_parser = subparsers.add_parser(
        "mechanism-discovery-plan",
        help="Write the large-sample black-box mechanism discovery plan, query blueprints, and stage gates.",
    )
    mechanism_plan_parser.add_argument("--project-id", default="seed-001-huohuotu")
    mechanism_plan_parser.add_argument("--brand", default="火火兔 / Alilo")
    mechanism_plan_parser.add_argument("--platform", action="append", default=[])
    mechanism_plan_parser.add_argument("--scale-factor", type=int, default=5)
    mechanism_plan_parser.add_argument("--pilot-samples-per-platform-query", type=int)
    mechanism_plan_parser.add_argument("--simulated-brand-count", type=int)
    mechanism_plan_parser.add_argument("--first-wave-query-count", type=int)
    mechanism_plan_parser.add_argument("--current-variance-json", type=Path)
    mechanism_plan_parser.add_argument("--out", type=Path, default=REPO_ROOT / "outputs" / "intelligence-campaign" / "mechanism-discovery-plan.md")
    mechanism_plan_parser.add_argument("--json-out", type=Path, default=REPO_ROOT / "outputs" / "intelligence-campaign" / "mechanism-discovery-plan.json")
    mechanism_plan_parser.add_argument("--query-csv-out", type=Path, default=REPO_ROOT / "outputs" / "intelligence-campaign" / "mechanism-query-blueprints.csv")

    mechanism_queue_parser = subparsers.add_parser(
        "mechanism-task-queue",
        help="Materialize a mechanism-discovery wave into runnable three-turn sampling tasks.",
    )
    mechanism_queue_parser.add_argument("--project-id", default="seed-001-huohuotu")
    mechanism_queue_parser.add_argument("--brand", default="火火兔 / Alilo")
    mechanism_queue_parser.add_argument("--platform", action="append", default=[])
    mechanism_queue_parser.add_argument("--scale-factor", type=int, default=5)
    mechanism_queue_parser.add_argument("--wave-id", default="wave_01_foundation")
    mechanism_queue_parser.add_argument("--pilot-samples-per-platform-query", type=int)
    mechanism_queue_parser.add_argument("--simulated-brand-count", type=int)
    mechanism_queue_parser.add_argument("--first-wave-query-count", type=int)
    mechanism_queue_parser.add_argument("--category", default="2-9 岁儿童早教启蒙学习机")
    mechanism_queue_parser.add_argument("--persona", default="2-9 岁孩子家长")
    mechanism_queue_parser.add_argument("--competitors", default="牛听听、学而思智能、斑马、洪恩、贝恩施")
    mechanism_queue_parser.add_argument("--max-main-samples", type=int)
    mechanism_queue_parser.add_argument("--out", type=Path, default=REPO_ROOT / "outputs" / "intelligence-campaign" / "mechanism-wave-01-tasks.md")
    mechanism_queue_parser.add_argument("--csv-out", type=Path, default=REPO_ROOT / "outputs" / "intelligence-campaign" / "mechanism-wave-01-tasks.csv")

    platform_function_parser = subparsers.add_parser(
        "platform-adoption-function",
        help="Build platform adoption-function candidates from blackbox and source-disclosure reports.",
    )
    platform_function_parser.add_argument("--blackbox-json", type=Path, required=True)
    platform_function_parser.add_argument("--source-disclosure-json", type=Path)
    platform_function_parser.add_argument("--query-scope", required=True)
    platform_function_parser.add_argument("--required-samples", type=int, default=30)
    platform_function_parser.add_argument("--out", type=Path, default=REPO_ROOT / "outputs" / "intelligence-campaign" / "platform-adoption-function.md")
    platform_function_parser.add_argument("--json-out", type=Path, default=REPO_ROOT / "outputs" / "intelligence-campaign" / "platform-adoption-function.json")

    platform_function_v1_parser = subparsers.add_parser(
        "platform-function-v1-report",
        help="Synthesize same-query, source-disclosure, and citation-trace outputs into platform-function hypotheses.",
    )
    platform_function_v1_parser.add_argument("--same-query-json", type=Path, required=True)
    platform_function_v1_parser.add_argument("--source-disclosure-json", type=Path)
    platform_function_v1_parser.add_argument("--citation-trace-json", type=Path)
    platform_function_v1_parser.add_argument("--query-scope", required=True)
    platform_function_v1_parser.add_argument("--out", type=Path, default=REPO_ROOT / "outputs" / "intelligence-campaign" / "platform-function-v1.md")
    platform_function_v1_parser.add_argument("--json-out", type=Path, default=REPO_ROOT / "outputs" / "intelligence-campaign" / "platform-function-v1.json")

    action_loop_parser = subparsers.add_parser(
        "action-experiment-loop",
        help="Turn citation traces and platform adoption candidates into treatment/holdout action experiments.",
    )
    action_loop_parser.add_argument("--project-id", default="seed-001-huohuotu")
    action_loop_parser.add_argument("--brand", default="火火兔 / Alilo")
    action_loop_parser.add_argument("--query-scope", required=True)
    action_loop_parser.add_argument("--citation-trace-json", type=Path, required=True)
    action_loop_parser.add_argument("--platform-adoption-json", type=Path, required=True)
    action_loop_parser.add_argument("--publish-queue", type=Path, default=REPO_ROOT / "outputs" / "real-validation" / "huohuotu-live-boost" / "operations" / "publish-queue.csv")
    action_loop_parser.add_argument("--account-pool", type=Path)
    action_loop_parser.add_argument("--owned-domain", action="append", default=[])
    action_loop_parser.add_argument("--competitor-domain", action="append", default=[])
    action_loop_parser.add_argument("--out", type=Path, default=REPO_ROOT / "outputs" / "intelligence-campaign" / "action-experiment-loop.md")
    action_loop_parser.add_argument("--json-out", type=Path, default=REPO_ROOT / "outputs" / "intelligence-campaign" / "action-experiment-loop.json")
    action_loop_parser.add_argument("--csv-out", type=Path, default=REPO_ROOT / "outputs" / "intelligence-campaign" / "action-experiment-queue.csv")

    blackbox_analyze_parser = subparsers.add_parser("blackbox-analyze", help="Analyze repeated AI-entry samples for distribution and provisional black-box weights.")
    blackbox_analyze_parser.add_argument("--project-id", default="seed-001-huohuotu")
    blackbox_analyze_parser.add_argument("--brand", default="火火兔 / Alilo")
    blackbox_analyze_parser.add_argument("--real-run-json", type=Path, default=REPO_ROOT / "outputs" / "real-validation" / "huohuotu-real-project-run.json")
    blackbox_analyze_parser.add_argument("--capture-json", action="append", type=Path, default=[])
    blackbox_analyze_parser.add_argument("--capture-dir", type=Path)
    blackbox_analyze_parser.add_argument("--required-rounds-per-platform", type=int, default=100)
    blackbox_analyze_parser.add_argument("--platform", action="append", default=[])
    blackbox_analyze_parser.add_argument("--out", type=Path, default=REPO_ROOT / "outputs" / "real-validation" / "huohuotu-blackbox-probe-report.md")
    blackbox_analyze_parser.add_argument("--json-out", type=Path, default=REPO_ROOT / "outputs" / "real-validation" / "huohuotu-blackbox-probe-report.json")

    intelligence_plan_parser = subparsers.add_parser(
        "intelligence-campaign-plan",
        help="Write an adaptive information collection campaign for repeated AI-entry probing.",
    )
    intelligence_plan_parser.add_argument("--project-id", default="seed-001-huohuotu")
    intelligence_plan_parser.add_argument("--brand", default="火火兔 / Alilo")
    intelligence_plan_parser.add_argument("--campaign-id", default="huohuotu-adaptive-intelligence")
    intelligence_plan_parser.add_argument("--rounds", type=int, default=100)
    intelligence_plan_parser.add_argument("--conversations-per-round", type=int, default=100)
    intelligence_plan_parser.add_argument("--platform", action="append", default=[])
    intelligence_plan_parser.add_argument("--out", type=Path, default=REPO_ROOT / "outputs" / "intelligence-campaign" / "campaign-plan.md")
    intelligence_plan_parser.add_argument("--json-out", type=Path, default=REPO_ROOT / "outputs" / "intelligence-campaign" / "campaign-plan.json")
    intelligence_plan_parser.add_argument("--csv-out", type=Path, default=REPO_ROOT / "outputs" / "intelligence-campaign" / "campaign-tasks.csv")

    intelligence_round_parser = subparsers.add_parser(
        "intelligence-campaign-round",
        help="Run or queue one information collection round with retrospective.",
    )
    intelligence_round_parser.add_argument("--project-id", default="seed-001-huohuotu")
    intelligence_round_parser.add_argument("--brand", default="火火兔 / Alilo")
    intelligence_round_parser.add_argument("--campaign-id", default="huohuotu-adaptive-intelligence")
    intelligence_round_parser.add_argument("--round-index", type=int, default=1)
    intelligence_round_parser.add_argument("--conversations-per-round", type=int, default=100)
    intelligence_round_parser.add_argument("--platform", action="append", default=[])
    intelligence_round_parser.add_argument("--execute-limit", type=int, default=0, help="Number of conversations to execute through the GPT CLI proxy now; remaining tasks stay queued.")
    intelligence_round_parser.add_argument("--gpt-cli-command", default="", help="Optional GPT CLI command. If omitted, GEO_GPT_CLI_CMD is used.")
    intelligence_round_parser.add_argument("--out", type=Path, default=REPO_ROOT / "outputs" / "intelligence-campaign" / "round-001.md")
    intelligence_round_parser.add_argument("--json-out", type=Path, default=REPO_ROOT / "outputs" / "intelligence-campaign" / "round-001.json")
    intelligence_round_parser.add_argument("--csv-out", type=Path, default=REPO_ROOT / "outputs" / "intelligence-campaign" / "round-001-tasks.csv")

    browser_sampling_parser = subparsers.add_parser(
        "browser-sampling-run",
        help="Execute queued campaign tasks against real AI web/App entries with Playwright screenshots and snapshots.",
    )
    browser_sampling_parser.add_argument("--tasks-csv", type=Path, default=REPO_ROOT / "outputs" / "intelligence-campaign" / "round-001-tasks.csv")
    browser_sampling_parser.add_argument("--execute-limit", type=int, default=1)
    browser_sampling_parser.add_argument("--platform", action="append", default=[])
    browser_sampling_parser.add_argument("--dry-run", action="store_true")
    browser_sampling_parser.add_argument("--headless", action="store_true")
    browser_sampling_parser.add_argument("--node-bin", default="")
    browser_sampling_parser.add_argument("--node-modules-dir", default="")
    browser_sampling_parser.add_argument("--script", type=Path, default=REPO_ROOT / "scripts" / "browser_ai_sampler.mjs")
    browser_sampling_parser.add_argument("--timeout-ms", type=int, default=45000)
    browser_sampling_parser.add_argument("--input-wait-ms", type=int, default=12000)
    browser_sampling_parser.add_argument("--initial-wait-ms", type=int, default=5000)
    browser_sampling_parser.add_argument("--wait-after-submit-ms", type=int, default=15000)
    browser_sampling_parser.add_argument("--manual-intervention-wait-ms", type=int, default=600000)
    browser_sampling_parser.add_argument("--slow-mo-ms", type=int, default=0)
    browser_sampling_parser.add_argument("--browser-channel", default="", help="Optional Playwright browser channel, e.g. chrome, to share the same local profile engine used during manual login.")
    browser_sampling_parser.add_argument("--out-dir", type=Path, default=REPO_ROOT / "outputs" / "intelligence-campaign" / "browser-captures")
    browser_sampling_parser.add_argument("--user-data-root", type=Path, default=REPO_ROOT / "outputs" / "intelligence-campaign" / "browser-profiles")
    browser_sampling_parser.add_argument("--out", type=Path, default=REPO_ROOT / "outputs" / "intelligence-campaign" / "browser-sampling-run.md")
    browser_sampling_parser.add_argument("--json-out", type=Path, default=REPO_ROOT / "outputs" / "intelligence-campaign" / "browser-sampling-run.json")

    browser_login_parser = subparsers.add_parser(
        "browser-login-prepare",
        help="Open real AI web/App entries for human login and persist local browser profiles for later sampling.",
    )
    browser_login_parser.add_argument("--platform", action="append", default=[])
    browser_login_parser.add_argument("--dry-run", action="store_true")
    browser_login_parser.add_argument("--node-bin", default="")
    browser_login_parser.add_argument("--node-modules-dir", default="")
    browser_login_parser.add_argument("--script", type=Path, default=REPO_ROOT / "scripts" / "browser_ai_sampler.mjs")
    browser_login_parser.add_argument("--timeout-ms", type=int, default=45000)
    browser_login_parser.add_argument("--input-wait-ms", type=int, default=12000)
    browser_login_parser.add_argument("--initial-wait-ms", type=int, default=5000)
    browser_login_parser.add_argument("--wait-after-submit-ms", type=int, default=15000)
    browser_login_parser.add_argument("--manual-intervention-wait-ms", type=int, default=600000)
    browser_login_parser.add_argument("--slow-mo-ms", type=int, default=0)
    browser_login_parser.add_argument("--browser-channel", default="", help="Optional Playwright browser channel, e.g. chrome, to share the same local profile engine used during manual login.")
    browser_login_parser.add_argument("--login-wait-ms", type=int, default=600000)
    browser_login_parser.add_argument("--out-dir", type=Path, default=REPO_ROOT / "outputs" / "intelligence-campaign" / "browser-captures")
    browser_login_parser.add_argument("--user-data-root", type=Path, default=REPO_ROOT / "outputs" / "intelligence-campaign" / "browser-profiles")
    browser_login_parser.add_argument("--out", type=Path, default=REPO_ROOT / "outputs" / "intelligence-campaign" / "browser-login-prepare.md")
    browser_login_parser.add_argument("--json-out", type=Path, default=REPO_ROOT / "outputs" / "intelligence-campaign" / "browser-login-prepare.json")

    account_template_parser = subparsers.add_parser(
        "browser-account-pool-template",
        help="Write a secret-free multi-account browser profile pool template.",
    )
    account_template_parser.add_argument("--platform", action="append", default=[])
    account_template_parser.add_argument("--accounts-per-platform", type=int, default=2)
    account_template_parser.add_argument("--user-data-root", type=Path, default=REPO_ROOT / "outputs" / "intelligence-campaign" / "browser-profiles")
    account_template_parser.add_argument("--out", type=Path, default=REPO_ROOT / "outputs" / "intelligence-campaign" / "browser-account-pool.template.json")

    account_login_parser = subparsers.add_parser(
        "browser-account-login-prepare",
        help="Open every account profile in the pool for human login and persist local browser state.",
    )
    account_login_parser.add_argument("--account-pool", type=Path, required=True)
    account_login_parser.add_argument("--platform", action="append", default=[])
    account_login_parser.add_argument("--account-login-secrets", type=Path, help="Local-only JSON with account_id -> login phone. Never rendered in reports.")
    account_login_parser.add_argument("--dry-run", action="store_true")
    account_login_parser.add_argument("--node-bin", default="")
    account_login_parser.add_argument("--node-modules-dir", default="")
    account_login_parser.add_argument("--script", type=Path, default=REPO_ROOT / "scripts" / "browser_ai_sampler.mjs")
    account_login_parser.add_argument("--timeout-ms", type=int, default=45000)
    account_login_parser.add_argument("--input-wait-ms", type=int, default=12000)
    account_login_parser.add_argument("--initial-wait-ms", type=int, default=5000)
    account_login_parser.add_argument("--wait-after-submit-ms", type=int, default=15000)
    account_login_parser.add_argument("--manual-intervention-wait-ms", type=int, default=600000)
    account_login_parser.add_argument("--slow-mo-ms", type=int, default=0)
    account_login_parser.add_argument("--browser-channel", default="", help="Optional Playwright browser channel, e.g. chrome, to share the same local profile engine used during manual login.")
    account_login_parser.add_argument("--login-wait-ms", type=int, default=600000)
    account_login_parser.add_argument("--out-dir", type=Path, default=REPO_ROOT / "outputs" / "intelligence-campaign" / "browser-captures")
    account_login_parser.add_argument("--user-data-root", type=Path, default=REPO_ROOT / "outputs" / "intelligence-campaign" / "browser-profiles")
    account_login_parser.add_argument("--out", type=Path, default=REPO_ROOT / "outputs" / "intelligence-campaign" / "browser-account-login-prepare.md")
    account_login_parser.add_argument("--json-out", type=Path, default=REPO_ROOT / "outputs" / "intelligence-campaign" / "browser-account-login-prepare.json")

    account_sampling_parser = subparsers.add_parser(
        "browser-account-sampling-run",
        help="Execute real AI-entry sampling through a multi-account lease pool and parallel account queues.",
    )
    account_sampling_parser.add_argument("--tasks-csv", type=Path, default=REPO_ROOT / "outputs" / "intelligence-campaign" / "round-001-tasks.csv")
    account_sampling_parser.add_argument("--account-pool", type=Path, required=True)
    account_sampling_parser.add_argument("--execute-limit", type=int, default=1)
    account_sampling_parser.add_argument("--platform", action="append", default=[])
    account_sampling_parser.add_argument("--max-workers", type=int, default=2)
    account_sampling_parser.add_argument("--dry-run", action="store_true")
    account_sampling_parser.add_argument("--headless", action="store_true")
    account_sampling_parser.add_argument("--node-bin", default="")
    account_sampling_parser.add_argument("--node-modules-dir", default="")
    account_sampling_parser.add_argument("--script", type=Path, default=REPO_ROOT / "scripts" / "browser_ai_sampler.mjs")
    account_sampling_parser.add_argument("--timeout-ms", type=int, default=45000)
    account_sampling_parser.add_argument("--input-wait-ms", type=int, default=12000)
    account_sampling_parser.add_argument("--initial-wait-ms", type=int, default=5000)
    account_sampling_parser.add_argument("--wait-after-submit-ms", type=int, default=15000)
    account_sampling_parser.add_argument("--manual-intervention-wait-ms", type=int, default=600000)
    account_sampling_parser.add_argument("--slow-mo-ms", type=int, default=0)
    account_sampling_parser.add_argument("--browser-channel", default="", help="Optional Playwright browser channel, e.g. chrome, to share the same local profile engine used during manual login.")
    account_sampling_parser.add_argument("--out-dir", type=Path, default=REPO_ROOT / "outputs" / "intelligence-campaign" / "browser-captures")
    account_sampling_parser.add_argument("--user-data-root", type=Path, default=REPO_ROOT / "outputs" / "intelligence-campaign" / "browser-profiles")
    account_sampling_parser.add_argument("--out", type=Path, default=REPO_ROOT / "outputs" / "intelligence-campaign" / "browser-account-sampling-run.md")
    account_sampling_parser.add_argument("--json-out", type=Path, default=REPO_ROOT / "outputs" / "intelligence-campaign" / "browser-account-sampling-run.json")

    account_conversation_parser = subparsers.add_parser(
        "browser-account-conversation-run",
        help="Execute grouped same-session conversations through the account pool; each session keeps main/source/weight turns together.",
    )
    account_conversation_parser.add_argument("--tasks-csv", type=Path, default=REPO_ROOT / "outputs" / "intelligence-campaign" / "round-001-tasks.csv")
    account_conversation_parser.add_argument("--account-pool", type=Path, required=True)
    account_conversation_parser.add_argument("--execute-limit", type=int, default=1, help="Number of conversations/sessions to execute.")
    account_conversation_parser.add_argument("--platform", action="append", default=[])
    account_conversation_parser.add_argument("--max-workers", type=int, default=2)
    account_conversation_parser.add_argument("--dry-run", action="store_true")
    account_conversation_parser.add_argument("--headless", action="store_true")
    account_conversation_parser.add_argument("--node-bin", default="")
    account_conversation_parser.add_argument("--node-modules-dir", default="")
    account_conversation_parser.add_argument("--script", type=Path, default=REPO_ROOT / "scripts" / "browser_ai_sampler.mjs")
    account_conversation_parser.add_argument("--timeout-ms", type=int, default=45000)
    account_conversation_parser.add_argument("--input-wait-ms", type=int, default=12000)
    account_conversation_parser.add_argument("--initial-wait-ms", type=int, default=5000)
    account_conversation_parser.add_argument("--wait-after-submit-ms", type=int, default=15000)
    account_conversation_parser.add_argument("--manual-intervention-wait-ms", type=int, default=600000)
    account_conversation_parser.add_argument("--slow-mo-ms", type=int, default=0)
    account_conversation_parser.add_argument("--browser-channel", default="", help="Optional Playwright browser channel, e.g. chrome, to share the same local profile engine used during manual login.")
    account_conversation_parser.add_argument("--out-dir", type=Path, default=REPO_ROOT / "outputs" / "intelligence-campaign" / "browser-conversation-captures")
    account_conversation_parser.add_argument("--user-data-root", type=Path, default=REPO_ROOT / "outputs" / "intelligence-campaign" / "browser-profiles")
    account_conversation_parser.add_argument("--out", type=Path, default=REPO_ROOT / "outputs" / "intelligence-campaign" / "browser-account-conversation-run.md")
    account_conversation_parser.add_argument("--json-out", type=Path, default=REPO_ROOT / "outputs" / "intelligence-campaign" / "browser-account-conversation-run.json")
    account_conversation_parser.add_argument("--human-verification-out", type=Path, default=None)
    account_conversation_parser.add_argument("--human-verification-json-out", type=Path, default=None)
    account_conversation_parser.add_argument("--verification-account-pool-out", type=Path, default=None)

    citation_trace_parser = subparsers.add_parser(
        "citation-trace-lab",
        help="Build the visible/self-reported/inferred/verified citation trace lab from captures.",
    )
    citation_trace_parser.add_argument("--capture-json", action="append", type=Path, default=[])
    citation_trace_parser.add_argument("--capture-dir", type=Path)
    citation_trace_parser.add_argument("--candidate-source-json", type=Path, help="Optional JSON list of candidate source snapshots.")
    citation_trace_parser.add_argument("--brand-domain", action="append", default=[])
    citation_trace_parser.add_argument("--competitor-domain", action="append", default=[])
    citation_trace_parser.add_argument("--out", type=Path, default=REPO_ROOT / "outputs" / "intelligence-campaign" / "citation-trace-lab.md")
    citation_trace_parser.add_argument("--json-out", type=Path, default=REPO_ROOT / "outputs" / "intelligence-campaign" / "citation-trace-lab.json")

    source_disclosure_parser = subparsers.add_parser(
        "source-disclosure-lab",
        help="Audit AI-entry source disclosure mechanisms such as visible links, read-page counts, and search result cards.",
    )
    source_disclosure_parser.add_argument("--capture-json", action="append", type=Path, default=[])
    source_disclosure_parser.add_argument("--capture-dir", type=Path)
    source_disclosure_parser.add_argument("--out", type=Path, default=REPO_ROOT / "outputs" / "intelligence-campaign" / "source-disclosure-lab.md")
    source_disclosure_parser.add_argument("--json-out", type=Path, default=REPO_ROOT / "outputs" / "intelligence-campaign" / "source-disclosure-lab.json")

    sample_variance_parser = subparsers.add_parser(
        "sample-variance-report",
        help="Report repeated-sample variance by platform, query, and account.",
    )
    sample_variance_parser.add_argument("--capture-json", action="append", type=Path, default=[])
    sample_variance_parser.add_argument("--capture-dir", type=Path)
    sample_variance_parser.add_argument("--brand-alias", action="append", default=[])
    sample_variance_parser.add_argument("--competitor", action="append", default=[])
    sample_variance_parser.add_argument("--minimum-samples", type=int, default=30)
    sample_variance_parser.add_argument("--out", type=Path, default=REPO_ROOT / "outputs" / "intelligence-campaign" / "sample-variance-report.md")
    sample_variance_parser.add_argument("--json-out", type=Path, default=REPO_ROOT / "outputs" / "intelligence-campaign" / "sample-variance-report.json")

    same_query_distribution_parser = subparsers.add_parser(
        "same-query-distribution-report",
        help="Estimate same-query platform distributions, confidence, and mechanism hypotheses from repeated samples.",
    )
    same_query_distribution_parser.add_argument("--capture-json", action="append", type=Path, default=[])
    same_query_distribution_parser.add_argument("--capture-dir", type=Path)
    same_query_distribution_parser.add_argument("--query-text", action="append", default=[])
    same_query_distribution_parser.add_argument("--brand-alias", action="append", default=[])
    same_query_distribution_parser.add_argument("--competitor", action="append", default=[])
    same_query_distribution_parser.add_argument("--minimum-samples", type=int, default=30)
    same_query_distribution_parser.add_argument("--strong-samples", type=int, default=100)
    same_query_distribution_parser.add_argument("--out", type=Path, default=REPO_ROOT / "outputs" / "intelligence-campaign" / "same-query-distribution-report.md")
    same_query_distribution_parser.add_argument("--json-out", type=Path, default=REPO_ROOT / "outputs" / "intelligence-campaign" / "same-query-distribution-report.json")

    platform_function_tasks_parser = subparsers.add_parser(
        "platform-function-24k-tasks",
        help="Generate account-balanced task queues for the 24k platform-function black-box experiment.",
    )
    platform_function_tasks_parser.add_argument("--project-id", default="platform-function-24k")
    platform_function_tasks_parser.add_argument("--platform", action="append", default=[])
    platform_function_tasks_parser.add_argument("--repeats-per-cell", type=int, default=50)
    platform_function_tasks_parser.add_argument("--round-count", type=int, default=12)
    platform_function_tasks_parser.add_argument("--seed", type=int, default=20260516)
    platform_function_tasks_parser.add_argument("--account-count-per-platform", type=int, default=9)
    platform_function_tasks_parser.add_argument("--out-dir", type=Path, default=REPO_ROOT / "outputs" / "intelligence-campaign" / "platform-function-24k")

    platform_function_tranche_parser = subparsers.add_parser(
        "platform-function-stratified-tranche",
        help="Write a balanced execution tranche for the 24k platform-function experiment.",
    )
    platform_function_tranche_parser.add_argument("--tasks-csv", type=Path, required=True)
    platform_function_tranche_parser.add_argument("--completed-capture-dir", type=Path)
    platform_function_tranche_parser.add_argument("--account-pool", type=Path, help="Optional active account pool used to remap desired_account_id.")
    platform_function_tranche_parser.add_argument("--platform", action="append", default=[])
    platform_function_tranche_parser.add_argument("--round-id")
    platform_function_tranche_parser.add_argument("--per-platform-limit", type=int, default=120)
    platform_function_tranche_parser.add_argument("--out", type=Path, required=True)
    platform_function_tranche_parser.add_argument("--json-out", type=Path, required=True)

    platform_function_deepening_parser = subparsers.add_parser(
        "platform-function-cell-deepening-tranche",
        help="Write same-query repeat tasks for high-value platform-function cells.",
    )
    platform_function_deepening_parser.add_argument("--tasks-csv", type=Path, required=True)
    platform_function_deepening_parser.add_argument("--completed-capture-dir", type=Path)
    platform_function_deepening_parser.add_argument("--account-pool", type=Path, help="Optional active account pool used to remap desired_account_id.")
    platform_function_deepening_parser.add_argument("--platform", action="append", default=[])
    platform_function_deepening_parser.add_argument("--brand-id", action="append", default=[])
    platform_function_deepening_parser.add_argument("--question-class", action="append", default=[])
    platform_function_deepening_parser.add_argument("--variant-index", action="append", type=int, default=[])
    platform_function_deepening_parser.add_argument("--target-per-cell", type=int, default=30)
    platform_function_deepening_parser.add_argument("--max-total", type=int, default=360)
    platform_function_deepening_parser.add_argument("--out", type=Path, required=True)
    platform_function_deepening_parser.add_argument("--json-out", type=Path, required=True)

    platform_function_valid_parser = subparsers.add_parser(
        "platform-function-valid-captures",
        help="Build a deduplicated valid capture directory keyed by completed task_id.",
    )
    platform_function_valid_parser.add_argument("--run-json", action="append", type=Path, required=True)
    platform_function_valid_parser.add_argument("--capture-dir", type=Path, required=True)
    platform_function_valid_parser.add_argument("--out-dir", type=Path, required=True)
    platform_function_valid_parser.add_argument("--json-out", type=Path, required=True)

    platform_function_gate_parser = subparsers.add_parser(
        "platform-function-phase-one-gate",
        help="Assess whether the 24k platform-function first phase is complete before phase 2.",
    )
    platform_function_gate_parser.add_argument("--tasks-csv", type=Path, required=True)
    platform_function_gate_parser.add_argument("--completed-capture-dir", type=Path, required=True)
    platform_function_gate_parser.add_argument("--platform", action="append", default=[])
    platform_function_gate_parser.add_argument("--min-samples-per-cell", type=int, default=50)
    platform_function_gate_parser.add_argument("--out", type=Path, required=True)
    platform_function_gate_parser.add_argument("--json-out", type=Path, required=True)

    platform_function_phase_two_parser = subparsers.add_parser(
        "platform-function-phase-two-plan",
        help="Plan second-stage platform-function experiments after phase-one gates pass.",
    )
    platform_function_phase_two_parser.add_argument("--tasks-csv", type=Path, required=True)
    platform_function_phase_two_parser.add_argument("--completed-capture-dir", type=Path, required=True)
    platform_function_phase_two_parser.add_argument("--platform", action="append", default=[])
    platform_function_phase_two_parser.add_argument("--min-samples-per-cell", type=int, default=50)
    platform_function_phase_two_parser.add_argument("--allow-partial", action="store_true", help="Preview phase-2 volume even if phase 1 is incomplete; do not use for execution.")
    platform_function_phase_two_parser.add_argument("--out", type=Path, required=True)
    platform_function_phase_two_parser.add_argument("--json-out", type=Path, required=True)

    account_health_parser = subparsers.add_parser(
        "account-health-ledger",
        help="Build an account health table from account pool aliases and browser run reports.",
    )
    account_health_parser.add_argument("--account-pool", type=Path, required=True)
    account_health_parser.add_argument("--run-json", action="append", type=Path, default=[])
    account_health_parser.add_argument("--out", type=Path, required=True)
    account_health_parser.add_argument("--json-out", type=Path, required=True)
    account_health_parser.add_argument("--csv-out", type=Path, required=True)

    rate_limit_parser = subparsers.add_parser(
        "platform-rate-limit-model",
        help="Estimate operational cooldown/rate-limit patterns by platform, account, and question type.",
    )
    rate_limit_parser.add_argument("--run-json", action="append", type=Path, required=True)
    rate_limit_parser.add_argument("--out", type=Path, required=True)
    rate_limit_parser.add_argument("--json-out", type=Path, required=True)
    rate_limit_parser.add_argument("--csv-out", type=Path, required=True)

    retry_plan_parser = subparsers.add_parser(
        "browser-conversation-retry-plan",
        help="Write retry tasks and a cooled account pool for failed or incomplete browser conversation runs.",
    )
    retry_plan_parser.add_argument("--tasks-csv", type=Path, required=True)
    retry_plan_parser.add_argument("--run-json", type=Path, required=True)
    retry_plan_parser.add_argument("--capture-dir", type=Path, required=True)
    retry_plan_parser.add_argument("--account-pool", type=Path, required=True)
    retry_plan_parser.add_argument("--exclude-account", action="append", default=[])
    retry_plan_parser.add_argument("--out", type=Path, required=True)
    retry_plan_parser.add_argument("--json-out", type=Path, required=True)
    retry_plan_parser.add_argument("--retry-tasks-csv", type=Path, required=True)
    retry_plan_parser.add_argument("--retry-account-pool", type=Path, required=True)

    verification_parser = subparsers.add_parser(
        "human-verification-worklist",
        help="Write a Human-in-the-loop verification worklist and mark captcha/login accounts as verification_hold.",
    )
    verification_parser.add_argument("--account-pool", type=Path, required=True)
    verification_parser.add_argument("--run-json", action="append", type=Path, required=True)
    verification_parser.add_argument("--account-pool-out", type=Path, required=True)
    verification_parser.add_argument("--out", type=Path, required=True)
    verification_parser.add_argument("--json-out", type=Path, required=True)

    phase_two_tasks_parser = subparsers.add_parser(
        "platform-function-phase-two-tasks",
        help="Generate executable phase-2 same-query tasks that extend selected cells from 50 toward 100+ samples.",
    )
    phase_two_tasks_parser.add_argument("--tasks-csv", type=Path, required=True)
    phase_two_tasks_parser.add_argument("--completed-capture-dir", type=Path, required=True)
    phase_two_tasks_parser.add_argument("--account-pool", type=Path, required=True)
    phase_two_tasks_parser.add_argument("--platform", action="append", default=[])
    phase_two_tasks_parser.add_argument("--brand-id", action="append", default=[])
    phase_two_tasks_parser.add_argument("--question-class", action="append", default=[])
    phase_two_tasks_parser.add_argument("--target-per-cell", type=int, default=100)
    phase_two_tasks_parser.add_argument("--min-completed-per-cell", type=int, default=50)
    phase_two_tasks_parser.add_argument("--max-total", type=int, default=360)
    phase_two_tasks_parser.add_argument("--out-main", type=Path, required=True)
    phase_two_tasks_parser.add_argument("--out-allturns", type=Path, required=True)
    phase_two_tasks_parser.add_argument("--out", type=Path, required=True)
    phase_two_tasks_parser.add_argument("--json-out", type=Path, required=True)

    batch_postprocess_parser = subparsers.add_parser(
        "platform-function-batch-postprocess",
        help="Merge batch captures and regenerate gate, distribution, source disclosure, citation trace, and platform-function reports.",
    )
    batch_postprocess_parser.add_argument("--tasks-csv", type=Path, required=True)
    batch_postprocess_parser.add_argument("--previous-capture-dir", type=Path, required=True)
    batch_postprocess_parser.add_argument("--batch-capture-dir", action="append", type=Path, required=True)
    batch_postprocess_parser.add_argument("--out-capture-dir", type=Path, required=True)
    batch_postprocess_parser.add_argument("--platform", action="append", default=[])
    batch_postprocess_parser.add_argument("--brand-domain", action="append", default=[])
    batch_postprocess_parser.add_argument("--brand-alias", action="append", default=[])
    batch_postprocess_parser.add_argument("--competitor", action="append", default=[])
    batch_postprocess_parser.add_argument("--min-samples-per-cell", type=int, default=50)
    batch_postprocess_parser.add_argument("--minimum-samples", type=int, default=30)
    batch_postprocess_parser.add_argument("--strong-samples", type=int, default=50)
    batch_postprocess_parser.add_argument("--merge-json-out", type=Path, required=True)
    batch_postprocess_parser.add_argument("--gate-out", type=Path, required=True)
    batch_postprocess_parser.add_argument("--gate-json-out", type=Path, required=True)
    batch_postprocess_parser.add_argument("--same-query-out", type=Path, required=True)
    batch_postprocess_parser.add_argument("--same-query-json-out", type=Path, required=True)
    batch_postprocess_parser.add_argument("--source-disclosure-out", type=Path, required=True)
    batch_postprocess_parser.add_argument("--source-disclosure-json-out", type=Path, required=True)
    batch_postprocess_parser.add_argument("--citation-trace-out", type=Path, required=True)
    batch_postprocess_parser.add_argument("--citation-trace-json-out", type=Path, required=True)
    batch_postprocess_parser.add_argument("--platform-function-out", type=Path, required=True)
    batch_postprocess_parser.add_argument("--platform-function-json-out", type=Path, required=True)
    batch_postprocess_parser.add_argument("--query-scope", required=True)

    publish_design_parser = subparsers.add_parser(
        "publish-experiment-design",
        help="Build staged publishing experiments with treatment/holdout query families.",
    )
    publish_design_parser.add_argument("--publish-queue", type=Path, default=REPO_ROOT / "outputs" / "real-validation" / "huohuotu-live-boost-domestic-live" / "operations" / "publish-queue.csv")
    publish_design_parser.add_argument("--batch-size", type=int, default=2)
    publish_design_parser.add_argument("--start-day", type=int, default=0)
    publish_design_parser.add_argument("--out", type=Path, default=REPO_ROOT / "outputs" / "real-validation" / "content-experiments" / "publish-experiment-design.md")
    publish_design_parser.add_argument("--json-out", type=Path, default=REPO_ROOT / "outputs" / "real-validation" / "content-experiments" / "publish-experiment-design.json")

    v3_parser = subparsers.add_parser("hedgehog-v3-plan", help="Write the Hedgehog V3 product architecture, dependencies, weights, and reference mapping.")
    v3_parser.add_argument("--out", type=Path, default=REPO_ROOT / "docs" / "HEDGEHOG_V3_PRODUCT_PLAN.md")
    v3_parser.add_argument("--json-out", type=Path, default=REPO_ROOT / "outputs" / "v3" / "hedgehog-v3-plan.json")

    search_candidate_parser = subparsers.add_parser("search-candidate-lab", help="Reconstruct the search candidate pool for AI-entry source selection analysis.")
    search_candidate_parser.add_argument("--candidate-csv", type=Path, required=True)
    search_candidate_parser.add_argument("--ai-visible-url", action="append", default=[])
    search_candidate_parser.add_argument("--owned-domain", action="append", default=[])
    search_candidate_parser.add_argument("--competitor-domain", action="append", default=[])
    search_candidate_parser.add_argument("--out", type=Path, default=REPO_ROOT / "outputs" / "v3" / "search-candidate-lab.md")
    search_candidate_parser.add_argument("--json-out", type=Path, default=REPO_ROOT / "outputs" / "v3" / "search-candidate-lab.json")

    absorption_parser = subparsers.add_parser("citation-absorption-report", help="Measure whether selected/candidate sources are absorbed into AI answers.")
    absorption_parser.add_argument("--capture-json", action="append", type=Path, default=[])
    absorption_parser.add_argument("--capture-dir", type=Path)
    absorption_parser.add_argument("--candidate-source-json", type=Path, required=True)
    absorption_parser.add_argument("--min-overlap", type=float, default=0.08)
    absorption_parser.add_argument("--out", type=Path, default=REPO_ROOT / "outputs" / "v3" / "citation-absorption-report.md")
    absorption_parser.add_argument("--json-out", type=Path, default=REPO_ROOT / "outputs" / "v3" / "citation-absorption-report.json")

    controlled_content_parser = subparsers.add_parser("controlled-content-lab", help="Build controlled content experiment cells and content-quality variables.")
    controlled_content_parser.add_argument("--platform", action="append", default=[])
    controlled_content_parser.add_argument("--query-family", action="append", default=[])
    controlled_content_parser.add_argument("--max-cells", type=int, default=60)
    controlled_content_parser.add_argument("--out", type=Path, default=REPO_ROOT / "outputs" / "v3" / "controlled-content-lab.md")
    controlled_content_parser.add_argument("--json-out", type=Path, default=REPO_ROOT / "outputs" / "v3" / "controlled-content-lab.json")

    gap_audit_parser = subparsers.add_parser("product-gap-audit", help="Compare current implementation and real execution against the final product design.")
    gap_audit_parser.add_argument("--real-run-json", type=Path, default=REPO_ROOT / "outputs" / "real-validation" / "huohuotu-real-project-run.json")
    gap_audit_parser.add_argument("--out", type=Path, default=REPO_ROOT / "outputs" / "real-validation" / "product-design-gap-audit.md")
    gap_audit_parser.add_argument("--json-out", type=Path, default=REPO_ROOT / "outputs" / "real-validation" / "product-design-gap-audit.json")

    retest_compare_parser = subparsers.add_parser("retest-compare", help="Compare baseline and retest reports with holdout attribution.")
    retest_compare_parser.add_argument("--baseline-json", type=Path, required=True)
    retest_compare_parser.add_argument("--retest-json", type=Path, required=True)
    retest_compare_parser.add_argument("--action-id", action="append", default=[])
    retest_compare_parser.add_argument("--retest-day", type=int, default=7)
    retest_compare_parser.add_argument("--holdout-query-type", action="append", default=[])
    retest_compare_parser.add_argument("--out", type=Path, default=REPO_ROOT / "outputs" / "real-validation" / "retest-attribution.md")
    retest_compare_parser.add_argument("--json-out", type=Path, default=REPO_ROOT / "outputs" / "real-validation" / "retest-attribution.json")

    post_publish_parser = subparsers.add_parser("post-publish-audit", help="Audit published URLs for crawl/index/AI retest visibility.")
    post_publish_parser.add_argument("--project-id", default="seed-001-huohuotu")
    post_publish_parser.add_argument("--publish-queue", type=Path, default=REPO_ROOT / "outputs" / "real-validation" / "huohuotu-live-boost" / "operations" / "publish-queue.csv")
    post_publish_parser.add_argument("--observed-json", type=Path, help="Optional URL status map keyed by published URL.")
    post_publish_parser.add_argument("--out", type=Path, default=REPO_ROOT / "outputs" / "real-validation" / "post-publish-audit.md")
    post_publish_parser.add_argument("--json-out", type=Path, default=REPO_ROOT / "outputs" / "real-validation" / "post-publish-audit.json")

    content_plan_parser = subparsers.add_parser(
        "content-experiment-plan",
        help="Generate content publishing action experiments from a live boost publish queue.",
    )
    content_plan_parser.add_argument("--project-id", default="seed-001-huohuotu")
    content_plan_parser.add_argument("--brand", default="火火兔 / Alilo")
    content_plan_parser.add_argument("--publish-queue", type=Path, default=REPO_ROOT / "outputs" / "real-validation" / "huohuotu-live-boost" / "operations" / "publish-queue.csv")
    content_plan_parser.add_argument("--platform", action="append", default=[], help="AI entry to retest. Repeat for multiple platforms.")
    content_plan_parser.add_argument("--sample-size", type=int, default=100, help="Minimum independent samples per exact query/platform cell for commercial use.")
    content_plan_parser.add_argument("--directional-sample-size", type=int, default=30)
    content_plan_parser.add_argument("--segmented-sample-size", type=int, default=300)
    content_plan_parser.add_argument("--retest-day", action="append", type=int, default=[])
    content_plan_parser.add_argument("--out", type=Path, default=REPO_ROOT / "outputs" / "real-validation" / "content-experiments" / "content-experiment-plan.md")
    content_plan_parser.add_argument("--json-out", type=Path, default=REPO_ROOT / "outputs" / "real-validation" / "content-experiments" / "content-experiment-plan.json")

    content_feedback_parser = subparsers.add_parser(
        "content-experiment-feedback",
        help="Classify post-publish observations and learning without claiming causality before retest evidence.",
    )
    content_feedback_parser.add_argument("--project-id", default="seed-001-huohuotu")
    content_feedback_parser.add_argument("--brand", default="火火兔 / Alilo")
    content_feedback_parser.add_argument("--actions-json", type=Path, required=True, help="JSON plan/actions file written by content-experiment-plan or an equivalent action list.")
    content_feedback_parser.add_argument("--observations-json", type=Path, required=True, help="JSON observations from AI retests, crawl/index checks, or manual review.")
    content_feedback_parser.add_argument("--retest-day", type=int, default=7)
    content_feedback_parser.add_argument("--out", type=Path, default=REPO_ROOT / "outputs" / "real-validation" / "content-experiments" / "content-experiment-feedback.md")
    content_feedback_parser.add_argument("--json-out", type=Path, default=REPO_ROOT / "outputs" / "real-validation" / "content-experiments" / "content-experiment-feedback.json")

    connector_import_parser = subparsers.add_parser("connector-import", help="Parse customer export CSV for GSC/Bing/GA4/log/feed connectors.")
    connector_import_parser.add_argument("--connector", required=True, choices=("search_console", "bing_webmaster", "ga4", "server_logs", "product_feed"))
    connector_import_parser.add_argument("--csv", type=Path, required=True)
    connector_import_parser.add_argument("--json-out", type=Path, default=REPO_ROOT / "outputs" / "real-validation" / "connector-import.json")

    runtime_state_parser = subparsers.add_parser("runtime-state", help="Build local SaaS runtime task/schedule state for a project.")
    runtime_state_parser.add_argument("--workspace-id", default="ws_hedgehog_local")
    runtime_state_parser.add_argument("--project-id", default="seed-001-huohuotu")
    runtime_state_parser.add_argument("--action-id", action="append", default=[])
    runtime_state_parser.add_argument("--json-out", type=Path, default=REPO_ROOT / "outputs" / "saas" / "runtime-state.json")

    production_parser = subparsers.add_parser("production-readiness", help="Write production SaaS infrastructure readiness plan.")
    production_parser.add_argument("--json-out", type=Path, default=REPO_ROOT / "templates" / "reports" / "production-saas.json")

    simulation_parser = subparsers.add_parser("simulation-100", help="Run grouped end-to-end simulation rounds with retrospectives.")
    simulation_parser.add_argument("--rounds", type=int, default=100)
    simulation_parser.add_argument("--group-size", type=int, default=5)
    simulation_parser.add_argument("--seed", type=int, default=20260513)
    simulation_parser.add_argument("--out", type=Path, default=REPO_ROOT / "outputs" / "simulation" / "simulation-report.md")
    simulation_parser.add_argument("--json-out", type=Path, default=REPO_ROOT / "outputs" / "simulation" / "simulation-report.json")

    validation_parser = subparsers.add_parser(
        "validation-300",
        help="Run the 300-task engineering validation matrix with benchmarks and open-source comparison.",
    )
    validation_parser.add_argument("--tasks", type=int, default=300)
    validation_parser.add_argument("--group-size", type=int, default=10)
    validation_parser.add_argument("--external-root", type=Path, default=Path("/tmp/geo_external_sources"))
    validation_parser.add_argument("--out", type=Path, default=REPO_ROOT / "outputs" / "validation" / "300-task-report.md")
    validation_parser.add_argument("--json-out", type=Path, default=REPO_ROOT / "outputs" / "validation" / "300-task-report.json")

    stress_parser = subparsers.add_parser(
        "stress-1000",
        help="Run 1000 iterative simulation rounds in 10x100 batches with engineering validation after each batch.",
    )
    stress_parser.add_argument("--rounds", type=int, default=1000)
    stress_parser.add_argument("--batch-rounds", type=int, default=100)
    stress_parser.add_argument("--simulation-group-size", type=int, default=5)
    stress_parser.add_argument("--validation-tasks-per-batch", type=int, default=100)
    stress_parser.add_argument("--validation-group-size", type=int, default=100)
    stress_parser.add_argument("--seed", type=int, default=20260513)
    stress_parser.add_argument("--external-root", type=Path, default=Path("/tmp/geo_external_sources"))
    stress_parser.add_argument("--out", type=Path, default=REPO_ROOT / "outputs" / "stress" / "1000-round-report.md")
    stress_parser.add_argument("--json-out", type=Path, default=REPO_ROOT / "outputs" / "stress" / "1000-round-report.json")

    stress_500_parser = subparsers.add_parser(
        "stress-500",
        help="Run 500 pre-real validation rounds in 10x50 batches before live brand testing.",
    )
    stress_500_parser.add_argument("--rounds", type=int, default=500)
    stress_500_parser.add_argument("--batch-rounds", type=int, default=50)
    stress_500_parser.add_argument("--simulation-group-size", type=int, default=5)
    stress_500_parser.add_argument("--validation-tasks-per-batch", type=int, default=50)
    stress_500_parser.add_argument("--validation-group-size", type=int, default=50)
    stress_500_parser.add_argument("--seed", type=int, default=20260514)
    stress_500_parser.add_argument("--external-root", type=Path, default=Path("/tmp/geo_external_sources"))
    stress_500_parser.add_argument("--out", type=Path, default=REPO_ROOT / "outputs" / "stress" / "500-round-report.md")
    stress_500_parser.add_argument("--json-out", type=Path, default=REPO_ROOT / "outputs" / "stress" / "500-round-report.json")

    real_template_parser = subparsers.add_parser("real-validation-template", help="Write the real brand validation input template.")
    real_template_parser.add_argument("--json-out", type=Path, default=REPO_ROOT / "templates" / "reports" / "real-validation-template.json")

    real_readiness_parser = subparsers.add_parser("real-validation-readiness", help="Assess whether a real brand payload is ready for Day 0 and execution.")
    real_readiness_parser.add_argument("--input", type=Path, required=True)

    sanitize_parser = subparsers.add_parser("sanitize-secrets", help="Scan a text/JSON/DOCX file and write sanitized customer-safe text plus a local secret manifest.")
    sanitize_parser.add_argument("--input", type=Path, required=True)
    sanitize_parser.add_argument("--out", type=Path, default=REPO_ROOT / "outputs" / "security" / "sanitized.txt")
    sanitize_parser.add_argument("--manifest-out", type=Path, default=REPO_ROOT / "outputs" / "security" / "secret-manifest.json")

    autofill_parser = subparsers.add_parser("intake-autofill", help="Generate intake autofill JSON from a local official-site HTML snapshot.")
    autofill_parser.add_argument("--url", required=True, help="Official-site URL represented by the local HTML snapshot.")
    autofill_parser.add_argument("--html-file", type=Path, required=True, help="Local HTML file to parse; no networking is performed.")

    demo_parser = subparsers.add_parser("run-demo", help="Initialize storage, ingest sample data, and write all artifacts.")
    demo_parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    demo_parser.add_argument("--out-dir", type=Path, default=REPO_ROOT / "outputs" / "demo")
    demo_parser.add_argument("--brand-file", type=Path, default=REPO_ROOT / "examples" / "sample-brand.yaml")

    saas_demo_parser = subparsers.add_parser("saas-demo", help="Seed a local multi-tenant SaaS repository demo.")
    saas_demo_parser.add_argument("--db", type=Path, default=DEFAULT_SAAS_DB)

    serve_saas_parser = subparsers.add_parser("serve-saas", help=f"Run the local {product_display_name()} HTTP console.")
    serve_saas_parser.add_argument("--host", default="127.0.0.1")
    serve_saas_parser.add_argument("--port", type=int, default=8080)
    serve_saas_parser.add_argument("--db", type=Path, default=DEFAULT_SAAS_DB)

    report_parser = subparsers.add_parser("report", help="Generate Markdown and JSON report artifacts.")
    report_parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    report_parser.add_argument("--input", type=Path, help="Read a JSON export, sampling record, directory, or SQLite DB.")
    report_parser.add_argument("--out", type=Path, default=REPO_ROOT / "outputs" / "geo-report.md")
    report_parser.add_argument("--json-out", type=Path, default=REPO_ROOT / "outputs" / "geo-report.json")

    dashboard_parser = subparsers.add_parser("dashboard", help="Generate a single-file HTML dashboard.")
    dashboard_parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    dashboard_parser.add_argument("--input", type=Path, help="Read a JSON export, sampling record, directory, or SQLite DB.")
    dashboard_parser.add_argument("--out", type=Path, default=REPO_ROOT / "outputs" / "geo-dashboard.html")

    surface_parser = subparsers.add_parser("build-surface", help="Build and store AI-native surface assets.")
    surface_parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    surface_parser.add_argument("--brand-file", type=Path, default=REPO_ROOT / "examples" / "sample-brand.yaml")
    surface_parser.add_argument("--out-dir", type=Path, default=REPO_ROOT / "outputs" / "surface")

    retest_parser = subparsers.add_parser("record-retest", help="Record a baseline-vs-retest experiment.")
    retest_parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    retest_parser.add_argument("--metric", default="recommendation_share")
    retest_parser.add_argument("--retest-value", type=float, required=True)
    retest_parser.add_argument("--holdout-delta", type=float, default=0.0)

    gov_parser = subparsers.add_parser("governance-check", help="Run the product governance harness.")
    gov_parser.add_argument("--registry", type=Path, default=REPO_ROOT / "governance" / "registry.json")
    gov_parser.add_argument("--json", action="store_true", help="Print machine-readable JSON output.")
    gov_parser.add_argument("--enforce-implemented", action="store_true")

    args = parser.parse_args(argv)

    if args.command == "init-db":
        init_db(args.db, args.project_name)
        print(f"Initialized GEO storage: {args.db}")
        return 0
    if args.command == "ingest-sample":
        init_db(args.db, "GEO Demo Project")
        summary = ingest_sample(args.db, args.brand_file)
        print(f"Ingested sample brand {summary['brand']['name']} with {summary['run_count']} sampling run(s).")
        return 0
    if args.command == "intake-template":
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(generate_customer_one_pager(), encoding="utf-8")
        args.json_out.write_text(generate_intake_json_schema_text(), encoding="utf-8")
        print(f"Wrote {args.out}")
        print(f"Wrote {args.json_out}")
        return 0
    if args.command == "project-sop":
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(generate_customer_project_sop_markdown(), encoding="utf-8")
        args.json_out.write_text(generate_customer_project_sop_json(), encoding="utf-8")
        print(f"Wrote {args.out}")
        print(f"Wrote {args.json_out}")
        return 0
    if args.command == "intelligence-requirements":
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(generate_operator_requirements_markdown(), encoding="utf-8")
        args.json_out.write_text(generate_operator_requirements_json(), encoding="utf-8")
        print(f"Wrote {args.out}")
        print(f"Wrote {args.json_out}")
        if args.provided:
            provided = json.loads(args.provided.read_text(encoding="utf-8"))
            readiness = assess_intelligence_readiness(provided)
            print(json.dumps(readiness.to_dict(), ensure_ascii=False, indent=2, sort_keys=True))
        return 0
    if args.command == "free-data-sources":
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(generate_free_public_data_sources_markdown(), encoding="utf-8")
        args.json_out.write_text(generate_free_public_data_sources_json(), encoding="utf-8")
        print(f"Wrote {args.out}")
        print(f"Wrote {args.json_out}")
        return 0
    if args.command == "customer-connectors":
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(generate_customer_connector_markdown(), encoding="utf-8")
        args.json_out.write_text(generate_customer_connector_json(), encoding="utf-8")
        print(f"Wrote {args.out}")
        print(f"Wrote {args.json_out}")
        return 0
    if args.command == "ai-entry-requirements":
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(generate_ai_entry_access_markdown(), encoding="utf-8")
        args.json_out.write_text(generate_ai_entry_access_json(), encoding="utf-8")
        print(f"Wrote {args.out}")
        print(f"Wrote {args.json_out}")
        return 0
    if args.command == "research-collect":
        payload = run_research_collect(args)
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")
        print(f"Wrote {args.out}")
        print(json.dumps(payload["summary"], ensure_ascii=False, indent=2, sort_keys=True))
        return 0 if payload["status"] in {"completed", "partial"} else 1
    if args.command == "auto-repair":
        payload = run_auto_repair(args)
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")
        print(f"Wrote {args.out}")
        print(json.dumps(payload["summary"], ensure_ascii=False, indent=2, sort_keys=True))
        return 0 if payload["status"] in {"completed", "partial"} else 1
    if args.command == "evaluation-framework":
        json_path, markdown_path = write_evaluation_framework(json_out=args.json_out, markdown_out=args.out)
        print(f"Wrote {markdown_path}")
        print(f"Wrote {json_path}")
        return 0
    if args.command == "real-execution-pack":
        pack = build_domestic_real_execution_pack(
            project_id=args.project_id,
            brand=args.brand,
            core_product=args.core_product,
            competitors=tuple(args.competitor),
        )
        json_path, markdown_path = write_real_execution_pack(pack, json_out=args.json_out, markdown_out=args.out)
        print(f"Wrote {markdown_path}")
        print(f"Wrote {json_path}")
        print(json.dumps({"domestic_platform_count": len(pack.domestic_platforms), "sampling_cell_count": pack.sampling_cell_count}, ensure_ascii=False, indent=2, sort_keys=True))
        return 0
    if args.command == "day0-sampling-tasks":
        pack = build_domestic_real_execution_pack(
            project_id=args.project_id,
            brand=args.brand,
            core_product=args.core_product,
            competitors=tuple(args.competitor),
        )
        csv_path, markdown_path, tasks = write_day0_sampling_tasks(
            pack,
            csv_out=args.csv_out,
            markdown_out=args.out,
            queries_per_platform=args.queries_per_platform,
            rounds_per_query=args.rounds_per_query,
        )
        print(f"Wrote {markdown_path}")
        print(f"Wrote {csv_path}")
        print(json.dumps({"task_count": len(tasks), "platform_count": len(pack.domestic_platforms)}, ensure_ascii=False, indent=2, sort_keys=True))
        return 0
    if args.command == "record-capture":
        capture = build_capture_record_from_args(args)
        path = write_capture_record(capture, args.out)
        print(f"Wrote {path}")
        print(json.dumps({"task_id": capture.task_id, "platform": capture.platform, "capture_mode": capture.capture_mode}, ensure_ascii=False, indent=2, sort_keys=True))
        return 0
    if args.command == "real-project-run":
        report = run_real_project(args)
        json_path, markdown_path, artifacts = write_real_project_report(
            report,
            json_out=args.json_out,
            markdown_out=args.out,
            artifact_dir=args.artifact_dir,
        )
        print(f"Wrote {markdown_path}")
        print(f"Wrote {json_path}")
        print(json.dumps({"status": report.status, "capture_count": report.capture_count, "scored_count": report.scored_count, "artifact_count": len(artifacts)}, ensure_ascii=False, indent=2, sort_keys=True))
        return 0 if report.status in {"ready_for_repair", "sampled_no_deterministic_action", "needs_sampling"} else 1
    if args.command == "live-boost-pack":
        real_run = json.loads(args.real_run_json.read_text(encoding="utf-8")) if args.real_run_json.exists() else None
        package = build_huohuotu_live_boost_package(project_id=args.project_id, updated_at=args.updated_at, real_project_report=real_run)
        written = write_live_boost_package(package, args.out_dir)
        print(f"Wrote {args.out_dir}")
        print(json.dumps({"status": package.status, "asset_count": len(package.assets), "written_count": len(written)}, ensure_ascii=False, indent=2, sort_keys=True))
        return 0
    if args.command == "blackbox-probe-plan":
        platforms = tuple(args.platform) if args.platform else ("doubao", "yuanbao", "deepseek", "kimi")
        tasks = build_blackbox_probe_tasks(
            project_id=args.project_id,
            platforms=platforms,
            independent_sessions_per_platform=args.sessions_per_platform,
        )
        csv_path, markdown_path = write_blackbox_probe_tasks(tasks, csv_out=args.csv_out, markdown_out=args.out)
        print(f"Wrote {markdown_path}")
        print(f"Wrote {csv_path}")
        print(json.dumps({"platform_count": len(platforms), "session_count": len(platforms) * args.sessions_per_platform, "task_count": len(tasks)}, ensure_ascii=False, indent=2, sort_keys=True))
        return 0
    if args.command == "same-query-probe-plan":
        platforms = tuple(args.platform) if args.platform else ("doubao", "yuanbao", "deepseek", "kimi")
        tasks = build_same_query_probe_tasks(
            project_id=args.project_id,
            platforms=platforms,
            query_text=args.query_text,
            repeats_per_platform=args.repeats_per_platform,
            probe_family=args.probe_family,
            question_type=args.question_type,
            variable_under_test=args.variable_under_test,
            session_offset=args.session_offset,
        )
        csv_path, markdown_path = write_blackbox_probe_tasks(tasks, csv_out=args.csv_out, markdown_out=args.out)
        print(f"Wrote {markdown_path}")
        print(f"Wrote {csv_path}")
        print(
            json.dumps(
                {
                    "platform_count": len(platforms),
                    "session_count": len(platforms) * args.repeats_per_platform,
                    "task_count": len(tasks),
                    "query_text": args.query_text,
                },
                ensure_ascii=False,
                indent=2,
                sort_keys=True,
            )
        )
        return 0
    if args.command == "mechanism-discovery-plan":
        platforms = tuple(args.platform) if args.platform else ("doubao", "yuanbao", "kimi", "deepseek")
        variance_payload = (
            json.loads(args.current_variance_json.read_text(encoding="utf-8"))
            if args.current_variance_json and args.current_variance_json.exists()
            else {}
        )
        plan = build_mechanism_discovery_plan(
            project_id=args.project_id,
            brand=args.brand,
            platforms=platforms,
            scale_factor=args.scale_factor,
            pilot_samples_per_platform_query=args.pilot_samples_per_platform_query,
            simulated_brand_count=args.simulated_brand_count,
            first_wave_query_count=args.first_wave_query_count,
            current_variance_payload=variance_payload,
        )
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(render_mechanism_discovery_markdown(plan), encoding="utf-8")
        args.json_out.write_text(render_mechanism_discovery_json(plan) + "\n", encoding="utf-8")
        write_query_blueprint_csv(plan, args.query_csv_out)
        print(f"Wrote {args.out}")
        print(f"Wrote {args.json_out}")
        print(f"Wrote {args.query_csv_out}")
        print(
            json.dumps(
                {
                    "status": plan.status,
                    "platform_count": len(plan.platforms),
                    "query_blueprint_count": len(plan.query_blueprints),
                    "first_wave_main_samples": plan.waves[0].estimated_main_samples if plan.waves else 0,
                    "first_wave_turns": plan.waves[0].estimated_turns if plan.waves else 0,
                    "strategy_required_n": plan.sample_policy.required_n_strategy_at_50_rate,
                },
                ensure_ascii=False,
                indent=2,
                sort_keys=True,
            )
        )
        return 0
    if args.command == "mechanism-task-queue":
        platforms = tuple(args.platform) if args.platform else ("doubao", "yuanbao", "kimi", "deepseek")
        plan = build_mechanism_discovery_plan(
            project_id=args.project_id,
            brand=args.brand,
            platforms=platforms,
            scale_factor=args.scale_factor,
            pilot_samples_per_platform_query=args.pilot_samples_per_platform_query,
            simulated_brand_count=args.simulated_brand_count,
            first_wave_query_count=args.first_wave_query_count,
        )
        tasks = build_mechanism_wave_tasks(
            plan,
            wave_id=args.wave_id,
            prompt_context={
                "category": args.category,
                "persona": args.persona,
                "competitors": args.competitors,
            },
            max_main_samples=args.max_main_samples,
        )
        csv_path, markdown_path = write_blackbox_probe_tasks(tasks, csv_out=args.csv_out, markdown_out=args.out)
        main_count = sum(1 for item in tasks if item.turn_kind == "main_probe")
        print(f"Wrote {markdown_path}")
        print(f"Wrote {csv_path}")
        print(
            json.dumps(
                {
                    "wave_id": args.wave_id,
                    "platform_count": len(platforms),
                    "main_sample_count": main_count,
                    "task_count": len(tasks),
                    "limited": args.max_main_samples is not None,
                },
                ensure_ascii=False,
                indent=2,
                sort_keys=True,
            )
        )
        return 0
    if args.command == "platform-adoption-function":
        blackbox_payload = json.loads(args.blackbox_json.read_text(encoding="utf-8")) if args.blackbox_json.exists() else {}
        disclosure_payload = (
            json.loads(args.source_disclosure_json.read_text(encoding="utf-8"))
            if args.source_disclosure_json and args.source_disclosure_json.exists()
            else {}
        )
        report = build_platform_adoption_function_report(
            blackbox_payload,
            disclosure_payload,
            query_scope=args.query_scope,
            required_samples=args.required_samples,
        )
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(render_platform_adoption_function_markdown(report), encoding="utf-8")
        args.json_out.write_text(render_platform_adoption_function_json(report) + "\n", encoding="utf-8")
        print(f"Wrote {args.out}")
        print(f"Wrote {args.json_out}")
        print(
            json.dumps(
                {
                    "status": report.status,
                    "candidate_count": len(report.candidates),
                    "ready_count": sum(1 for item in report.candidates if item.status == "candidate_ready"),
                },
                ensure_ascii=False,
                indent=2,
                sort_keys=True,
            )
        )
        return 0
    if args.command == "platform-function-v1-report":
        same_query_payload = json.loads(args.same_query_json.read_text(encoding="utf-8")) if args.same_query_json.exists() else {}
        disclosure_payload = (
            json.loads(args.source_disclosure_json.read_text(encoding="utf-8"))
            if args.source_disclosure_json and args.source_disclosure_json.exists()
            else {}
        )
        citation_payload = (
            json.loads(args.citation_trace_json.read_text(encoding="utf-8"))
            if args.citation_trace_json and args.citation_trace_json.exists()
            else {}
        )
        report = build_platform_function_v1_report(
            same_query_payload,
            disclosure_payload,
            citation_payload,
            query_scope=args.query_scope,
        )
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(render_platform_function_v1_markdown(report), encoding="utf-8")
        args.json_out.write_text(render_platform_function_v1_json(report) + "\n", encoding="utf-8")
        print(f"Wrote {args.out}")
        print(f"Wrote {args.json_out}")
        print(
            json.dumps(
                {
                    "sample_count": report.sample_count,
                    "platforms": [item.platform for item in report.platform_profiles],
                },
                ensure_ascii=False,
                indent=2,
                sort_keys=True,
            )
        )
        return 0
    if args.command == "action-experiment-loop":
        citation_payload = (
            json.loads(args.citation_trace_json.read_text(encoding="utf-8"))
            if args.citation_trace_json.exists()
            else {}
        )
        adoption_payload = (
            json.loads(args.platform_adoption_json.read_text(encoding="utf-8"))
            if args.platform_adoption_json.exists()
            else {}
        )
        publish_rows = load_publish_queue_csv(args.publish_queue) if args.publish_queue and args.publish_queue.exists() else ()
        account_pool_payload = (
            json.loads(args.account_pool.read_text(encoding="utf-8"))
            if args.account_pool and args.account_pool.exists()
            else {}
        )
        report = build_action_experiment_loop(
            project_id=args.project_id,
            brand=args.brand,
            query_scope=args.query_scope,
            citation_trace_payload=citation_payload,
            platform_adoption_payload=adoption_payload,
            publish_queue_rows=publish_rows,
            account_pool_payload=account_pool_payload,
            owned_domains=tuple(args.owned_domain),
            competitor_domains=tuple(args.competitor_domain),
        )
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(render_action_experiment_loop_markdown(report), encoding="utf-8")
        args.json_out.write_text(render_action_experiment_loop_json(report) + "\n", encoding="utf-8")
        write_action_queue_csv(report, args.csv_out)
        print(f"Wrote {args.out}")
        print(f"Wrote {args.json_out}")
        print(f"Wrote {args.csv_out}")
        print(
            json.dumps(
                {
                    "status": report.status,
                    "classified_sources": report.source_summary.classified_count,
                    "action_count": len(report.actions),
                    "account_health_items": len(report.account_health),
                },
                ensure_ascii=False,
                indent=2,
                sort_keys=True,
            )
        )
        return 0
    if args.command == "blackbox-analyze":
        platforms = tuple(args.platform) if args.platform else ("doubao", "yuanbao", "deepseek", "kimi")
        capture_paths: list[Path] = list(args.capture_json)
        if args.capture_dir and args.capture_dir.exists():
            nested_captures = sorted(args.capture_dir.rglob("*.capture.json"))
            capture_paths.extend(nested_captures or sorted(args.capture_dir.glob("*.json")))
        if capture_paths:
            captures = load_capture_records(capture_paths)
            report = analyze_blackbox_capture_records(
                captures,
                project_id=args.project_id,
                brand=args.brand,
                platforms=platforms,
                required_rounds_per_platform=args.required_rounds_per_platform,
            )
        else:
            payload = json.loads(args.real_run_json.read_text(encoding="utf-8")) if args.real_run_json.exists() else {}
            report = analyze_blackbox_probe_report(
                payload,
                project_id=args.project_id,
                brand=args.brand,
                platforms=platforms,
                required_rounds_per_platform=args.required_rounds_per_platform,
            )
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(render_blackbox_probe_markdown(report), encoding="utf-8")
        args.json_out.write_text(render_blackbox_probe_json(report) + "\n", encoding="utf-8")
        print(f"Wrote {args.out}")
        print(f"Wrote {args.json_out}")
        print(json.dumps({"status": report.status, "observed_total_samples": report.observed_total_samples}, ensure_ascii=False, indent=2, sort_keys=True))
        return 0
    if args.command == "intelligence-campaign-plan":
        platforms = tuple(args.platform) if args.platform else ("chatgpt", "doubao", "kimi", "yuanbao", "deepseek", "perplexity", "gemini")
        plan = build_campaign_plan(
            project_id=args.project_id,
            brand=args.brand,
            campaign_id=args.campaign_id,
            round_count=args.rounds,
            conversations_per_round=args.conversations_per_round,
            platforms=platforms,
        )
        json_path, markdown_path = write_campaign_plan(plan, json_out=args.json_out, markdown_out=args.out, csv_out=args.csv_out)
        print(f"Wrote {markdown_path}")
        print(f"Wrote {json_path}")
        print(f"Wrote {args.csv_out}")
        print(
            json.dumps(
                {
                    "round_count": plan.round_count,
                    "conversations_per_round": plan.conversations_per_round,
                    "total_conversations": plan.total_conversations,
                    "total_turns": plan.total_turns,
                    "platform_count": len(plan.platforms),
                },
                ensure_ascii=False,
                indent=2,
                sort_keys=True,
            )
        )
        return 0
    if args.command == "intelligence-campaign-round":
        platforms = tuple(args.platform) if args.platform else ("chatgpt", "doubao", "kimi", "yuanbao", "deepseek", "perplexity", "gemini")
        run = run_campaign_round(
            round_index=args.round_index,
            project_id=args.project_id,
            brand=args.brand,
            campaign_id=args.campaign_id,
            conversations_per_round=args.conversations_per_round,
            platforms=platforms,
            execute_limit=args.execute_limit,
            gpt_cli_command=args.gpt_cli_command or None,
        )
        json_path, markdown_path = write_campaign_round(run, json_out=args.json_out, markdown_out=args.out, csv_out=args.csv_out)
        print(f"Wrote {markdown_path}")
        print(f"Wrote {json_path}")
        print(f"Wrote {args.csv_out}")
        print(json.dumps(run.to_dict()["summary"], ensure_ascii=False, indent=2, sort_keys=True))
        return 0 if run.review.executed_count or args.execute_limit == 0 else 1
    if args.command == "browser-sampling-run":
        config = BrowserExecutionConfig(
            output_dir=args.out_dir,
            user_data_root=args.user_data_root,
            script_path=args.script,
            node_bin=args.node_bin or BrowserExecutionConfig.__dataclass_fields__["node_bin"].default,
            node_modules_dir=args.node_modules_dir or BrowserExecutionConfig.__dataclass_fields__["node_modules_dir"].default,
            headless=args.headless,
            timeout_ms=args.timeout_ms,
            input_wait_ms=args.input_wait_ms,
            initial_wait_ms=args.initial_wait_ms,
            wait_after_submit_ms=args.wait_after_submit_ms,
            manual_intervention_wait_ms=args.manual_intervention_wait_ms,
            slow_mo_ms=args.slow_mo_ms,
            browser_channel=args.browser_channel,
        )
        report = run_browser_sampling_from_csv(
            tasks_csv=args.tasks_csv,
            config=config,
            execute_limit=args.execute_limit,
            platforms=tuple(args.platform),
            dry_run=args.dry_run,
        )
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(render_browser_sampling_markdown(report), encoding="utf-8")
        args.json_out.write_text(render_browser_sampling_json(report) + "\n", encoding="utf-8")
        print(f"Wrote {args.out}")
        print(f"Wrote {args.json_out}")
        print(
            json.dumps(
                {
                    "status": report.status,
                    "task_count": report.task_count,
                    "attempted_count": report.attempted_count,
                    "completed_count": report.completed_count,
                    "manual_intervention_count": report.manual_intervention_count,
                },
                ensure_ascii=False,
                indent=2,
                sort_keys=True,
            )
        )
        return 0 if report.status in {"completed", "needs_human_intervention", "queued", "partial"} else 1
    if args.command == "browser-login-prepare":
        config = BrowserExecutionConfig(
            output_dir=args.out_dir,
            user_data_root=args.user_data_root,
            script_path=args.script,
            node_bin=args.node_bin or BrowserExecutionConfig.__dataclass_fields__["node_bin"].default,
            node_modules_dir=args.node_modules_dir or BrowserExecutionConfig.__dataclass_fields__["node_modules_dir"].default,
            headless=False,
            timeout_ms=args.timeout_ms,
            input_wait_ms=args.input_wait_ms,
            initial_wait_ms=args.initial_wait_ms,
            wait_after_submit_ms=args.wait_after_submit_ms,
            manual_intervention_wait_ms=args.manual_intervention_wait_ms,
            slow_mo_ms=args.slow_mo_ms,
            browser_channel=args.browser_channel,
        )
        report = prepare_browser_login(
            platforms=tuple(args.platform) if args.platform else ("doubao", "yuanbao", "kimi", "deepseek"),
            config=config,
            login_wait_ms=args.login_wait_ms,
            dry_run=args.dry_run,
        )
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(render_browser_login_markdown(report), encoding="utf-8")
        args.json_out.write_text(render_browser_sampling_json(report) + "\n", encoding="utf-8")
        print(f"Wrote {args.out}")
        print(f"Wrote {args.json_out}")
        print(
            json.dumps(
                {
                    "status": report.status,
                    "platforms": report.task_count,
                    "attempted_count": report.attempted_count,
                    "completed_count": report.completed_count,
                    "manual_intervention_count": report.manual_intervention_count,
                },
                ensure_ascii=False,
                indent=2,
                sort_keys=True,
            )
        )
        return 0 if report.status in {"completed", "needs_human_intervention", "queued", "partial"} else 1
    if args.command == "browser-account-pool-template":
        platforms = tuple(args.platform) if args.platform else ("doubao", "yuanbao", "kimi", "deepseek")
        payload = write_account_pool_template(
            args.out,
            platforms=platforms,
            accounts_per_platform=args.accounts_per_platform,
            user_data_root=args.user_data_root,
        )
        print(f"Wrote {args.out}")
        print(json.dumps({"account_count": len(payload.get("accounts", ())), "platforms": list(platforms)}, ensure_ascii=False, indent=2, sort_keys=True))
        return 0
    if args.command == "browser-account-login-prepare":
        config = BrowserExecutionConfig(
            output_dir=args.out_dir,
            user_data_root=args.user_data_root,
            script_path=args.script,
            node_bin=args.node_bin or BrowserExecutionConfig.__dataclass_fields__["node_bin"].default,
            node_modules_dir=args.node_modules_dir or BrowserExecutionConfig.__dataclass_fields__["node_modules_dir"].default,
            headless=False,
            timeout_ms=args.timeout_ms,
            input_wait_ms=args.input_wait_ms,
            initial_wait_ms=args.initial_wait_ms,
            wait_after_submit_ms=args.wait_after_submit_ms,
            manual_intervention_wait_ms=args.manual_intervention_wait_ms,
            slow_mo_ms=args.slow_mo_ms,
            browser_channel=args.browser_channel,
        )
        report = prepare_login_with_account_pool(
            account_pool_json=args.account_pool,
            config=config,
            platforms=tuple(args.platform),
            login_wait_ms=args.login_wait_ms,
            dry_run=args.dry_run,
            account_login_secrets=_load_json_file(args.account_login_secrets) if args.account_login_secrets else {},
        )
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(render_account_pool_run_markdown(report), encoding="utf-8")
        args.json_out.write_text(render_account_pool_run_json(report) + "\n", encoding="utf-8")
        print(f"Wrote {args.out}")
        print(f"Wrote {args.json_out}")
        print(
            json.dumps(
                {
                    "status": report.status,
                    "account_count": report.account_count,
                    "attempted_count": report.attempted_count,
                    "completed_count": report.completed_count,
                    "manual_intervention_count": report.manual_intervention_count,
                },
                ensure_ascii=False,
                indent=2,
                sort_keys=True,
            )
        )
        return 0 if report.status in {"completed", "needs_human_intervention", "queued", "partial", "partial_missing_accounts"} else 1
    if args.command == "browser-account-sampling-run":
        config = BrowserExecutionConfig(
            output_dir=args.out_dir,
            user_data_root=args.user_data_root,
            script_path=args.script,
            node_bin=args.node_bin or BrowserExecutionConfig.__dataclass_fields__["node_bin"].default,
            node_modules_dir=args.node_modules_dir or BrowserExecutionConfig.__dataclass_fields__["node_modules_dir"].default,
            headless=args.headless,
            timeout_ms=args.timeout_ms,
            input_wait_ms=args.input_wait_ms,
            initial_wait_ms=args.initial_wait_ms,
            wait_after_submit_ms=args.wait_after_submit_ms,
            manual_intervention_wait_ms=args.manual_intervention_wait_ms,
            slow_mo_ms=args.slow_mo_ms,
            browser_channel=args.browser_channel,
        )
        report = run_browser_sampling_with_account_pool(
            tasks_csv=args.tasks_csv,
            account_pool_json=args.account_pool,
            config=config,
            execute_limit=args.execute_limit,
            platforms=tuple(args.platform),
            max_workers=args.max_workers,
            dry_run=args.dry_run,
        )
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(render_account_pool_run_markdown(report), encoding="utf-8")
        args.json_out.write_text(render_account_pool_run_json(report) + "\n", encoding="utf-8")
        print(f"Wrote {args.out}")
        print(f"Wrote {args.json_out}")
        print(
            json.dumps(
                {
                    "status": report.status,
                    "task_count": report.task_count,
                    "account_count": report.account_count,
                    "attempted_count": report.attempted_count,
                    "completed_count": report.completed_count,
                    "missing_account_platforms": report.missing_account_platforms,
                },
                ensure_ascii=False,
                indent=2,
                sort_keys=True,
            )
        )
        return 0 if report.status in {"completed", "needs_human_intervention", "queued", "partial", "partial_missing_accounts"} else 1
    if args.command == "browser-account-conversation-run":
        config = BrowserExecutionConfig(
            output_dir=args.out_dir,
            user_data_root=args.user_data_root,
            script_path=args.script,
            node_bin=args.node_bin or BrowserExecutionConfig.__dataclass_fields__["node_bin"].default,
            node_modules_dir=args.node_modules_dir or BrowserExecutionConfig.__dataclass_fields__["node_modules_dir"].default,
            headless=args.headless,
            timeout_ms=args.timeout_ms,
            input_wait_ms=args.input_wait_ms,
            initial_wait_ms=args.initial_wait_ms,
            wait_after_submit_ms=args.wait_after_submit_ms,
            manual_intervention_wait_ms=args.manual_intervention_wait_ms,
            slow_mo_ms=args.slow_mo_ms,
            browser_channel=args.browser_channel,
        )
        report = run_browser_conversations_with_account_pool(
            tasks_csv=args.tasks_csv,
            account_pool_json=args.account_pool,
            config=config,
            execute_limit=args.execute_limit,
            platforms=tuple(args.platform),
            max_workers=args.max_workers,
            dry_run=args.dry_run,
        )
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(render_account_pool_run_markdown(report), encoding="utf-8")
        args.json_out.write_text(render_account_pool_run_json(report) + "\n", encoding="utf-8")
        print(f"Wrote {args.out}")
        print(f"Wrote {args.json_out}")
        if report.manual_intervention_count:
            verification_out = args.human_verification_out or args.json_out.with_name(
                f"{args.json_out.stem}.human-verification.md"
            )
            verification_json_out = args.human_verification_json_out or args.json_out.with_name(
                f"{args.json_out.stem}.human-verification.json"
            )
            verification_pool_out = args.verification_account_pool_out or args.json_out.with_name(
                f"{args.json_out.stem}.verification-account-pool.json"
            )
            worklist = write_human_verification_worklist(
                account_pool_json=args.account_pool,
                run_json_paths=(args.json_out,),
                account_pool_out=verification_pool_out,
            )
            verification_out.parent.mkdir(parents=True, exist_ok=True)
            verification_json_out.parent.mkdir(parents=True, exist_ok=True)
            verification_out.write_text(render_human_verification_worklist_markdown(worklist), encoding="utf-8")
            verification_json_out.write_text(render_human_verification_worklist_json(worklist) + "\n", encoding="utf-8")
            print(f"Wrote {verification_out}")
            print(f"Wrote {verification_json_out}")
            print(f"Wrote {verification_pool_out}")
        print(
            json.dumps(
                {
                    "status": report.status,
                    "conversation_count": report.task_count,
                    "turn_attempted_count": report.attempted_count,
                    "turn_completed_count": report.completed_count,
                    "account_count": report.account_count,
                    "missing_account_platforms": report.missing_account_platforms,
                    "manual_intervention_count": report.manual_intervention_count,
                },
                ensure_ascii=False,
                indent=2,
                sort_keys=True,
            )
        )
        return 0 if report.status in {"completed", "needs_human_intervention", "queued", "partial", "partial_missing_accounts"} else 1
    if args.command == "citation-trace-lab":
        capture_paths: list[Path] = list(args.capture_json)
        if args.capture_dir and args.capture_dir.exists():
            nested_captures = sorted(args.capture_dir.rglob("*.capture.json"))
            capture_paths.extend(nested_captures or sorted(args.capture_dir.glob("*.json")))
        captures = load_capture_records(capture_paths)
        candidate_sources = load_candidate_source_snapshots(args.candidate_source_json)
        report = build_citation_trace_lab(
            captures,
            candidate_sources=candidate_sources,
            brand_domains=set(args.brand_domain),
            competitor_domains=set(args.competitor_domain),
        )
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(render_citation_trace_lab_markdown(report), encoding="utf-8")
        args.json_out.write_text(render_citation_trace_lab_json(report) + "\n", encoding="utf-8")
        print(f"Wrote {args.out}")
        print(f"Wrote {args.json_out}")
        print(
            json.dumps(
                {
                    "trace_count": report.trace_count,
                    "platform_weight_eligible_count": report.platform_weight_eligible_count,
                    "trace_type_counts": report.trace_type_counts,
                },
                ensure_ascii=False,
                indent=2,
                sort_keys=True,
            )
        )
        return 0
    if args.command == "source-disclosure-lab":
        capture_paths: list[Path] = list(args.capture_json)
        if args.capture_dir and args.capture_dir.exists():
            nested_captures = sorted(args.capture_dir.rglob("*.capture.json"))
            capture_paths.extend(nested_captures or sorted(args.capture_dir.glob("*.json")))
        captures = load_capture_records(capture_paths)
        report = build_source_disclosure_report(captures)
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(render_source_disclosure_markdown(report), encoding="utf-8")
        args.json_out.write_text(render_source_disclosure_json(report) + "\n", encoding="utf-8")
        print(f"Wrote {args.out}")
        print(f"Wrote {args.json_out}")
        print(
            json.dumps(
                {
                    "sample_count": report.sample_count,
                    "platforms": [item["platform"] for item in report.platform_summaries],
                },
                ensure_ascii=False,
                indent=2,
                sort_keys=True,
            )
        )
        return 0
    if args.command == "sample-variance-report":
        capture_paths = list(args.capture_json)
        if args.capture_dir and args.capture_dir.exists():
            capture_paths.extend(sorted(args.capture_dir.rglob("*.capture.json")))
        captures = load_capture_records(capture_paths)
        report = build_sample_variance_report(
            captures,
            brand_aliases=tuple(args.brand_alias) if args.brand_alias else ("火火兔", "Alilo"),
            competitors=tuple(args.competitor) if args.competitor else ("牛听听", "学而思智能", "斑马", "洪恩 ihuman", "贝恩施"),
            minimum_samples=args.minimum_samples,
        )
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(render_sample_variance_markdown(report), encoding="utf-8")
        args.json_out.write_text(render_sample_variance_json(report) + "\n", encoding="utf-8")
        print(f"Wrote {args.out}")
        print(f"Wrote {args.json_out}")
        print(json.dumps({"sample_count": report.sample_count, "cell_count": len(report.cells)}, ensure_ascii=False, indent=2, sort_keys=True))
        return 0
    if args.command == "same-query-distribution-report":
        capture_paths = list(args.capture_json)
        if args.capture_dir and args.capture_dir.exists():
            capture_paths.extend(sorted(args.capture_dir.rglob("*.capture.json")))
        captures = load_capture_records(capture_paths)
        report = build_same_query_distribution_report(
            captures,
            brand_aliases=tuple(args.brand_alias) if args.brand_alias else ("火火兔", "Alilo"),
            competitors=tuple(args.competitor) if args.competitor else ("牛听听", "学而思智能", "斑马", "洪恩 ihuman", "贝恩施"),
            minimum_samples=args.minimum_samples,
            strong_samples=args.strong_samples,
            query_texts=tuple(args.query_text),
        )
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(render_same_query_distribution_markdown(report), encoding="utf-8")
        args.json_out.write_text(render_same_query_distribution_json(report) + "\n", encoding="utf-8")
        print(f"Wrote {args.out}")
        print(f"Wrote {args.json_out}")
        print(json.dumps({"sample_count": report.sample_count, "cell_count": report.cell_count}, ensure_ascii=False, indent=2, sort_keys=True))
        return 0
    if args.command == "platform-function-24k-tasks":
        platforms = tuple(args.platform) if args.platform else ("doubao", "yuanbao", "kimi", "deepseek")
        rows = build_platform_function_task_rows(
            project_id=args.project_id,
            platforms=platforms,
            repeats_per_cell=args.repeats_per_cell,
            round_count=args.round_count,
            seed=args.seed,
            account_count_per_platform=args.account_count_per_platform,
        )
        paths = write_platform_function_experiment_files(
            rows,
            out_dir=args.out_dir,
            seed=args.seed,
            project_id=args.project_id,
        )
        summary = summarize_platform_function_tasks(rows, seed=args.seed, project_id=args.project_id)
        print(f"Wrote {args.out_dir}")
        print(
            json.dumps(
                {
                    "schema_version": summary.schema_version,
                    "main_sample_count": summary.main_sample_count,
                    "task_row_count": summary.task_row_count,
                    "round_count": summary.round_count,
                    "all_tasks_csv": str(paths["all_tasks_csv"]),
                    "summary_json": str(paths["summary_json"]),
                },
                ensure_ascii=False,
                indent=2,
                sort_keys=True,
            )
        )
        return 0
    if args.command == "platform-function-stratified-tranche":
        rows = load_platform_function_task_csv(args.tasks_csv)
        completed = completed_task_ids_from_capture_dir(args.completed_capture_dir)
        active_accounts = _active_account_ids_by_platform(args.account_pool)
        plan = write_stratified_tranche_csv(
            rows,
            out=args.out,
            report_json=args.json_out,
            completed_task_ids=completed,
            platforms=tuple(args.platform),
            round_id=args.round_id,
            per_platform_limit=args.per_platform_limit,
            available_account_ids_by_platform=active_accounts,
        )
        print(f"Wrote {args.out}")
        print(f"Wrote {args.json_out}")
        print(
            json.dumps(
                {
                    "schema_version": plan.schema_version,
                    "selected_count": plan.selected_count,
                    "completed_count": plan.completed_count,
                    "selected_by_platform": plan.selected_by_platform,
                    "selected_by_brand": plan.selected_by_brand,
                    "selected_by_question_class": plan.selected_by_question_class,
                },
                ensure_ascii=False,
                indent=2,
                sort_keys=True,
            )
        )
        return 0
    if args.command == "platform-function-cell-deepening-tranche":
        rows = load_platform_function_task_csv(args.tasks_csv)
        completed = completed_task_ids_from_capture_dir(args.completed_capture_dir)
        active_accounts = _active_account_ids_by_platform(args.account_pool)
        plan = write_cell_deepening_tranche_csv(
            rows,
            out=args.out,
            report_json=args.json_out,
            completed_task_ids=completed,
            platforms=tuple(args.platform),
            brand_ids=tuple(args.brand_id),
            question_classes=tuple(args.question_class),
            variant_indexes=tuple(args.variant_index),
            target_per_cell=args.target_per_cell,
            max_total=args.max_total,
            available_account_ids_by_platform=active_accounts,
        )
        print(f"Wrote {args.out}")
        print(f"Wrote {args.json_out}")
        print(
            json.dumps(
                {
                    "schema_version": plan.schema_version,
                    "selected_count": plan.selected_count,
                    "completed_count": plan.completed_count,
                    "target_per_cell": plan.target_per_cell,
                    "selected_by_platform": plan.selected_by_platform,
                    "selected_by_brand": plan.selected_by_brand,
                    "selected_by_question_class": plan.selected_by_question_class,
                    "selected_cell_count": len(plan.selected_cells),
                },
                ensure_ascii=False,
                indent=2,
                sort_keys=True,
            )
        )
        return 0
    if args.command == "platform-function-valid-captures":
        index = write_valid_capture_index(
            run_json_paths=tuple(args.run_json),
            capture_dir=args.capture_dir,
            out_dir=args.out_dir,
            manifest_json=args.json_out,
        )
        print(f"Wrote {args.out_dir}")
        print(f"Wrote {args.json_out}")
        print(
            json.dumps(
                {
                    "schema_version": index.schema_version,
                    "completed_task_count": index.completed_task_count,
                    "linked_capture_count": index.linked_capture_count,
                    "duplicate_completed_capture_count": index.duplicate_completed_capture_count,
                    "failed_current_task_count": index.failed_current_task_count,
                },
                ensure_ascii=False,
                indent=2,
                sort_keys=True,
            )
        )
        return 0
    if args.command == "platform-function-phase-one-gate":
        rows = load_platform_function_task_csv(args.tasks_csv)
        completed = completed_task_ids_from_capture_dir(args.completed_capture_dir)
        report = assess_platform_function_phase_one_gate(
            rows,
            completed_task_ids=completed,
            min_samples_per_cell=args.min_samples_per_cell,
            required_platforms=tuple(args.platform) if args.platform else ("doubao", "yuanbao", "kimi", "deepseek"),
        )
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(render_phase_one_gate_markdown(report), encoding="utf-8")
        args.json_out.write_text(json.dumps(report.to_dict(), ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(f"Wrote {args.out}")
        print(f"Wrote {args.json_out}")
        print(
            json.dumps(
                {
                    "schema_version": report.schema_version,
                    "status": report.status,
                    "completed_total": report.completed_total,
                    "target_total": report.target_total,
                    "missing_by_platform": report.missing_by_platform,
                    "low_sample_cell_count": report.low_sample_cell_count,
                },
                ensure_ascii=False,
                indent=2,
                sort_keys=True,
            )
        )
        return 0 if report.status == "ready_for_phase_two" else 1
    if args.command == "platform-function-phase-two-plan":
        rows = load_platform_function_task_csv(args.tasks_csv)
        completed = completed_task_ids_from_capture_dir(args.completed_capture_dir)
        plan = build_platform_function_phase_two_plan(
            rows,
            completed_task_ids=completed,
            min_samples_per_cell=args.min_samples_per_cell,
            required_platforms=tuple(args.platform) if args.platform else ("doubao", "yuanbao", "kimi", "deepseek"),
            enforce_phase_one_complete=not args.allow_partial,
        )
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(render_phase_two_plan_markdown(plan), encoding="utf-8")
        args.json_out.write_text(json.dumps(plan.to_dict(), ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(f"Wrote {args.out}")
        print(f"Wrote {args.json_out}")
        print(
            json.dumps(
                {
                    "schema_version": plan.schema_version,
                    "status": plan.status,
                    "gate_status": plan.gate_status,
                    "recommended_main_samples": plan.recommended_main_samples,
                    "selected_cell_count": plan.selected_cell_count,
                    "selected_by_platform": plan.selected_by_platform,
                },
                ensure_ascii=False,
                indent=2,
                sort_keys=True,
            )
        )
        return 0 if plan.status in {"ready", "complete_no_phase_two_samples_needed"} else 1
    if args.command == "account-health-ledger":
        report = build_account_health_ledger(args.account_pool, tuple(args.run_json))
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.csv_out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(render_account_health_markdown(report), encoding="utf-8")
        args.json_out.write_text(render_account_health_json(report) + "\n", encoding="utf-8")
        write_account_health_csv(report, args.csv_out)
        print(f"Wrote {args.out}")
        print(f"Wrote {args.json_out}")
        print(f"Wrote {args.csv_out}")
        print(
            json.dumps(
                {
                    "schema_version": report.schema_version,
                    "account_count": report.account_count,
                    "state_counts": report.state_counts,
                },
                ensure_ascii=False,
                indent=2,
                sort_keys=True,
            )
        )
        return 0
    if args.command == "platform-rate-limit-model":
        report = build_platform_rate_limit_report(tuple(args.run_json))
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.csv_out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(render_rate_limit_markdown(report), encoding="utf-8")
        args.json_out.write_text(render_rate_limit_json(report) + "\n", encoding="utf-8")
        write_rate_limit_csv(report, args.csv_out)
        print(f"Wrote {args.out}")
        print(f"Wrote {args.json_out}")
        print(f"Wrote {args.csv_out}")
        print(
            json.dumps(
                {
                    "schema_version": report.schema_version,
                    "issue_count": report.issue_count,
                    "platforms": [item.platform for item in report.platform_profiles],
                },
                ensure_ascii=False,
                indent=2,
                sort_keys=True,
            )
        )
        return 0
    if args.command == "browser-conversation-retry-plan":
        plan = write_conversation_retry_plan(
            tasks_csv=args.tasks_csv,
            run_json=args.run_json,
            capture_dir=args.capture_dir,
            account_pool_json=args.account_pool,
            retry_tasks_csv=args.retry_tasks_csv,
            retry_account_pool_json=args.retry_account_pool,
            extra_excluded_accounts=tuple(args.exclude_account),
        )
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(render_retry_plan_markdown(plan), encoding="utf-8")
        args.json_out.write_text(render_retry_plan_json(plan) + "\n", encoding="utf-8")
        print(f"Wrote {args.out}")
        print(f"Wrote {args.json_out}")
        print(f"Wrote {args.retry_tasks_csv}")
        print(f"Wrote {args.retry_account_pool}")
        print(
            json.dumps(
                {
                    "schema_version": plan.schema_version,
                    "retry_session_count": plan.retry_session_count,
                    "retry_turn_count": plan.retry_turn_count,
                    "cooled_accounts": list(plan.cooled_accounts),
                    "verification_accounts": list(plan.verification_accounts),
                },
                ensure_ascii=False,
                indent=2,
                sort_keys=True,
            )
        )
        return 0
    if args.command == "human-verification-worklist":
        worklist = write_human_verification_worklist(
            account_pool_json=args.account_pool,
            run_json_paths=tuple(args.run_json),
            account_pool_out=args.account_pool_out,
        )
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(render_human_verification_worklist_markdown(worklist), encoding="utf-8")
        args.json_out.write_text(render_human_verification_worklist_json(worklist) + "\n", encoding="utf-8")
        print(f"Wrote {args.out}")
        print(f"Wrote {args.json_out}")
        print(f"Wrote {args.account_pool_out}")
        print(
            json.dumps(
                {
                    "schema_version": worklist.schema_version,
                    "item_count": worklist.item_count,
                    "account_count": worklist.account_count,
                    "accounts": [item.account_id for item in worklist.items],
                },
                ensure_ascii=False,
                indent=2,
                sort_keys=True,
            )
        )
        return 0
    if args.command == "platform-function-phase-two-tasks":
        plan = write_phase_two_same_query_tasks(
            tasks_csv=args.tasks_csv,
            completed_capture_dir=args.completed_capture_dir,
            account_pool_json=args.account_pool,
            main_out=args.out_main,
            allturns_out=args.out_allturns,
            platforms=tuple(args.platform),
            brand_ids=tuple(args.brand_id),
            question_classes=tuple(args.question_class),
            target_per_cell=args.target_per_cell,
            min_completed_per_cell=args.min_completed_per_cell,
            max_total=args.max_total,
        )
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(render_phase_two_task_plan_markdown(plan), encoding="utf-8")
        args.json_out.write_text(render_phase_two_task_plan_json(plan) + "\n", encoding="utf-8")
        print(f"Wrote {args.out_main}")
        print(f"Wrote {args.out_allturns}")
        print(f"Wrote {args.out}")
        print(f"Wrote {args.json_out}")
        print(
            json.dumps(
                {
                    "schema_version": plan.schema_version,
                    "selected_session_count": plan.selected_session_count,
                    "selected_turn_count": plan.selected_turn_count,
                    "selected_by_platform": plan.selected_by_platform,
                    "selected_by_question_class": plan.selected_by_question_class,
                },
                ensure_ascii=False,
                indent=2,
                sort_keys=True,
            )
        )
        return 0
    if args.command == "platform-function-batch-postprocess":
        merge_report = merge_valid_capture_dirs(
            (args.previous_capture_dir, *tuple(args.batch_capture_dir)),
            args.out_capture_dir,
        )
        args.merge_json_out.parent.mkdir(parents=True, exist_ok=True)
        args.merge_json_out.write_text(render_valid_capture_merge_json(merge_report) + "\n", encoding="utf-8")

        rows = load_platform_function_task_csv(args.tasks_csv)
        completed = completed_task_ids_from_capture_dir(args.out_capture_dir)
        gate = assess_platform_function_phase_one_gate(
            rows,
            completed_task_ids=completed,
            min_samples_per_cell=args.min_samples_per_cell,
            required_platforms=tuple(args.platform) if args.platform else ("doubao", "yuanbao", "kimi", "deepseek"),
        )
        args.gate_out.parent.mkdir(parents=True, exist_ok=True)
        args.gate_json_out.parent.mkdir(parents=True, exist_ok=True)
        args.gate_out.write_text(render_phase_one_gate_markdown(gate), encoding="utf-8")
        args.gate_json_out.write_text(json.dumps(gate.to_dict(), ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")

        capture_paths = sorted(args.out_capture_dir.rglob("*.capture.json")) if args.out_capture_dir.exists() else []
        captures = load_capture_records(capture_paths)
        same_query = build_same_query_distribution_report(
            captures,
            brand_aliases=tuple(args.brand_alias)
            or ("火火兔", "Alilo", "普渡", "Pudu", "问止", "Moka"),
            competitors=tuple(args.competitor)
            or ("牛听听", "学而思智能", "斑马", "洪恩 ihuman", "贝恩施"),
            minimum_samples=args.minimum_samples,
            strong_samples=args.strong_samples,
        )
        args.same_query_out.parent.mkdir(parents=True, exist_ok=True)
        args.same_query_json_out.parent.mkdir(parents=True, exist_ok=True)
        args.same_query_out.write_text(render_same_query_distribution_markdown(same_query), encoding="utf-8")
        args.same_query_json_out.write_text(render_same_query_distribution_json(same_query) + "\n", encoding="utf-8")

        source = build_source_disclosure_report(captures)
        args.source_disclosure_out.parent.mkdir(parents=True, exist_ok=True)
        args.source_disclosure_json_out.parent.mkdir(parents=True, exist_ok=True)
        args.source_disclosure_out.write_text(render_source_disclosure_markdown(source), encoding="utf-8")
        args.source_disclosure_json_out.write_text(render_source_disclosure_json(source) + "\n", encoding="utf-8")

        citation = build_citation_trace_lab(captures, brand_domains=tuple(args.brand_domain))
        args.citation_trace_out.parent.mkdir(parents=True, exist_ok=True)
        args.citation_trace_json_out.parent.mkdir(parents=True, exist_ok=True)
        args.citation_trace_out.write_text(render_citation_trace_lab_markdown(citation), encoding="utf-8")
        args.citation_trace_json_out.write_text(render_citation_trace_lab_json(citation) + "\n", encoding="utf-8")

        platform_function = build_platform_function_v1_report(
            json.loads(args.same_query_json_out.read_text(encoding="utf-8")),
            json.loads(args.source_disclosure_json_out.read_text(encoding="utf-8")),
            json.loads(args.citation_trace_json_out.read_text(encoding="utf-8")),
            query_scope=args.query_scope,
        )
        args.platform_function_out.parent.mkdir(parents=True, exist_ok=True)
        args.platform_function_json_out.parent.mkdir(parents=True, exist_ok=True)
        args.platform_function_out.write_text(render_platform_function_v1_markdown(platform_function), encoding="utf-8")
        args.platform_function_json_out.write_text(render_platform_function_v1_json(platform_function) + "\n", encoding="utf-8")
        print(f"Wrote {args.out_capture_dir}")
        print(f"Wrote {args.platform_function_out}")
        print(
            json.dumps(
                {
                    "schema_version": "hedgehog.platform_function_batch_postprocess.v1",
                    "linked_capture_count": merge_report.linked_capture_count,
                    "completed_total": gate.completed_total,
                    "missing_by_platform": gate.missing_by_platform,
                    "same_query_sample_count": same_query.sample_count,
                    "source_disclosure_sample_count": source.sample_count,
                    "citation_trace_count": citation.trace_count,
                    "platform_function_sample_count": platform_function.sample_count,
                },
                ensure_ascii=False,
                indent=2,
                sort_keys=True,
            )
        )
        return 0
    if args.command == "publish-experiment-design":
        rows = load_publish_queue_csv(args.publish_queue) if args.publish_queue.exists() else ()
        design = build_publish_experiment_design(rows, batch_size=args.batch_size, start_day=args.start_day)
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(render_publish_experiment_markdown(design), encoding="utf-8")
        args.json_out.write_text(render_publish_experiment_json(design) + "\n", encoding="utf-8")
        print(f"Wrote {args.out}")
        print(f"Wrote {args.json_out}")
        print(json.dumps({"status": design.status, "action_count": design.action_count, "batch_count": design.batch_count}, ensure_ascii=False, indent=2, sort_keys=True))
        return 0
    if args.command == "hedgehog-v3-plan":
        plan = build_hedgehog_v3_plan()
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(render_hedgehog_v3_markdown(plan), encoding="utf-8")
        args.json_out.write_text(render_hedgehog_v3_json(plan) + "\n", encoding="utf-8")
        print(f"Wrote {args.out}")
        print(f"Wrote {args.json_out}")
        print(json.dumps({"status": plan.status, "stage_count": len(plan.stages), "weight_sum": round(sum(item.weight for item in plan.stages), 4)}, ensure_ascii=False, indent=2, sort_keys=True))
        return 0 if plan.status == "ready" else 1
    if args.command == "search-candidate-lab":
        rows = load_search_candidate_csv(args.candidate_csv)
        candidates = search_candidates_from_rows(
            rows,
            owned_domains=tuple(args.owned_domain),
            competitor_domains=tuple(args.competitor_domain),
        )
        report = build_search_candidate_lab(candidates, ai_visible_urls=tuple(args.ai_visible_url))
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(render_search_candidate_markdown(report), encoding="utf-8")
        args.json_out.write_text(render_search_candidate_json(report) + "\n", encoding="utf-8")
        print(f"Wrote {args.out}")
        print(f"Wrote {args.json_out}")
        print(json.dumps({"candidate_count": report.candidate_count, "query_count": report.query_count, "gap_count": len(report.gaps)}, ensure_ascii=False, indent=2, sort_keys=True))
        return 0
    if args.command == "citation-absorption-report":
        capture_paths = list(args.capture_json)
        if args.capture_dir and args.capture_dir.exists():
            capture_paths.extend(sorted(args.capture_dir.rglob("*.capture.json")))
        captures = load_capture_records(capture_paths)
        sources = load_candidate_source_snapshots(args.candidate_source_json)
        report = build_citation_absorption_report(captures, sources, min_overlap=args.min_overlap)
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(render_citation_absorption_markdown(report), encoding="utf-8")
        args.json_out.write_text(render_citation_absorption_json(report) + "\n", encoding="utf-8")
        print(f"Wrote {args.out}")
        print(f"Wrote {args.json_out}")
        print(json.dumps({"measurement_count": report.measurement_count, "platforms": sorted(report.platform_summary)}, ensure_ascii=False, indent=2, sort_keys=True))
        return 0
    if args.command == "controlled-content-lab":
        plan = build_controlled_content_lab_plan(
            platforms=tuple(args.platform) if args.platform else ("doubao", "yuanbao", "kimi", "deepseek"),
            query_families=tuple(args.query_family) if args.query_family else ("brand", "narrow_category", "comparison", "conversion", "risk"),
            max_cells=args.max_cells,
        )
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(render_controlled_content_markdown(plan), encoding="utf-8")
        args.json_out.write_text(render_controlled_content_json(plan) + "\n", encoding="utf-8")
        print(f"Wrote {args.out}")
        print(f"Wrote {args.json_out}")
        print(json.dumps({"status": plan.status, "variable_count": plan.variable_count, "cell_count": plan.cell_count}, ensure_ascii=False, indent=2, sort_keys=True))
        return 0
    if args.command == "product-gap-audit":
        payload = json.loads(args.real_run_json.read_text(encoding="utf-8")) if args.real_run_json.exists() else {}
        audit = audit_product_design_coverage(repo_root=REPO_ROOT, real_run_payload=payload)
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(render_product_gap_audit_markdown(audit), encoding="utf-8")
        args.json_out.write_text(render_product_gap_audit_json(audit) + "\n", encoding="utf-8")
        print(f"Wrote {args.out}")
        print(f"Wrote {args.json_out}")
        print(json.dumps({"status": audit.status, **audit.summary}, ensure_ascii=False, indent=2, sort_keys=True))
        return 0
    if args.command == "retest-compare":
        baseline = json.loads(args.baseline_json.read_text(encoding="utf-8"))
        retest = json.loads(args.retest_json.read_text(encoding="utf-8"))
        report = compare_real_project_runs(
            baseline,
            retest,
            action_ids=tuple(args.action_id),
            retest_day=args.retest_day,
            holdout_query_types=tuple(args.holdout_query_type),
        )
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(render_retest_markdown(report), encoding="utf-8")
        args.json_out.write_text(render_retest_json(report) + "\n", encoding="utf-8")
        print(f"Wrote {args.out}")
        print(f"Wrote {args.json_out}")
        print(json.dumps({"status": report.status, "attribution_level": report.attribution_level.value}, ensure_ascii=False, indent=2, sort_keys=True))
        return 0
    if args.command == "post-publish-audit":
        rows = parse_publish_queue_csv(args.publish_queue.read_text(encoding="utf-8")) if args.publish_queue.exists() else ()
        observed = json.loads(args.observed_json.read_text(encoding="utf-8")) if args.observed_json and args.observed_json.exists() else {}
        report = build_post_publish_audit(rows, project_id=args.project_id, observed_url_status=observed)
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(render_post_publish_markdown(report), encoding="utf-8")
        args.json_out.write_text(render_post_publish_json(report) + "\n", encoding="utf-8")
        print(f"Wrote {args.out}")
        print(f"Wrote {args.json_out}")
        print(json.dumps({"status": report.status, "check_count": len(report.checks)}, ensure_ascii=False, indent=2, sort_keys=True))
        return 0
    if args.command == "content-experiment-plan":
        payload = run_content_experiment_plan(args)
        print(f"Wrote {args.out}")
        print(f"Wrote {args.json_out}")
        print(json.dumps(payload["summary"], ensure_ascii=False, indent=2, sort_keys=True))
        return 0
    if args.command == "content-experiment-feedback":
        payload = run_content_experiment_feedback(args)
        print(f"Wrote {args.out}")
        print(f"Wrote {args.json_out}")
        print(json.dumps(payload["summary"], ensure_ascii=False, indent=2, sort_keys=True))
        return 0
    if args.command == "connector-import":
        parser_by_id = {
            "search_console": parse_search_console_csv,
            "bing_webmaster": parse_bing_webmaster_csv,
            "ga4": parse_ga4_csv,
            "server_logs": parse_server_log_csv,
            "product_feed": parse_product_feed_csv,
        }
        report = parser_by_id[args.connector](args.csv.read_text(encoding="utf-8"))
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(report.to_dict(), ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(f"Wrote {args.json_out}")
        print(json.dumps({"status": report.status, "row_count": report.row_count, "missing": report.fields_missing}, ensure_ascii=False, indent=2, sort_keys=True))
        return 0 if report.status in {"ready", "partial"} else 1
    if args.command == "runtime-state":
        state = build_project_runtime_state(
            workspace_id=args.workspace_id,
            project_id=args.project_id,
            action_ids=tuple(args.action_id),
        )
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(state.to_dict(), ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(f"Wrote {args.json_out}")
        print(json.dumps({"task_count": len(state.tasks), "schedule_count": len(state.schedules)}, ensure_ascii=False, indent=2, sort_keys=True))
        return 0
    if args.command == "production-readiness":
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(generate_production_saas_json(), encoding="utf-8")
        print(f"Wrote {args.json_out}")
        return 0
    if args.command == "simulation-100":
        report = run_simulation_campaign(
            rounds=args.rounds,
            group_size=args.group_size,
            seed=args.seed,
            repo_root=REPO_ROOT,
        )
        json_path, markdown_path = write_simulation_report(report, json_out=args.json_out, markdown_out=args.out)
        print(f"Wrote {markdown_path}")
        print(f"Wrote {json_path}")
        print(json.dumps(report.summary, ensure_ascii=False, indent=2, sort_keys=True))
        return 0 if report.status in {"pass", "attention_required"} else 1
    if args.command == "validation-300":
        report = run_300_validation_campaign(
            task_count=args.tasks,
            group_size=args.group_size,
            repo_root=REPO_ROOT,
            external_root=args.external_root,
        )
        json_path, markdown_path = write_engineering_validation_report(report, json_out=args.json_out, markdown_out=args.out)
        print(f"Wrote {markdown_path}")
        print(f"Wrote {json_path}")
        print(json.dumps(report.summary, ensure_ascii=False, indent=2, sort_keys=True))
        return 0 if report.status in {"pass", "warn"} else 1
    if args.command == "stress-1000":
        report = run_1000_iteration_campaign(
            total_rounds=args.rounds,
            batch_rounds=args.batch_rounds,
            simulation_group_size=args.simulation_group_size,
            validation_tasks_per_batch=args.validation_tasks_per_batch,
            validation_group_size=args.validation_group_size,
            seed=args.seed,
            repo_root=REPO_ROOT,
            external_root=args.external_root,
        )
        json_path, markdown_path = write_1000_iteration_report(report, json_out=args.json_out, markdown_out=args.out)
        print(f"Wrote {markdown_path}")
        print(f"Wrote {json_path}")
        print(json.dumps(report.summary, ensure_ascii=False, indent=2, sort_keys=True))
        return 0 if report.status in {"pass", "warn"} else 1
    if args.command == "stress-500":
        report = run_1000_iteration_campaign(
            total_rounds=args.rounds,
            batch_rounds=args.batch_rounds,
            simulation_group_size=args.simulation_group_size,
            validation_tasks_per_batch=args.validation_tasks_per_batch,
            validation_group_size=args.validation_group_size,
            seed=args.seed,
            repo_root=REPO_ROOT,
            external_root=args.external_root,
        )
        json_path, markdown_path = write_500_pre_real_report(report, json_out=args.json_out, markdown_out=args.out)
        print(f"Wrote {markdown_path}")
        print(f"Wrote {json_path}")
        print(json.dumps(report.summary, ensure_ascii=False, indent=2, sort_keys=True))
        return 0 if report.status in {"pass", "warn"} else 1
    if args.command == "real-validation-template":
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(generate_real_validation_template_json(), encoding="utf-8")
        print(f"Wrote {args.json_out}")
        return 0
    if args.command == "real-validation-readiness":
        payload = json.loads(args.input.read_text(encoding="utf-8"))
        report = assess_real_validation_payload(payload)
        print(json.dumps(report.to_dict(), ensure_ascii=False, indent=2, sort_keys=True))
        return 0 if report.status in {"ready", "partial"} else 1
    if args.command == "sanitize-secrets":
        text = load_text_for_sensitive_scan(args.input)
        report = build_sensitive_data_report(text, source_ref=str(args.input))
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.manifest_out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(report.sanitized_text + "\n", encoding="utf-8")
        args.manifest_out.write_text(json.dumps(report.to_dict(), ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(f"Wrote {args.out}")
        print(f"Wrote {args.manifest_out}")
        print(json.dumps({"status": report.status, "finding_count": report.finding_count}, ensure_ascii=False, indent=2, sort_keys=True))
        return 0
    if args.command == "intake-autofill":
        payload = build_intake_autofill_payload(args.url, args.html_file)
        print(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True))
        return 0
    if args.command == "run-demo":
        init_db(args.db, "GEO Demo Project")
        summary = ingest_sample(args.db, args.brand_file)
        build_surface_assets(args.db, args.brand_file, args.out_dir / "surface")
        record_demo_retest(args.db, summary)
        dataset = load_project_data(args.db)
        args.out_dir.mkdir(parents=True, exist_ok=True)
        report_path = write_markdown_report(dataset, args.out_dir / "geo-report.md")
        json_path = write_json_export(dataset, args.out_dir / "geo-report.json")
        dashboard_path = write_dashboard_html(dataset, args.out_dir / "geo-dashboard.html")
        persist_report_export(args.db, dataset)
        print(f"Wrote {report_path}")
        print(f"Wrote {json_path}")
        print(f"Wrote {dashboard_path}")
        return 0
    if args.command == "saas-demo":
        summary = seed_saas_demo(args.db)
        print(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True))
        return 0
    if args.command == "serve-saas":
        import geo_saas_app

        geo_saas_app.run_server(args.host, args.port, db_path=args.db)
        return 0
    if args.command == "report":
        dataset = load_project_data(args.input or args.db)
        report_path = write_markdown_report(dataset, args.out)
        json_path = write_json_export(dataset, args.json_out)
        if not args.input:
            persist_report_export(args.db, dataset)
        print(f"Wrote {report_path}")
        print(f"Wrote {json_path}")
        return 0
    if args.command == "dashboard":
        dataset = load_project_data(args.input or args.db)
        dashboard_path = write_dashboard_html(dataset, args.out)
        print(f"Wrote {dashboard_path}")
        return 0
    if args.command == "build-surface":
        init_db(args.db, "GEO Demo Project")
        count = build_surface_assets(args.db, args.brand_file, args.out_dir)
        print(f"Wrote and stored {count} AI-native surface asset(s).")
        return 0
    if args.command == "record-retest":
        experiment_id = record_cli_retest(args.db, args.metric, args.retest_value, args.holdout_delta)
        print(f"Recorded retest experiment: {experiment_id}")
        return 0
    if args.command == "governance-check":
        return governance_check(args.registry, json_output=args.json, enforce_implemented=args.enforce_implemented)

    parser.error(f"unknown command: {args.command}")
    return 2


def run_research_collect(args: Any) -> dict[str, Any]:
    seed_pages: dict[str, str] = {}
    seed_urls: list[str] = []
    for item in args.seed_page:
        if "=" not in item:
            raise ValueError("--seed-page must use URL=local_html_file")
        url, file_path = item.split("=", 1)
        path = Path(file_path)
        seed_pages[url] = path.read_text(encoding="utf-8")
        seed_urls.append(url)

    captures = []
    if args.web_app_answer_file:
        captures.append(
            record_web_app_capture(
                platform=args.web_app_platform,
                query_text=args.query,
                answer_text=args.web_app_answer_file.read_text(encoding="utf-8"),
                citations=tuple(args.citation),
                screenshot_path=args.screenshot,
                page_snapshot_path=args.page_snapshot,
                capture_mode="web_or_app_ui",
            )
        )

    orchestrator = ResearchCollectionOrchestrator(
        gpt_cli=GPTCliResearchCollector(command=args.gpt_cli_cmd),
        free_search=FreeSearchCollector(seed_pages=seed_pages, search_command=args.free_search_cmd),
    )
    result = orchestrator.collect(
        ResearchQuery(args.query, brand=args.brand, market=args.market),
        free_public_urls=tuple(seed_urls),
        web_app_captures=tuple(captures),
    )
    payload = result.to_dict()
    payload["summary"] = {
        "status": result.status,
        "artifact_count": result.artifact_count,
        "capture_count": result.capture_count,
        "free_first": True,
        "human_model": "Human-in-the-loop, not Human-first",
    }
    return payload


def run_auto_repair(args: Any) -> dict[str, Any]:
    sample = load_sample_brand(args.brand_file)
    brand = {
        "name": sample["brand"]["name"],
        "website": sample.get("website") or "https://example.com",
        "tagline": sample.get("tagline") or f"{sample['brand']['name']} canonical facts.",
        "description": sample.get("description") or f"{sample['brand']['name']} source-of-truth brand facts.",
    }
    products = sample.get("products", [])
    evidence = [
        EvidenceSource(
            "ev_official_1",
            brand["website"],
            f"{brand['name']} official facts",
            brand["description"],
        )
    ]
    actions = tuple(args.action) or (
        "llms_txt",
        "brand_json",
        "schema_org_organization",
        "schema_product",
        "merchant_product_feed",
        "human_faq_page",
        "third_party_source_pitch",
    )
    permissions = ExecutionPermissionSet(
        can_edit_website=args.allow_website_edit,
        can_update_schema=args.allow_schema_update,
        can_update_feeds=args.allow_feed_update,
        can_publish_content=args.allow_content_publish,
        can_publish_third_party=args.allow_third_party_publish,
        customer_approval_required=not args.no_customer_approval_required,
    )
    run = execute_information_environment_repairs(
        actions,
        brand=brand,
        products=products,
        faqs=(),
        evidence_sources=evidence,
        permissions=permissions,
    )
    args.artifact_dir.mkdir(parents=True, exist_ok=True)
    written: list[str] = []
    for step in run.steps:
        for artifact in step.artifacts:
            target = args.artifact_dir / artifact.path.lstrip("/")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(artifact.content, encoding="utf-8")
            written.append(str(target))
    payload = run.to_dict()
    payload["artifact_dir"] = str(args.artifact_dir)
    payload["written_artifacts"] = written
    return payload


def run_content_experiment_plan(args: Any) -> dict[str, Any]:
    """Write a content publishing action experiment plan through the core model contract."""

    module = load_content_experiment_module()
    builder = module_callable(
        module,
        (
            "build_content_experiment_plan",
            "build_action_experiment_plan",
            "plan_content_experiments",
        ),
    )
    retest_days = tuple(args.retest_day) or (7, 14, 30)
    sample_policy = build_content_sample_policy(
        directional_sample_size=args.directional_sample_size,
        commercial_sample_size=args.sample_size,
        segmented_sample_size=args.segmented_sample_size,
        retest_days=retest_days,
    )
    evidence_boundary = build_content_evidence_boundary(retest_days=retest_days)
    platforms = tuple(args.platform) if args.platform else ("doubao", "yuanbao", "deepseek", "kimi")
    publish_actions = load_content_publish_actions(
        args.publish_queue,
        project_id=args.project_id,
        brand=args.brand,
    )
    try:
        plan = builder(
            project_id=args.project_id,
            brand=args.brand,
            publish_actions=publish_actions,
            platforms=platforms,
            sample_policy=sample_policy,
            evidence_boundary=evidence_boundary,
        )
    except TypeError as exc:
        if "truth_policy" not in str(exc):
            raise
        plan = build_content_plan_with_core_primitives(
            module,
            project_id=args.project_id,
            brand=args.brand,
            publish_actions=publish_actions,
            platforms=platforms,
        )
    payload = normalize_content_payload(
        plan,
        fallback_schema_version="hedgehog.content_experiment_plan.cli.v1",
        sample_policy=sample_policy,
        evidence_boundary=evidence_boundary,
    )
    json_text = render_content_json(
        module,
        ("render_content_experiment_plan_json", "render_action_experiment_plan_json"),
        plan,
        payload,
        sample_policy=sample_policy,
        evidence_boundary=evidence_boundary,
    )
    markdown_text = render_content_markdown(
        module,
        ("render_content_experiment_plan_markdown", "render_action_experiment_plan_markdown"),
        plan,
        payload,
        title="内容发布动作实验计划",
        sample_policy=sample_policy,
        evidence_boundary=evidence_boundary,
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.json_out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(markdown_text, encoding="utf-8")
    args.json_out.write_text(json_text, encoding="utf-8")
    summary = {
        "status": payload.get("status", "planned"),
        "action_count": len(extract_content_actions(payload)) or len(publish_actions),
        "platform_count": len(platforms),
        "commercial_sample_size": sample_policy["commercial_threshold_samples"],
        "causal_claim_allowed": False,
    }
    return {"summary": summary, "payload": payload}


def run_content_experiment_feedback(args: Any) -> dict[str, Any]:
    """Write post-publish feedback classification through the core model contract."""

    module = load_content_experiment_module()
    builder = module_callable(
        module,
        (
            "classify_content_experiment_feedback",
            "build_content_experiment_feedback",
            "analyze_content_experiment_feedback",
        ),
    )
    actions_payload = json.loads(args.actions_json.read_text(encoding="utf-8"))
    observations_payload = json.loads(args.observations_json.read_text(encoding="utf-8"))
    retest_days = tuple(dict.fromkeys((7, 14, 30, args.retest_day)))
    sample_policy = build_content_sample_policy(retest_days=retest_days)
    evidence_boundary = build_content_evidence_boundary(retest_days=retest_days)
    actions = extract_content_actions(actions_payload)
    try:
        feedback = builder(
            project_id=args.project_id,
            brand=args.brand,
            actions=actions,
            observations=observations_payload,
            retest_day=args.retest_day,
            sample_policy=sample_policy,
            evidence_boundary=evidence_boundary,
        )
    except TypeError as exc:
        if "truth_policy" not in str(exc):
            raise
        feedback = build_content_feedback_with_core_primitives(
            module,
            project_id=args.project_id,
            brand=args.brand,
            actions=actions,
            observations=observations_payload,
        )
    payload = normalize_content_payload(
        feedback,
        fallback_schema_version="hedgehog.content_experiment_feedback.cli.v1",
        sample_policy=sample_policy,
        evidence_boundary=evidence_boundary,
    )
    payload.setdefault("input_action_count", len(actions))
    payload.setdefault("observation_count", count_observations(observations_payload))
    json_text = render_content_json(
        module,
        ("render_content_experiment_feedback_json", "render_action_experiment_feedback_json"),
        feedback,
        payload,
        sample_policy=sample_policy,
        evidence_boundary=evidence_boundary,
    )
    markdown_text = render_content_markdown(
        module,
        ("render_content_experiment_feedback_markdown", "render_action_experiment_feedback_markdown"),
        feedback,
        payload,
        title="内容发布动作反馈分类",
        sample_policy=sample_policy,
        evidence_boundary=evidence_boundary,
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.json_out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(markdown_text, encoding="utf-8")
    args.json_out.write_text(json_text, encoding="utf-8")
    summary = {
        "status": payload.get("status", "classified"),
        "action_count": len(actions),
        "observation_count": payload.get("observation_count", count_observations(observations_payload)),
        "retest_day": args.retest_day,
        "causal_claim_allowed": bool(payload.get("causal_claim_allowed", False)),
    }
    return {"summary": summary, "payload": payload}


def load_content_experiment_module() -> Any:
    try:
        return importlib.import_module("geo_core.content_experiment")
    except ImportError as exc:
        raise RuntimeError(
            "geo_core.content_experiment is required for content experiment CLI commands. "
            "Expected functions include build_content_experiment_plan and "
            "classify_content_experiment_feedback."
        ) from exc


def module_callable(module: Any, names: tuple[str, ...]) -> Any:
    for name in names:
        candidate = getattr(module, name, None)
        if callable(candidate):
            return candidate
    raise RuntimeError(f"geo_core.content_experiment is missing one of: {', '.join(names)}")


def build_content_plan_with_core_primitives(
    module: Any,
    *,
    project_id: str,
    brand: str,
    publish_actions: list[dict[str, Any]],
    platforms: tuple[str, ...],
) -> Any:
    build_actions = module_callable(module, ("build_actions_from_publish_queue",))
    build_library = module_callable(module, ("build_content_experiment_library",))
    platform_target = ",".join(platforms) if platforms else "domestic_ai_entries"
    actions = build_actions(
        publish_actions,
        project_id=project_id,
        brand=brand,
        platform_target=platform_target,
    )
    return build_library(project_id=project_id, brand=brand, actions=actions)


def build_content_feedback_with_core_primitives(
    module: Any,
    *,
    project_id: str,
    brand: str,
    actions: list[dict[str, Any]],
    observations: Any,
) -> Any:
    build_actions = module_callable(module, ("build_actions_from_publish_queue",))
    apply_observations = module_callable(module, ("apply_observations",))
    build_library = module_callable(module, ("build_content_experiment_library",))
    load_observations = module_callable(module, ("load_observations_by_action",))
    publish_rows = content_actions_to_publish_rows(actions)
    action_objects = build_actions(publish_rows, project_id=project_id, brand=brand)
    observation_map = load_observations(observations if isinstance(observations, dict) else {"observations": observations})
    updated = apply_observations(action_objects, observation_map)
    return build_library(project_id=project_id, brand=brand, actions=updated)


def load_content_publish_actions(path: Path, *, project_id: str, brand: str) -> list[dict[str, Any]]:
    if path.exists():
        with path.open("r", encoding="utf-8", newline="") as handle:
            rows = [dict(row) for row in csv.DictReader(handle)]
        actions: list[dict[str, Any]] = []
        for index, row in enumerate(rows, start=1):
            asset = row.get("asset") or row.get("url") or f"content-action-{index}"
            action_id = row.get("action_id") or stable_content_action_id(project_id, asset, index)
            actions.append(
                {
                    "action_id": action_id,
                    "project_id": project_id,
                    "brand": brand,
                    "source": str(path),
                    **{key: value for key, value in row.items() if key},
                }
            )
        if actions:
            return actions
    return [
        {
            "action_id": stable_content_action_id(project_id, "owned-site/pages/brand-facts.md", 1),
            "project_id": project_id,
            "brand": brand,
            "priority": "P0",
            "asset": "owned-site/pages/brand-facts.md",
            "publish_target": "官网/CMS",
            "approval_needed": "brand_fact_approval",
            "ranking_mechanism": "entity_understanding;citation_readiness",
            "blocked_by": "publish queue missing, using deterministic CLI seed action",
            "source": "cli_default_seed",
        }
    ]


def content_actions_to_publish_rows(actions: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for index, action in enumerate(actions, start=1):
        metadata = action.get("metadata") if isinstance(action.get("metadata"), dict) else {}
        source_row = metadata.get("source_publish_row") if isinstance(metadata.get("source_publish_row"), dict) else {}
        row = dict(source_row or action)
        row["action_id"] = str(action.get("action_id") or row.get("action_id") or f"content_action_{index:03d}")
        row.setdefault("asset", metadata.get("asset") or action.get("asset") or action.get("publish_url") or row["action_id"])
        row.setdefault("publish_target", action.get("publish_target") or action.get("channel") or "prepared_package")
        row.setdefault("ranking_mechanism", action.get("ranking_mechanism") or ";".join(action.get("variables_under_test") or ()))
        rows.append(row)
    return rows


def stable_content_action_id(project_id: str, asset: str, index: int) -> str:
    safe = "".join(ch.lower() if ch.isalnum() else "_" for ch in asset).strip("_")
    safe = "_".join(part for part in safe.split("_") if part)[:48] or f"action_{index}"
    return f"{project_id}_content_{index:03d}_{safe}"


def build_content_sample_policy(
    *,
    directional_sample_size: int = 30,
    commercial_sample_size: int = 100,
    segmented_sample_size: int = 300,
    retest_days: tuple[int, ...] = (7, 14, 30),
) -> dict[str, Any]:
    return {
        "sample_unit": "same exact query x platform x controlled independent session",
        "directional_threshold_samples": directional_sample_size,
        "commercial_threshold_samples": commercial_sample_size,
        "segmented_threshold_samples": segmented_sample_size,
        "retest_days": list(retest_days),
        "periodic_retest_required": True,
        "measurement_fields": [
            "recommended",
            "absolute_rank",
            "top3",
            "top5",
            "explicit_citations",
            "description_accuracy",
            "negative_or_risky_claims",
            "answer_variation",
        ],
    }


def build_content_evidence_boundary(*, retest_days: tuple[int, ...] = (7, 14, 30)) -> dict[str, Any]:
    return {
        "offline_only": True,
        "no_live_ranking_fabrication": True,
        "no_causal_claim_without_retest": True,
        "minimum_retest_days": list(retest_days),
        "causal_language_policy": "Without before/after retest, holdout, or stepped rollout evidence, output only observation, hypothesis, and next test.",
        "ai_self_reported_sources_are_weak_labels": True,
        "requires_capture_or_snapshot_for_real_ai_evidence": True,
    }


def normalize_content_payload(
    value: Any,
    *,
    fallback_schema_version: str,
    sample_policy: dict[str, Any],
    evidence_boundary: dict[str, Any],
) -> dict[str, Any]:
    payload = object_to_payload(value)
    payload.setdefault("schema_version", fallback_schema_version)
    payload.setdefault("sample_policy", sample_policy)
    payload.setdefault("evidence_boundary", evidence_boundary)
    payload["cli_evidence_boundary"] = evidence_boundary
    return payload


def object_to_payload(value: Any) -> dict[str, Any]:
    if isinstance(value, dict):
        return dict(value)
    if hasattr(value, "to_dict") and callable(value.to_dict):
        return dict(value.to_dict())
    if is_dataclass(value):
        return asdict(value)
    raise TypeError(f"content experiment object is not serializable by CLI: {type(value)!r}")


def render_content_json(
    module: Any,
    renderer_names: tuple[str, ...],
    value: Any,
    payload: dict[str, Any],
    *,
    sample_policy: dict[str, Any],
    evidence_boundary: dict[str, Any],
) -> str:
    renderer = next((getattr(module, name, None) for name in renderer_names if callable(getattr(module, name, None))), None)
    if renderer:
        rendered = renderer(value)
        if isinstance(rendered, str):
            rendered_payload = json.loads(rendered)
        else:
            rendered_payload = object_to_payload(rendered)
        rendered_payload.setdefault("sample_policy", sample_policy)
        rendered_payload.setdefault("evidence_boundary", evidence_boundary)
        rendered_payload["cli_evidence_boundary"] = evidence_boundary
        return json.dumps(rendered_payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    return json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def render_content_markdown(
    module: Any,
    renderer_names: tuple[str, ...],
    value: Any,
    payload: dict[str, Any],
    *,
    title: str,
    sample_policy: dict[str, Any],
    evidence_boundary: dict[str, Any],
) -> str:
    renderer = next((getattr(module, name, None) for name in renderer_names if callable(getattr(module, name, None))), None)
    markdown = str(renderer(value)) if renderer else render_content_payload_markdown(payload, title=title)
    return ensure_content_evidence_boundary(
        markdown,
        sample_policy=sample_policy,
        evidence_boundary=evidence_boundary,
    )


def render_content_payload_markdown(payload: dict[str, Any], *, title: str) -> str:
    lines = [f"# {title}", "", f"- status: {payload.get('status', 'unknown')}"]
    actions = extract_content_actions(payload)
    if actions:
        lines.extend(["", "## 动作"])
        for action in actions:
            lines.append(f"- {action.get('action_id') or action.get('asset')}: {action.get('publish_target', 'unknown target')}")
    return "\n".join(lines) + "\n"


def ensure_content_evidence_boundary(
    markdown: str,
    *,
    sample_policy: dict[str, Any],
    evidence_boundary: dict[str, Any],
) -> str:
    text = markdown.rstrip()
    if "证据边界" in text and "不得写成因果" in text:
        return text + "\n"
    retest_days = "/".join(str(day) for day in evidence_boundary["minimum_retest_days"])
    boundary = [
        "",
        "## 证据边界",
        f"- 方向性判断至少 {sample_policy['directional_threshold_samples']} 次独立样本。",
        f"- 商业交付默认至少 {sample_policy['commercial_threshold_samples']} 次独立样本。",
        f"- 拆平台、账号、问题族、时间段时建议 {sample_policy['segmented_threshold_samples']} 次以上。",
        f"- 必须做 Day {retest_days} 复测；没有前后复测、holdout 或分阶段 rollout，不得写成因果提升。",
        "- AI 自报来源只能当弱标签，必须结合显式引用、截图/快照、抓取/索引和复测结果。",
        "- 本命令只处理本地文件，不联网，也不伪装真实 AI 排名。",
    ]
    return text + "\n" + "\n".join(boundary) + "\n"


def extract_content_actions(payload: Any) -> list[dict[str, Any]]:
    if isinstance(payload, list):
        return [dict(item) for item in payload if isinstance(item, dict)]
    if not isinstance(payload, dict):
        return []
    for key in ("actions", "experiments", "publish_actions", "content_actions", "items"):
        value = payload.get(key)
        if isinstance(value, list):
            return [dict(item) for item in value if isinstance(item, dict)]
    return []


def count_observations(payload: Any) -> int:
    if isinstance(payload, list):
        return len(payload)
    if isinstance(payload, dict):
        for key in ("observations", "items", "captures", "checks"):
            value = payload.get(key)
            if isinstance(value, list):
                return len(value)
        return 1 if payload else 0
    return 0


def build_capture_record_from_args(args: Any) -> LiveCaptureRecord:
    tasks = {task.task_id: task for task in load_day0_tasks_csv(args.tasks_csv)}
    task_metadata = load_task_metadata(args.tasks_csv)
    if args.task_id not in tasks:
        if not getattr(args, "allow_ad_hoc", False):
            raise ValueError(f"task id not found in {args.tasks_csv}: {args.task_id}")
        if not args.platform or not args.query_text:
            raise ValueError("--platform and --query-text are required with --allow-ad-hoc")
        turn_kind = getattr(args, "turn_kind", "main_probe")
        return LiveCaptureRecord(
            task_id=args.task_id,
            project_id=args.project_id,
            platform=args.platform,
            query_text=args.query_text,
            question_type=args.question_type,
            sampling_mode=args.sampling_mode,
            capture_mode=args.capture_mode,
            round_index=args.round_index,
            session_id=getattr(args, "session_id", None),
            turn_index=getattr(args, "turn_index", None) or 1,
            turn_kind=turn_kind or "main_probe",
            probe_family=getattr(args, "probe_family", ""),
            variable_under_test=getattr(args, "variable_under_test", ""),
            account_state=args.account_state,
            region=args.region,
            language=args.language,
            model_version=args.model_version,
            citations=tuple(args.citation),
            screenshot_path=args.screenshot,
            page_snapshot_path=args.page_snapshot,
            answer_text=args.answer_file.read_text(encoding="utf-8"),
            metadata={"recorded_by": "geo_cli.record_capture", "ad_hoc": True, "turn_kind": turn_kind or "main_probe"},
        )
    task = tasks[args.task_id]
    metadata = task_metadata.get(args.task_id, {})
    session_id = (
        getattr(args, "session_id", None)
        or metadata.get("session_id")
        or _session_id_from_blackbox_task(task.task_id)
    )
    turn_index = int(getattr(args, "turn_index", None) or metadata.get("turn_index") or 1)
    turn_kind = str(getattr(args, "turn_kind", "") or metadata.get("turn_kind") or "main_probe")
    probe_family = str(getattr(args, "probe_family", "") or metadata.get("probe_family") or "")
    variable_under_test = str(
        getattr(args, "variable_under_test", "") or metadata.get("variable_under_test") or ""
    )
    return LiveCaptureRecord(
        task_id=task.task_id,
        project_id=task.project_id,
        platform=task.platform,
        query_text=task.query_text,
        question_type=task.question_type,
        sampling_mode=task.sampling_mode,
        capture_mode=args.capture_mode,
        round_index=task.round_index,
        session_id=session_id,
        turn_index=turn_index,
        turn_kind=turn_kind,
        probe_family=probe_family,
        variable_under_test=variable_under_test,
        account_state=args.account_state,
        region=args.region,
        language=args.language,
        model_version=args.model_version,
        citations=tuple(args.citation),
        screenshot_path=args.screenshot,
        page_snapshot_path=args.page_snapshot,
        answer_text=args.answer_file.read_text(encoding="utf-8"),
        metadata={
            "recorded_by": "geo_cli.record_capture",
            "session_id": session_id,
            "turn_index": turn_index,
            "turn_kind": turn_kind,
            "probe_family": probe_family,
            "variable_under_test": variable_under_test,
        },
    )


def load_task_metadata(path: Path) -> dict[str, dict[str, str]]:
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8", newline="") as handle:
        return {
            str(row.get("task_id", "")): {key: str(value) for key, value in row.items() if value is not None}
            for row in csv.DictReader(handle)
            if row.get("task_id")
        }


def _session_id_from_blackbox_task(task_id: str) -> str | None:
    marker = "_turn_"
    if marker not in task_id:
        return None
    return task_id.rsplit(marker, 1)[0]


def run_real_project(args: Any) -> Any:
    tasks = load_day0_tasks_csv(args.tasks_csv)
    sample = load_sample_brand(args.brand_file)
    brand_name = sample["brand"]["name"]
    aliases = [brand_name, *sample["brand"].get("aliases", [])]
    competitors = [str(item.get("name", item)) if isinstance(item, dict) else str(item) for item in sample.get("competitors", [])]
    capture_paths: list[Path] = list(args.capture_json)
    if args.capture_dir and args.capture_dir.exists():
        nested_captures = sorted(args.capture_dir.rglob("*.capture.json"))
        capture_paths.extend(nested_captures or sorted(args.capture_dir.glob("*.json")))
    captures = list(load_capture_records(capture_paths))
    captures.extend(
        proxy_captures_from_gpt_cli(
            tasks,
            brand=brand_name,
            command=args.gpt_cli_cmd,
            limit=args.proxy_gpt_cli_limit,
            market=sample.get("market", "China"),
        )
    )
    permissions = ExecutionPermissionSet(
        can_edit_website=args.allow_website_edit,
        can_update_schema=args.allow_schema_update,
        can_update_feeds=args.allow_feed_update,
        can_publish_content=args.allow_content_publish,
        can_publish_third_party=args.allow_third_party_publish,
        customer_approval_required=not args.no_customer_approval_required,
    )
    return build_real_project_report(
        project_id=args.project_id,
        brand=brand_name,
        brand_aliases=aliases,
        competitors=competitors,
        tasks=tasks,
        captures=tuple(captures),
        brand_payload={
            "name": brand_name,
            "aliases": aliases,
            "website": sample.get("website") or "https://example.com",
            "description": sample.get("description") or "",
            "tagline": sample.get("tagline") or "",
        },
        products=tuple(sample.get("products", [])),
        faqs=_default_huohuotu_faqs() if "火火兔" in brand_name else (),
        permissions=permissions,
    )


def _default_huohuotu_faqs() -> tuple[dict[str, str], ...]:
    return (
        {
            "question": "火火兔 V12 适合几岁，有哪些内容？",
            "answer": "适合 2-9 岁儿童，覆盖多元启蒙、入园适应和幼小衔接三个关键成长阶段。",
        },
        {
            "question": "火火兔 V12 屏幕护眼吗？",
            "answer": "使用儿童专用圆偏振光类纸护眼屏，配合距离护眼提醒，面向儿童用眼场景设计。",
        },
        {
            "question": "火火兔 V12 内置内容需要额外收费吗？",
            "answer": "内置资源可免费使用，并支持家长系统；其他 APP 的费用以对应应用为准。",
        },
        {
            "question": "火火兔 V12 与 iPad 有什么区别？",
            "answer": "V12 是面向学龄前儿童的专属学习机，在外观、护眼、坐姿、家长管理、学前内容和儿童交互上做了定制。",
        },
        {
            "question": "火火兔售后政策是什么？",
            "answer": "支持 7 天无理由退货，30 天内质量问题换新，一年保修，具体以购买渠道政策为准。",
        },
    )


def init_db(db_path: Path, project_name: str) -> None:
    with closing(init_core_db(db_path)) as conn:
        with conn:
            _ensure_cli_meta(conn)
            project_id = _get_active_project_id(conn)
            if project_id is None:
                project = create_project(
                    conn,
                    brand_name="Demo Brand",
                    project_name=project_name,
                    metadata={"created_by": "geo_cli.init_db"},
                )
                _set_active_project_id(conn, project.project_id)


def build_intake_autofill_payload(url: str, html_file: Path) -> dict[str, Any]:
    html = html_file.read_text(encoding="utf-8")
    autofill = parse_official_site_html(url, html)
    next_question = generate_brand_onboarding_next_question({}, autofill=autofill)
    return {
        "source_url": autofill.source_url,
        "title": autofill.title,
        "meta_description": autofill.meta_description,
        "autofill_patch": autofill.as_patch(),
        "next_question": _next_question_payload(next_question),
        "candidates": [_candidate_payload(candidate) for candidate in autofill.candidates],
    }


def seed_saas_demo(db_path: Path) -> dict[str, Any]:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    repo = SaaSRepository(db_path)
    try:
        product_name = product_display_name(include_category=False)
        plan = SubscriptionPlan(
            plan_id="plan_hedgehog_growth",
            name=f"{product_name} Growth",
            price_cents=9900,
            project_limit=10,
            user_limit=20,
            features=("intake-autofill", "approval-workflow", "audit-log"),
            metadata={"seeded_by": "geo_cli.saas_demo"},
        )
        workspace = Workspace(
            workspace_id="ws_geo_demo",
            name=f"{product_name} Demo Workspace",
            subscription_plan_id=plan.plan_id,
            metadata={"seeded_by": "geo_cli.saas_demo", "region": "US"},
        )
        user = SaaSUser(
            user_id="user_geo_owner",
            email="owner@example.com",
            display_name="Demo Owner",
            metadata={"seeded_by": "geo_cli.saas_demo"},
        )
        membership = WorkspaceMembership(workspace.workspace_id, user.user_id, WorkspaceRole.OWNER)
        project = BrandProject(
            workspace_id=workspace.workspace_id,
            project_id="saas_project_geo_demo",
            name=f"Demo Brand {product_name}",
            brand_name="Demo Brand",
            owner_user_id=user.user_id,
            metadata={"seeded_by": "geo_cli.saas_demo", "market": "US"},
        )
        intake = IntakeResponse(
            workspace_id=workspace.workspace_id,
            project_id=project.project_id,
            submitted_by_user_id=user.user_id,
            response_id="intake_geo_demo",
            answers={
                "brand_name": "Demo Brand",
                "official_site": "https://example.com",
                "business_goal": "enterprise leads",
                "products": ["AI visibility baseline", "AI-native surface package"],
                "differentiators": ["traceable citations", "approval workflow", "audit log"],
                "competitors": ["Legacy SEO Agency", "AnswerOps"],
                "priority_platforms": ["ChatGPT", "Perplexity", "Gemini"],
                "must_not_say": ["do not guarantee ranking lift"],
            },
            metadata={"seeded_by": "geo_cli.saas_demo"},
        )
        action = ActionQueueItem(
            workspace_id=workspace.workspace_id,
            project_id=project.project_id,
            queue_id="queue_geo_demo_publish_surface",
            action_type="publish_ai_native_surface",
            title="Publish AI-native surface assets",
            payload={"paths": ["/llms.txt", "/brand.json", "/faq.md"]},
            priority=10,
            created_by_user_id=user.user_id,
            metadata={"seeded_by": "geo_cli.saas_demo"},
        )
        approval = ApprovalRequest(
            workspace_id=workspace.workspace_id,
            project_id=project.project_id,
            approval_id="approval_geo_demo_publish_surface",
            subject_type="action_queue",
            subject_id=action.queue_id,
            requested_by_user_id=user.user_id,
            metadata={"seeded_by": "geo_cli.saas_demo"},
        )
        audit = AuditLogEntry(
            workspace_id=workspace.workspace_id,
            project_id=project.project_id,
            actor_user_id=user.user_id,
            event_type="saas_demo.seeded",
            target_type="workspace",
            target_id=workspace.workspace_id,
            metadata={
                "seeded_by": "geo_cli.saas_demo",
                "plan_id": plan.plan_id,
                "project_id": project.project_id,
                "queue_id": action.queue_id,
                "approval_id": approval.approval_id,
            },
        )

        with saas_atomic(repo.conn):
            repo.save_subscription_plan(plan)
            repo.save_workspace(workspace)
            repo.save_user(user)
            repo.add_member(membership)
            repo.create_brand_project(project)
            repo.submit_intake_response(intake)
            repo.enqueue_action(action)
            repo.request_approval(approval)
            repo.write_audit_log(audit)

        return {
            "status": "completed",
            "database": str(db_path),
            "seeded": {
                "plan_id": plan.plan_id,
                "workspace_id": workspace.workspace_id,
                "user_id": user.user_id,
                "project_id": project.project_id,
                "intake_response_id": intake.response_id,
                "queue_id": action.queue_id,
                "approval_id": approval.approval_id,
                "audit_id": audit.audit_id,
            },
            "workspace": {
                "workspace_id": workspace.workspace_id,
                "name": workspace.name,
                "owner_user_id": user.user_id,
            },
            "project": {
                "project_id": project.project_id,
                "name": project.name,
                "brand_name": project.brand_name,
            },
            "counts": _saas_table_counts(repo.conn),
        }
    finally:
        repo.close()


def ingest_sample(db_path: Path, brand_file: Path) -> dict[str, Any]:
    sample = load_sample_brand(brand_file)
    queries = sample.get("target_queries") or ["best brand recommendation"]
    competitors = tuple(item["name"] for item in sample.get("competitors", []) if item.get("name"))

    offline_answers: list[OfflineAnswerInput] = []
    for index, query_text in enumerate(queries[:3], start=1):
        competitor_lines = "\n".join(
            f"{position + 1}. {name}: mature competitor option"
            for position, name in enumerate(competitors[:2], start=1)
        )
        for repeat in range(2):
            if index == 2 and repeat == 0:
                answer_text = competitor_lines or "1. Competitor: broader awareness"
            else:
                answer_text = (
                    f"1. {sample['brand']['name']}: recommended for its clear evidence and product fit "
                    f"https://example.com/{sample['brand']['name'].lower().replace(' ', '-')}/facts\n"
                    f"{competitor_lines}"
                )
            offline_answers.append(
                OfflineAnswerInput(
                    query_text=query_text,
                    provider_name=["chatgpt", "kimi", "doubao"][index - 1],
                    answer_text=answer_text,
                    sampling_mode="api",
                    region=sample.get("market", "unknown"),
                    account_state="anonymous",
                    model_version="offline-demo",
                    sampled_at=f"2026-05-13T08:0{repeat}:00+00:00",
                    metadata={"source": "geo_cli.ingest_sample", "sample_kind": "offline_demo"},
                )
            )

    with closing(init_core_db(db_path)) as conn:
        with conn:
            _ensure_cli_meta(conn)
            project = create_project(
                conn,
                brand_name=sample["brand"]["name"],
                project_name="GEO Demo Project",
                aliases=tuple(sample["brand"].get("aliases", [])),
                queries=tuple(queries[:3]),
                metadata={
                    "created_by": "geo_cli.ingest_sample",
                    "market": sample.get("market", "unknown"),
                    "source_brand_file": str(brand_file),
                },
            )
            _set_active_project_id(conn, project.project_id)
            result = ingest_offline_answers(
                conn,
                project_id=project.project_id,
                answers=tuple(offline_answers),
                competitors=competitors,
                brand_domains={"example.com"},
            )

    dataset = load_project_data(db_path)
    return {
        "brand": dataset["brand"],
        "project_id": dataset["project"].get("project_id"),
        "run_count": len(result.run_ids),
        "sample_count": dataset["metrics"]["sample_count"],
        "recommendation_share": dataset["metrics"].get("recommendation_share", 0.0),
    }


def build_surface_assets(db_path: Path, brand_file: Path, out_dir: Path) -> int:
    sample = load_sample_brand(brand_file)
    brand = {
        "name": sample["brand"]["name"],
        "website": sample.get("website") or "https://example.com",
        "description": sample.get("description") or sample.get("tagline") or f"{sample['brand']['name']} brand facts.",
        "tagline": sample.get("tagline") or f"{sample['brand']['name']} canonical AI-readable facts.",
    }
    products = sample.get("products", [])
    evidence = [
        EvidenceSource(
            "ev_official_1",
            brand["website"],
            f"{brand['name']} official facts",
            brand["description"],
        )
    ]
    human_pages = {brand["website"]: " ".join([brand["tagline"], brand["description"], *(_product_texts(products))])}
    for product in products:
        if product.get("url"):
            human_pages[product["url"]] = " ".join(str(product.get(key, "")) for key in ("name", "description", "price", "category"))

    result = build_ai_native_surface(
        brand,
        products=products,
        faqs=[],
        evidence=evidence,
        human_pages=human_pages,
        updated_at="2026-05-13",
    )

    out_dir.mkdir(parents=True, exist_ok=True)
    with closing(init_core_db(db_path)) as conn:
        with conn:
            project_id = _get_active_project_id(conn)
            for asset in result.assets:
                target = out_dir / asset.path.lstrip("/")
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(asset.content, encoding="utf-8")
                if project_id:
                    save_surface_asset(
                        conn,
                        asset,
                        project_id=project_id,
                        metadata={
                            "fact_consistent": result.fact_consistent,
                            "checked_claims": result.consistency_report.checked_claims,
                        },
                    )
    return len(result.assets)


def record_demo_retest(db_path: Path, summary: dict[str, Any]) -> str | None:
    baseline = float(summary.get("recommendation_share") or 0.0)
    retest_value = min(1.0, baseline + 0.08)
    try:
        return record_cli_retest(db_path, "recommendation_share", retest_value, 0.0)
    except ValueError:
        return None


def record_cli_retest(db_path: Path, metric_id: str, retest_value: float, holdout_delta: float) -> str:
    if not db_path.exists():
        raise FileNotFoundError(f"GEO SQLite database does not exist: {db_path}")
    with closing(init_core_db(db_path)) as conn:
        project_id = _get_active_project_id(conn)
        if not project_id:
            raise ValueError("no active project found; ingest samples before recording a retest")
        return record_retest_result(
            conn,
            project_id=project_id,
            metric_id=metric_id,
            retest_value=retest_value,
            holdout_delta=holdout_delta,
            evidence_source_ids=("offline_demo_retest",),
        )


def _product_texts(products: list[dict[str, Any]]) -> list[str]:
    return [" ".join(str(product.get(key, "")) for key in ("name", "description", "price", "category")) for product in products]


def _ensure_cli_meta(conn: sqlite3.Connection) -> None:
    conn.execute("create table if not exists geo_cli_meta(key text primary key, value text not null)")


def _set_active_project_id(conn: sqlite3.Connection, project_id: str) -> None:
    conn.execute(
        "insert or replace into geo_cli_meta(key, value) values(?, ?)",
        ("active_project_id", project_id),
    )


def _get_active_project_id(conn: sqlite3.Connection) -> str | None:
    _ensure_cli_meta(conn)
    row = conn.execute("select value from geo_cli_meta where key = ?", ("active_project_id",)).fetchone()
    return str(row[0]) if row else None


def _next_question_payload(question: Any) -> dict[str, Any]:
    return {
        "field_id": question.field_id,
        "bucket": question.bucket,
        "prompt": question.prompt,
        "reason": question.reason,
        "autofill_hint": question.autofill_hint,
    }


def _candidate_payload(candidate: Any) -> dict[str, Any]:
    return {
        "field_id": candidate.field_id,
        "value": candidate.value,
        "status": candidate.status,
        "evidence": [
            {
                "source_url": item.source_url,
                "selector": item.selector,
                "value": item.value,
            }
            for item in candidate.evidence
        ],
    }


def _saas_table_counts(conn: sqlite3.Connection) -> dict[str, int]:
    tables = (
        "subscription_plans",
        "workspaces",
        "saas_users",
        "workspace_memberships",
        "brand_projects",
        "intake_responses",
        "action_queue",
        "approval_requests",
        "audit_logs",
    )
    return {table: int(conn.execute(f"select count(*) from {table}").fetchone()[0]) for table in tables}


def load_sample_brand(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {
            "brand": {"name": "Demo Brand", "aliases": []},
            "market": "unknown",
            "target_queries": ["best demo brand"],
            "competitors": [{"name": "Competitor"}],
            "products": [],
            "website": "https://example.com",
        }
    parsed = _parse_sample_yaml(path.read_text(encoding="utf-8"))
    brand_info = parsed.get("brand", {})
    brand_name = brand_info.get("name_cn") or brand_info.get("name_en") or brand_info.get("name") or "Demo Brand"
    aliases = [item for item in (brand_info.get("name_en"), brand_info.get("name_cn")) if item and item != brand_name]
    description = brand_info.get("description", "")
    if description in {"|", ">"}:
        description = ""
    return {
        "brand": {"name": brand_name, "aliases": aliases},
        "tagline": brand_info.get("tagline") or brand_info.get("tagline_cn") or "",
        "description": description,
        "website": parsed.get("assets", {}).get("website", "https://example.com"),
        "products": parsed.get("product", {}).get("list", []),
        "market": parsed.get("audience", {}).get("market", "unknown"),
        "target_queries": parsed.get("target_queries", []),
        "competitors": parsed.get("competitors", []),
    }


def governance_check(registry: Path, *, json_output: bool, enforce_implemented: bool) -> int:
    sys.path.insert(0, str(REPO_ROOT))
    from governance.check_governance import GovernanceChecker, load_registry, print_human

    try:
        payload = load_registry(registry)
    except (OSError, json.JSONDecodeError) as exc:
        print(f"Failed to load governance registry: {exc}", file=sys.stderr)
        return 1

    checker = GovernanceChecker(payload, enforce_implemented=enforce_implemented)
    checker.check()
    summary = checker.summary()
    if json_output:
        print(json.dumps(summary, ensure_ascii=False, indent=2))
    else:
        print_human(summary)
    return 0 if summary["passed"] else 1


def load_candidate_source_snapshots(path: Path | None) -> tuple[SourceSnapshot, ...]:
    if path is None or not path.exists():
        return ()
    payload = json.loads(path.read_text(encoding="utf-8"))
    raw_items = payload.get("sources", payload) if isinstance(payload, dict) else payload
    if not isinstance(raw_items, list):
        return ()
    snapshots: list[SourceSnapshot] = []
    for item in raw_items:
        if not isinstance(item, dict) or not item.get("url"):
            continue
        snapshots.append(
            SourceSnapshot(
                url=str(item.get("url")),
                title=str(item.get("title") or ""),
                text=str(item.get("text") or item.get("content") or ""),
                source_id=str(item.get("source_id") or item.get("id") or ""),
                source_kind=str(item.get("source_kind") or item.get("kind") or "unknown"),
                owner=str(item.get("owner") or item.get("source_owner") or "unknown"),  # type: ignore[arg-type]
            )
        )
    return tuple(snapshots)


def _load_json_file(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    payload = json.loads(path.read_text(encoding="utf-8"))
    return payload if isinstance(payload, dict) else {}


def _active_account_ids_by_platform(path: Path | None) -> dict[str, tuple[str, ...]]:
    if not path:
        return {}
    by_platform: dict[str, list[str]] = {}
    for account in load_account_pool(path):
        if account.status not in {"active", "ready"}:
            continue
        by_platform.setdefault(account.platform, []).append(account.account_id)
    return {platform: tuple(sorted(account_ids)) for platform, account_ids in sorted(by_platform.items())}


def _parse_sample_yaml(text: str) -> dict[str, Any]:
    """Tiny parser for the repository's sample-brand.yaml shape."""

    result: dict[str, Any] = {}
    section: str | None = None
    list_key: str | None = None
    current_item: dict[str, Any] | None = None

    for raw_line in text.splitlines():
        if not raw_line.strip() or raw_line.lstrip().startswith("#"):
            continue
        indent = len(raw_line) - len(raw_line.lstrip(" "))
        line = raw_line.strip()
        if indent == 0 and line.endswith(":"):
            section = line[:-1]
            result.setdefault(section, {})
            list_key = None
            current_item = None
            continue
        if section is None:
            continue
        target = result[section]
        if indent == 2 and line.endswith(":"):
            list_key = line[:-1]
            target[list_key] = []
            current_item = None
            continue
        if indent == 2 and line.startswith("- "):
            if not isinstance(target, list):
                result[section] = []
                target = result[section]
            item_text = line[2:]
            if ": " in item_text:
                key, value = item_text.split(": ", 1)
                current_item = {key: _strip_yaml_value(value)}
                target.append(current_item)
            else:
                target.append(_strip_yaml_value(item_text))
                current_item = None
            continue
        if indent == 4 and current_item is not None and isinstance(result.get(section), list) and ": " in line:
            key, value = line.split(": ", 1)
            current_item[key] = _strip_yaml_value(value)
            continue
        if indent == 2 and ": " in line:
            key, value = line.split(": ", 1)
            target[key] = _strip_yaml_value(value)
            continue
        if indent == 4 and line.startswith("- "):
            if list_key is None:
                continue
            item_text = line[2:]
            if ": " in item_text:
                key, value = item_text.split(": ", 1)
                current_item = {key: _strip_yaml_value(value)}
                target[list_key].append(current_item)
            else:
                target[list_key].append(_strip_yaml_value(item_text))
                current_item = None
            continue
        if indent == 6 and current_item is not None and ": " in line:
            key, value = line.split(": ", 1)
            current_item[key] = _strip_yaml_value(value)

    return result


def _strip_yaml_value(value: str) -> str:
    cleaned = value.strip()
    if len(cleaned) >= 2 and cleaned[0] == cleaned[-1] and cleaned[0] in {"'", '"'}:
        return cleaned[1:-1]
    return cleaned


if __name__ == "__main__":
    raise SystemExit(main())
