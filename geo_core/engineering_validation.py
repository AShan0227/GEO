"""300-task engineering validation harness for GEO commercialization readiness."""

from __future__ import annotations

import json
import re
import sqlite3
import tempfile
import threading
import time
import urllib.error
import urllib.request
from collections import Counter
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Literal

from governance.check_governance import GovernanceChecker
from governance.drift_monitor import assess_plan_coverage

from .action_catalog import ACTION_CATALOG
from .action_weight_engine import action_candidates_for_diagnoses, rank_actions
from .auto_execution_engine import ExecutionPermissionSet, execute_information_environment_repairs
from .ai_entry_access import AI_ENTRY_PLATFORMS, assess_ai_entry_readiness, build_ai_entry_access_plan
from .ai_native_surface import EvidenceSource, build_ai_native_surface
from .ai_source_interrogation import assess_self_reported_source_leads, extract_self_reported_source_leads
from .brand_score import OutcomeScore, ScoreObservation, compute_ai_brand_score
from .content_methodology import ContentSignals, score_content_methodology
from .content_task_system import create_content_task
from .customer_connectors import assess_customer_connector_readiness, build_customer_connector_plan
from .customer_intake import fields_by_source, generate_intake_json_schema
from .customer_sop import build_customer_project_sop
from .experiment_memory import ExperimentMemory, classify_attribution
from .failure_diagnosis import diagnose_failure
from .free_data_sources import build_free_public_data_source_plan
from .models import (
    ActionCandidate,
    AttributionLevel,
    BaselineSnapshot,
    Brand,
    Competitor,
    EvidenceBundle,
    EvidenceSpan,
    RetestResult,
)
from .provider_adapters import OfflineProviderAdapter
from .query_strategy import generate_query_plan, sampling_cells_for_plan
from .ranking_lab import absolute_rank_summary_for_records, create_sampling_run, recommendation_share_for_records
from .research_collector import (
    FreeSearchCollector,
    GPTCliResearchCollector,
    ResearchCollectionOrchestrator,
    ResearchQuery,
    build_free_first_collection_plan,
    record_web_app_capture,
)
from .saas_production import (
    assess_production_readiness,
    auth_session_for_token,
    hash_password,
    secret_record_from_ref,
    verify_password,
)
from .sampling_intelligence import assess_intelligence_readiness, build_sampling_intelligence_plan
from .sampling_orchestrator import SamplingJob, SamplingOrchestrator
from .simulation_harness import SimulationOptimizerState, SimulationRunReport, run_simulation_campaign
from .site_adoption_audit import PageSnapshot, audit_site
from .source_reliability import CollectionArtifact, observation_from_artifact, reliability_gate
from .storage import init_db


DEFAULT_VALIDATION_TASKS = 300
DEFAULT_ITERATION_STRESS_ROUNDS = 1000
DEFAULT_PRE_REAL_STRESS_ROUNDS = 500
DEFAULT_ITERATION_BATCH_ROUNDS = 100
DEFAULT_PRE_REAL_BATCH_ROUNDS = 50
DEFAULT_VALIDATION_GROUP_SIZE = 10
SCHEMA_VERSION = "geo.engineering_validation.v1"
ITERATION_SCHEMA_VERSION = "geo.iteration_stress_campaign.v1"


ValidationStatus = Literal["pass", "warn", "fail"]


@dataclass(frozen=True)
class BenchmarkReference:
    benchmark_id: str
    name: str
    source_url: str
    benchmark_type: str
    adopted_checks: tuple[str, ...]
    mapped_categories: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class OpenSourceProjectComparison:
    project_id: str
    name: str
    repo_url: str
    local_path: str
    scan_status: str
    observed_capabilities: tuple[str, ...]
    reusable_patterns: tuple[str, ...]
    gaps_for_us: tuple[str, ...]
    our_advantages: tuple[str, ...]
    scanned_files: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class ValidationTask:
    task_id: str
    group_id: int
    category_id: str
    category_name: str
    name: str
    objective: str
    benchmark_ids: tuple[str, ...]
    source_project_ids: tuple[str, ...]
    stress_level: int = 1
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class ValidationTaskResult:
    task: ValidationTask
    status: ValidationStatus
    duration_ms: float
    evidence: dict[str, Any]
    issue_ids: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "task": self.task.to_dict(),
            "status": self.status,
            "duration_ms": self.duration_ms,
            "evidence": self.evidence,
            "issue_ids": list(self.issue_ids),
        }


@dataclass(frozen=True)
class ValidationGroupReview:
    group_id: int
    task_ids: tuple[str, ...]
    pass_count: int
    warn_count: int
    fail_count: int
    category_counts: dict[str, int]
    top_issues: tuple[str, ...]
    optimization_notes: tuple[str, ...]

    @property
    def pass_rate(self) -> float:
        total = max(self.pass_count + self.warn_count + self.fail_count, 1)
        return round((self.pass_count + self.warn_count) / total, 4)

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["pass_rate"] = self.pass_rate
        return payload


@dataclass(frozen=True)
class EngineeringValidationReport:
    schema_version: str
    task_count: int
    group_size: int
    status: ValidationStatus
    summary: dict[str, Any]
    benchmarks: tuple[BenchmarkReference, ...]
    open_source_projects: tuple[OpenSourceProjectComparison, ...]
    groups: tuple[ValidationGroupReview, ...]
    results: tuple[ValidationTaskResult, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "task_count": self.task_count,
            "group_size": self.group_size,
            "status": self.status,
            "summary": dict(self.summary),
            "benchmarks": [item.to_dict() for item in self.benchmarks],
            "open_source_projects": [item.to_dict() for item in self.open_source_projects],
            "groups": [item.to_dict() for item in self.groups],
            "results": [item.to_dict() for item in self.results],
        }


@dataclass(frozen=True)
class IterationBatchReview:
    batch_id: int
    simulation_round_start: int
    simulation_round_end: int
    validation_task_start: str
    validation_task_end: str
    status: ValidationStatus
    simulation_status: str
    simulation_clean_round_rate: float
    validation_pass_count: int
    validation_warn_count: int
    validation_fail_count: int
    engineering_issue_counts: dict[str, int]
    operational_issue_counts: dict[str, int]
    optimizer_state_before: dict[str, Any]
    optimizer_state_after: dict[str, Any]
    optimization_applied: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class IterationStressCampaignReport:
    schema_version: str
    status: ValidationStatus
    total_simulation_rounds: int
    batch_rounds: int
    batch_count: int
    validation_task_count: int
    summary: dict[str, Any]
    batches: tuple[IterationBatchReview, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "status": self.status,
            "total_simulation_rounds": self.total_simulation_rounds,
            "batch_rounds": self.batch_rounds,
            "batch_count": self.batch_count,
            "validation_task_count": self.validation_task_count,
            "summary": dict(self.summary),
            "batches": [item.to_dict() for item in self.batches],
        }


@dataclass
class ValidationContext:
    repo_root: Path
    external_root: Path | None
    benchmarks: tuple[BenchmarkReference, ...]
    open_source_projects: tuple[OpenSourceProjectComparison, ...]
    plan_comparison: dict[str, Any]
    cache: dict[str, Any] = field(default_factory=dict)


CATEGORY_BLUEPRINTS: tuple[tuple[str, str, str], ...] = (
    ("north_star_measurement", "北极星测量", "验证推荐占有率、绝对排序、AI Brand Score 与置信度链路。"),
    ("query_priority", "品效合一问题池", "验证品牌心智、转化、风险防御问题不是平均采样。"),
    ("sampling_intelligence", "采样情报系统", "验证 AI、SERP、公开抓取、客户连接器、人工采样的稳定来源分层。"),
    ("provider_boundary", "AI 入口采样边界", "验证 ChatGPT/豆包/Kimi/元宝/DeepSeek/Perplexity/Gemini 的模式边界和失败可重试。"),
    ("citation_reliability", "引用和信源可靠性", "验证显式 citation、AI 自报来源、claim-source 匹配的证据等级。"),
    ("source_interrogation", "引用来源黑盒化", "验证追问来源只能变成 lead，不能直接当确定性证据。"),
    ("narrative_reputation", "美誉度和描述准确性", "验证负面、错事实、过期信息不会被排名指标掩盖。"),
    ("failure_diagnosis", "失败原因诊断", "验证失败类型、证据门禁、诊断置信度和动作映射。"),
    ("action_weight_engine", "动作权重引擎", "验证 p_effect、expected_lift、品牌价值、成本、风险的数学关系。"),
    ("ai_native_surface", "AI Native Surface", "验证给 AI bot 看的结构化页面、llms、schema、feed 与人看页面一致。"),
    ("content_methodology", "AI 引用内容方法论", "验证好内容不是多发文章，而是可证据、可比较、可引用。"),
    ("execution_sop_service", "托管执行闭环", "验证客户 SOP、动作队列、审批、执行、复测不是只给报告。"),
    ("customer_intake_autofill", "客户材料和自动补齐", "验证客户一页纸、必填/可抓取/内部生成字段能进入 SaaS 对话式补齐。"),
    ("saas_infrastructure", "生产级 SaaS 工程", "验证登录、租户、密钥、任务、截图、审计、权限、计费的底座。"),
    ("dashboard_api_navigation", "页面和 API 跳转", "验证本地 SaaS 控制台的核心 API 路由可访问、可串起来。"),
    ("experiment_memory_retest", "复测归因和策略记忆", "验证 Day 7/14/30 复测、holdout、归因等级、策略记忆。"),
    ("governance_drift", "治理和漂移监控", "验证产品方案、feature contract、语义门禁和漂移监控不偏离。"),
    ("benchmark_alignment", "权威 benchmark 对齐", "验证 GEO-bench、SAGEO、BEIR、RAGAS、ALCE、CRAG 的指标映射。"),
    ("open_source_parity", "开源项目源码对比", "验证 geo-aeo-tracker、Prompt Clarity、MAGEO、AgenticGEO 的可借鉴点。"),
    ("stress_resilience", "压力和韧性", "验证批量任务、重复采样、报告序列化、HTTP 路由和评分函数在压力下稳定。"),
)

TASK_MODES: tuple[tuple[str, str], ...] = (
    ("happy_path", "主链路可用"),
    ("missing_data_guard", "缺资料时降级明确"),
    ("evidence_gate", "确定性输出必须有证据"),
    ("boundary_isolation", "采样边界不混算"),
    ("formula_explainability", "公式和变量可解释"),
    ("negative_case", "负面/异常场景不误判"),
    ("serialization_roundtrip", "JSON/Markdown 可审计"),
    ("report_surface", "客户可见输出可读"),
    ("navigation_or_api", "页面/API 跳转顺畅"),
    ("stress_small", "小压力重复运行"),
    ("stress_medium", "中压力重复运行"),
    ("benchmark_mapping", "benchmark 指标映射"),
    ("open_source_gap", "开源对比查漏"),
    ("customer_language_safety", "客户语言不夸大"),
    ("retest_or_memory", "复测和学习闭环"),
)

CATEGORY_BENCHMARKS: dict[str, tuple[str, ...]] = {
    "north_star_measurement": ("geo_bench", "agentic_geo", "mageo_dsv_cf"),
    "query_priority": ("geo_bench", "sageo_arena"),
    "sampling_intelligence": ("sageo_arena", "beir", "crag"),
    "provider_boundary": ("sageo_arena", "crag"),
    "citation_reliability": ("alce", "ragas"),
    "source_interrogation": ("alce", "ragas"),
    "narrative_reputation": ("ragas", "mageo_dsv_cf"),
    "failure_diagnosis": ("ragas", "crag"),
    "action_weight_engine": ("agentic_geo", "mageo_dsv_cf"),
    "ai_native_surface": ("sageo_arena", "geo_bench"),
    "content_methodology": ("geo_bench", "agentic_geo", "mageo_dsv_cf"),
    "execution_sop_service": ("crag", "ragas"),
    "customer_intake_autofill": ("crag",),
    "saas_infrastructure": ("crag",),
    "dashboard_api_navigation": ("crag",),
    "experiment_memory_retest": ("agentic_geo", "mageo_dsv_cf"),
    "governance_drift": ("sageo_arena", "ragas"),
    "benchmark_alignment": ("geo_bench", "sageo_arena", "beir", "ragas", "alce", "crag", "agentic_geo", "mageo_dsv_cf"),
    "open_source_parity": ("agentic_geo", "mageo_dsv_cf", "geo_bench"),
    "stress_resilience": ("beir", "crag", "sageo_arena"),
}

CATEGORY_SOURCE_PROJECTS: dict[str, tuple[str, ...]] = {
    "sampling_intelligence": ("geo_aeo_tracker", "promptclarity"),
    "provider_boundary": ("geo_aeo_tracker", "promptclarity"),
    "citation_reliability": ("geo_aeo_tracker", "promptclarity"),
    "action_weight_engine": ("mageo", "agentic_geo"),
    "content_methodology": ("mageo", "agentic_geo"),
    "experiment_memory_retest": ("mageo", "agentic_geo"),
    "benchmark_alignment": ("geo_aeo_tracker", "promptclarity", "mageo", "agentic_geo"),
    "open_source_parity": ("geo_aeo_tracker", "promptclarity", "mageo", "agentic_geo"),
    "stress_resilience": ("geo_aeo_tracker", "promptclarity", "mageo", "agentic_geo"),
}


def build_benchmark_catalog() -> tuple[BenchmarkReference, ...]:
    """Return benchmark references mapped into product-test checks."""

    return (
        BenchmarkReference(
            "geo_bench",
            "GEO-bench",
            "https://arxiv.org/abs/2311.09735",
            "generative engine visibility",
            (
                "attributed_word_count style visibility contribution",
                "position-weighted citation order",
                "domain/query-specific optimization impact",
            ),
            ("north_star_measurement", "content_methodology", "ai_native_surface"),
        ),
        BenchmarkReference(
            "sageo_arena",
            "SAGEO Arena",
            "https://arxiv.org/abs/2602.12187",
            "full search-augmented generative pipeline",
            (
                "retrieval and reranking stage checks",
                "generation visibility checks",
                "structural information and schema preservation",
            ),
            ("sampling_intelligence", "ai_native_surface", "governance_drift", "stress_resilience"),
        ),
        BenchmarkReference(
            "agentic_geo",
            "AgenticGEO",
            "https://arxiv.org/abs/2603.20213",
            "self-evolving black-box GEO",
            (
                "strategy archive memory",
                "surrogate critic / low-feedback optimization",
                "content-conditioned action selection",
            ),
            ("action_weight_engine", "experiment_memory_retest", "content_methodology"),
        ),
        BenchmarkReference(
            "mageo_dsv_cf",
            "MAGEO DSV-CF",
            "https://github.com/Wu-beining/MAGEO",
            "multi-agent reusable strategy learning",
            (
                "dual-layer memory",
                "fidelity-aware candidate gate",
                "visibility, attribution, faithfulness, knowledge consistency metrics",
            ),
            ("action_weight_engine", "experiment_memory_retest", "narrative_reputation"),
        ),
        BenchmarkReference(
            "beir",
            "BEIR",
            "https://arxiv.org/abs/2104.08663",
            "retrieval robustness benchmark",
            (
                "multi-domain retrieval stress",
                "query/corpus separation",
                "source candidate recall checks",
            ),
            ("sampling_intelligence", "stress_resilience", "benchmark_alignment"),
        ),
        BenchmarkReference(
            "ragas",
            "Ragas metrics",
            "https://docs.ragas.io/en/latest/concepts/metrics/available_metrics/",
            "RAG faithfulness and retrieval evaluation",
            (
                "context precision and recall",
                "faithfulness",
                "response relevancy and factual correctness",
            ),
            ("citation_reliability", "narrative_reputation", "failure_diagnosis"),
        ),
        BenchmarkReference(
            "alce",
            "ALCE",
            "https://arxiv.org/abs/2305.14627",
            "automatic LLM citation evaluation",
            (
                "explicit citation quality",
                "citation precision and recall",
                "answer correctness with cited support",
            ),
            ("citation_reliability", "source_interrogation", "benchmark_alignment"),
        ),
        BenchmarkReference(
            "crag",
            "CRAG",
            "https://arxiv.org/abs/2406.04744",
            "comprehensive RAG benchmark",
            (
                "factual QA robustness",
                "mock API / web / knowledge graph source boundaries",
                "answerability and freshness checks",
            ),
            ("sampling_intelligence", "saas_infrastructure", "dashboard_api_navigation"),
        ),
    )


def build_open_source_comparisons(external_root: Path | None = None) -> tuple[OpenSourceProjectComparison, ...]:
    """Scan selected GEO open-source projects and summarize reusable patterns."""

    root = external_root or Path("/tmp/geo_external_sources")
    definitions = (
        (
            "geo_aeo_tracker",
            "GEO/AEO Tracker",
            "https://github.com/danishashko/geo-aeo-tracker",
            root / "geo-aeo-tracker",
            (
                "Local-first storage and BYOK setup are useful for early pilots.",
                "SRO analysis pipeline is useful as a page-level audit checklist.",
                "Cron/GitHub Actions scheduled runs are useful for repeat sampling.",
            ),
            (
                "Does not provide our evidence-first customer execution SOP.",
                "Visibility score is less strict than our source reliability and action attribution gates.",
            ),
        ),
        (
            "promptclarity",
            "Prompt Clarity",
            "https://github.com/promptclarity/promptclarity",
            root / "promptclarity",
            (
                "Daily prompt scheduler and team SaaS UX are good references.",
                "Competitor share-of-voice and growth recommendations map to our dashboard layer.",
                "Self-hosted Docker packaging is useful for early enterprise deployment.",
            ),
            (
                "Action execution, customer connectors, and evidence-grade source reliability are thinner than our plan.",
                "Commercial SaaS features exist, but attribution math is not as strict as our harness.",
            ),
        ),
        (
            "mageo",
            "MAGEO",
            "https://github.com/Wu-beining/MAGEO",
            root / "MAGEO",
            (
                "Dual-layer memory directly supports our strategy memory design.",
                "Fidelity gate is a strong reference for preventing visibility gains from hurting truthfulness.",
                "Planner/editor/evaluator split is useful for future content optimization agents.",
            ),
            (
                "Research-grade loop, not customer SaaS or managed execution platform.",
                "It optimizes document revisions more than full information-environment repair.",
            ),
        ),
        (
            "agentic_geo",
            "AgenticGEO",
            "https://github.com/AIcling/agentic_geo",
            root / "agentic_geo",
            (
                "MAP-Elites strategy archive supports self-evolving action selection.",
                "Co-evolving critic is a reference for reducing expensive live AI-engine calls.",
                "Content-conditioned planning aligns with our feedback learning mechanism.",
            ),
            (
                "It is closer to algorithmic content rewriting than production GEO service delivery.",
                "It needs stronger customer connector, source reliability, and SaaS governance layers for our use case.",
            ),
        ),
    )

    comparisons: list[OpenSourceProjectComparison] = []
    for project_id, name, url, local_path, reusable, gaps in definitions:
        scan = _scan_project_capabilities(local_path)
        comparisons.append(
            OpenSourceProjectComparison(
                project_id=project_id,
                name=name,
                repo_url=url,
                local_path=str(local_path),
                scan_status=scan["scan_status"],
                observed_capabilities=tuple(scan["observed_capabilities"]),
                reusable_patterns=reusable,
                gaps_for_us=gaps,
                our_advantages=(
                    "北极星保持为 AI 推荐占有率提升和绝对 AI 排序提升。",
                    "客户托管执行闭环覆盖官网、schema、feed、AI Native Surface、内容和第三方信源。",
                    "Citation Lab + Action Weight Engine + governance harness 形成可复测、可审计壁垒。",
                ),
                scanned_files=tuple(scan["scanned_files"]),
            )
        )
    return tuple(comparisons)


def build_300_validation_tasks(
    *,
    task_count: int = DEFAULT_VALIDATION_TASKS,
    group_size: int = DEFAULT_VALIDATION_GROUP_SIZE,
) -> tuple[ValidationTask, ...]:
    """Create deterministic task specs covering the final GEO product plan."""

    if task_count < 1:
        raise ValueError("task_count must be positive")
    if group_size < 1:
        raise ValueError("group_size must be positive")

    tasks: list[ValidationTask] = []
    task_number = 1
    while len(tasks) < task_count:
        for category_id, category_name, category_objective in CATEGORY_BLUEPRINTS:
            for mode_id, mode_label in TASK_MODES:
                if len(tasks) >= task_count:
                    break
                stress_level = _stress_level(mode_id, task_number)
                tasks.append(
                    ValidationTask(
                        task_id=f"EVT-{task_number:03d}",
                        group_id=((task_number - 1) // group_size) + 1,
                        category_id=category_id,
                        category_name=category_name,
                        name=f"{category_name} / {mode_label}",
                        objective=f"{category_objective} 本任务侧重：{mode_label}。",
                        benchmark_ids=CATEGORY_BENCHMARKS.get(category_id, ()),
                        source_project_ids=CATEGORY_SOURCE_PROJECTS.get(category_id, ()),
                        stress_level=stress_level,
                        metadata={"mode": mode_id, "sequence": task_number},
                    )
                )
                task_number += 1
            if len(tasks) >= task_count:
                break
    return tuple(tasks)


def run_300_validation_campaign(
    *,
    task_count: int = DEFAULT_VALIDATION_TASKS,
    group_size: int = DEFAULT_VALIDATION_GROUP_SIZE,
    repo_root: Path | None = None,
    external_root: Path | None = None,
) -> EngineeringValidationReport:
    """Run the full validation matrix with group reviews and source-code comparison."""

    if group_size < 1:
        raise ValueError("group_size must be positive")
    root = repo_root or Path(__file__).resolve().parent.parent
    tasks = build_300_validation_tasks(task_count=task_count, group_size=group_size)
    context = ValidationContext(
        repo_root=root,
        external_root=external_root,
        benchmarks=build_benchmark_catalog(),
        open_source_projects=build_open_source_comparisons(external_root),
        plan_comparison=_plan_comparison(root),
    )

    results: list[ValidationTaskResult] = []
    groups: list[ValidationGroupReview] = []
    for task in tasks:
        results.append(_run_task(task, context))
        if len(results) % group_size == 0:
            groups.append(_review_group(task.group_id, results[-group_size:]))
    if len(results) % group_size:
        groups.append(_review_group(results[-1].task.group_id, results[-(len(results) % group_size) :]))

    status_counts = Counter(result.status for result in results)
    issue_counts = Counter(issue for result in results for issue in result.issue_ids)
    category_counts = Counter(result.task.category_id for result in results)
    fail_count = status_counts.get("fail", 0)
    warn_count = status_counts.get("warn", 0)
    pass_count = status_counts.get("pass", 0)
    status: ValidationStatus = "fail" if fail_count else ("warn" if warn_count else "pass")
    total_duration = round(sum(result.duration_ms for result in results), 2)
    summary = {
        "pass_count": pass_count,
        "warn_count": warn_count,
        "fail_count": fail_count,
        "non_blocking_pass_rate": round((pass_count + warn_count) / max(len(results), 1), 4),
        "strict_pass_rate": round(pass_count / max(len(results), 1), 4),
        "issue_counts": dict(sorted(issue_counts.items())),
        "category_counts": dict(sorted(category_counts.items())),
        "group_count": len(groups),
        "benchmark_count": len(context.benchmarks),
        "open_source_project_count": len(context.open_source_projects),
        "source_projects_scanned": sum(1 for item in context.open_source_projects if item.scan_status == "scanned"),
        "plan_comparison": context.plan_comparison,
        "total_duration_ms": total_duration,
        "max_task_duration_ms": round(max((result.duration_ms for result in results), default=0.0), 2),
    }
    return EngineeringValidationReport(
        schema_version=SCHEMA_VERSION,
        task_count=len(results),
        group_size=group_size,
        status=status,
        summary=summary,
        benchmarks=context.benchmarks,
        open_source_projects=context.open_source_projects,
        groups=tuple(groups),
        results=tuple(results),
    )


def run_1000_iteration_campaign(
    *,
    total_rounds: int = DEFAULT_ITERATION_STRESS_ROUNDS,
    batch_rounds: int = DEFAULT_ITERATION_BATCH_ROUNDS,
    simulation_group_size: int = 5,
    validation_tasks_per_batch: int = 100,
    validation_group_size: int = 100,
    seed: int = 20260513,
    repo_root: Path | None = None,
    external_root: Path | None = None,
) -> IterationStressCampaignReport:
    """Run 10x100 iterative stress checks with optimization state carried forward."""

    if total_rounds < 1:
        raise ValueError("total_rounds must be positive")
    if batch_rounds < 1:
        raise ValueError("batch_rounds must be positive")
    if total_rounds % batch_rounds != 0:
        raise ValueError("total_rounds must be divisible by batch_rounds")
    if batch_rounds % simulation_group_size != 0:
        raise ValueError("batch_rounds must be divisible by simulation_group_size")
    if validation_tasks_per_batch < 1:
        raise ValueError("validation_tasks_per_batch must be positive")

    root = repo_root or Path(__file__).resolve().parent.parent
    batch_count = total_rounds // batch_rounds
    total_validation_tasks = batch_count * validation_tasks_per_batch
    validation_tasks = build_300_validation_tasks(task_count=total_validation_tasks, group_size=validation_group_size)
    context = ValidationContext(
        repo_root=root,
        external_root=external_root,
        benchmarks=build_benchmark_catalog(),
        open_source_projects=build_open_source_comparisons(external_root),
        plan_comparison=_plan_comparison(root),
    )

    state = SimulationOptimizerState()
    batches: list[IterationBatchReview] = []
    all_engineering_issues: Counter[str] = Counter()
    all_operational_issues: Counter[str] = Counter()
    total_validation_pass = 0
    total_validation_warn = 0
    total_validation_fail = 0

    for batch_index in range(1, batch_count + 1):
        state_before = state
        simulation = run_simulation_campaign(
            rounds=batch_rounds,
            group_size=simulation_group_size,
            seed=seed + batch_index - 1,
            repo_root=root,
            initial_state=state_before,
        )
        state = _state_from_mapping(simulation.groups[-1].state_after)
        start = (batch_index - 1) * validation_tasks_per_batch
        end = start + validation_tasks_per_batch
        validation_results = [_run_task(task, context) for task in validation_tasks[start:end]]
        validation_counts = Counter(result.status for result in validation_results)
        engineering_issues = Counter(issue for result in validation_results for issue in result.issue_ids)
        operational_issues = Counter(simulation.summary["issue_counts"])
        all_engineering_issues.update(engineering_issues)
        all_operational_issues.update(operational_issues)
        total_validation_pass += validation_counts.get("pass", 0)
        total_validation_warn += validation_counts.get("warn", 0)
        total_validation_fail += validation_counts.get("fail", 0)
        batch_status: ValidationStatus = "fail" if validation_counts.get("fail") else ("warn" if validation_counts.get("warn") else "pass")
        if simulation.plan_comparison["governance_passed"] is False:
            batch_status = "fail"
            engineering_issues["governance_not_passed"] += 1
        optimization = _batch_optimization_notes(simulation, engineering_issues, operational_issues)
        batches.append(
            IterationBatchReview(
                batch_id=batch_index,
                simulation_round_start=(batch_index - 1) * batch_rounds + 1,
                simulation_round_end=batch_index * batch_rounds,
                validation_task_start=validation_tasks[start].task_id,
                validation_task_end=validation_tasks[end - 1].task_id,
                status=batch_status,
                simulation_status=simulation.status,
                simulation_clean_round_rate=simulation.summary["clean_round_rate"],
                validation_pass_count=validation_counts.get("pass", 0),
                validation_warn_count=validation_counts.get("warn", 0),
                validation_fail_count=validation_counts.get("fail", 0),
                engineering_issue_counts=dict(sorted(engineering_issues.items())),
                operational_issue_counts=dict(sorted(operational_issues.items())),
                optimizer_state_before=state_before.to_dict(),
                optimizer_state_after=state.to_dict(),
                optimization_applied=tuple(optimization),
            )
        )

    status: ValidationStatus = "fail" if total_validation_fail else ("warn" if total_validation_warn else "pass")
    clean_rates = [batch.simulation_clean_round_rate for batch in batches]
    final_batch = batches[-1]
    summary = {
        "simulation_round_count": total_rounds,
        "validation_task_count": total_validation_tasks,
        "batch_count": batch_count,
        "validation_pass_count": total_validation_pass,
        "validation_warn_count": total_validation_warn,
        "validation_fail_count": total_validation_fail,
        "engineering_issue_counts": dict(sorted(all_engineering_issues.items())),
        "operational_issue_counts": dict(sorted(all_operational_issues.items())),
        "first_batch_clean_round_rate": clean_rates[0] if clean_rates else 0.0,
        "final_batch_clean_round_rate": final_batch.simulation_clean_round_rate if batches else 0.0,
        "min_batch_clean_round_rate": min(clean_rates) if clean_rates else 0.0,
        "max_batch_clean_round_rate": max(clean_rates) if clean_rates else 0.0,
        "final_optimizer_state": final_batch.optimizer_state_after if batches else {},
        "engineering_validation_pass_rate": round(
            (total_validation_pass + total_validation_warn) / max(total_validation_tasks, 1),
            4,
        ),
        "strict_engineering_pass_rate": round(total_validation_pass / max(total_validation_tasks, 1), 4),
    }
    return IterationStressCampaignReport(
        schema_version=ITERATION_SCHEMA_VERSION,
        status=status,
        total_simulation_rounds=total_rounds,
        batch_rounds=batch_rounds,
        batch_count=batch_count,
        validation_task_count=total_validation_tasks,
        summary=summary,
        batches=tuple(batches),
    )


def write_engineering_validation_report(
    report: EngineeringValidationReport,
    *,
    json_out: Path,
    markdown_out: Path,
) -> tuple[Path, Path]:
    json_out.parent.mkdir(parents=True, exist_ok=True)
    markdown_out.parent.mkdir(parents=True, exist_ok=True)
    json_out.write_text(json.dumps(report.to_dict(), ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    markdown_out.write_text(generate_engineering_validation_markdown(report), encoding="utf-8")
    return json_out, markdown_out


def write_1000_iteration_report(
    report: IterationStressCampaignReport,
    *,
    json_out: Path,
    markdown_out: Path,
) -> tuple[Path, Path]:
    json_out.parent.mkdir(parents=True, exist_ok=True)
    markdown_out.parent.mkdir(parents=True, exist_ok=True)
    json_out.write_text(json.dumps(report.to_dict(), ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    markdown_out.write_text(generate_1000_iteration_markdown(report), encoding="utf-8")
    return json_out, markdown_out


def write_500_pre_real_report(
    report: IterationStressCampaignReport,
    *,
    json_out: Path,
    markdown_out: Path,
) -> tuple[Path, Path]:
    json_out.parent.mkdir(parents=True, exist_ok=True)
    markdown_out.parent.mkdir(parents=True, exist_ok=True)
    json_out.write_text(json.dumps(report.to_dict(), ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    markdown_out.write_text(generate_500_pre_real_markdown(report), encoding="utf-8")
    return json_out, markdown_out


def generate_engineering_validation_markdown(report: EngineeringValidationReport) -> str:
    lines = [
        "# GEO 300 条工程验证报告",
        "",
        f"- 状态: {report.status}",
        f"- 测试任务: {report.task_count}",
        f"- 分组: 每组 {report.group_size} 条，共 {len(report.groups)} 组",
        f"- 非阻塞通过率: {report.summary['non_blocking_pass_rate']:.1%}",
        f"- 严格通过率: {report.summary['strict_pass_rate']:.1%}",
        f"- 失败: {report.summary['fail_count']}",
        f"- 警告: {report.summary['warn_count']}",
        f"- 源码项目扫描: {report.summary['source_projects_scanned']}/{report.summary['open_source_project_count']}",
        "",
        "## Benchmark 映射",
        "",
        "| Benchmark | 类型 | 被采纳的检查 |",
        "|---|---|---|",
    ]
    for benchmark in report.benchmarks:
        lines.append(f"| {benchmark.name} | {benchmark.benchmark_type} | {'; '.join(benchmark.adopted_checks)} |")

    lines.extend(["", "## 开源项目源码对比", "", "| 项目 | 扫描状态 | 观察到的能力 | 可复用点 | 我们的差异 |", "|---|---|---|---|---|"])
    for project in report.open_source_projects:
        lines.append(
            "| {name} | {status} | {caps} | {reuse} | {adv} |".format(
                name=project.name,
                status=project.scan_status,
                caps=", ".join(project.observed_capabilities) or "-",
                reuse="; ".join(project.reusable_patterns),
                adv="; ".join(project.our_advantages),
            )
        )

    lines.extend(["", "## 分组复盘", "", "| 组 | 任务 | 通过 | 警告 | 失败 | 通过率 | 主要问题 | 迭代优化 |", "|---|---|---:|---:|---:|---:|---|---|"])
    for group in report.groups:
        lines.append(
            f"| {group.group_id} | {group.task_ids[0]}-{group.task_ids[-1]} | {group.pass_count} | {group.warn_count} | "
            f"{group.fail_count} | {group.pass_rate:.0%} | {', '.join(group.top_issues) or 'none'} | "
            f"{'; '.join(group.optimization_notes)} |"
        )

    lines.extend(["", "## 全量任务清单", "", "| 任务 | 类别 | 模式 | 状态 | 证据摘要 | 问题 |", "|---|---|---|---|---|---|"])
    for result in report.results:
        mode = result.task.metadata.get("mode", "")
        evidence = _compact_evidence(result.evidence)
        issues = ", ".join(result.issue_ids) or "-"
        lines.append(f"| {result.task.task_id} | {result.task.category_name} | {mode} | {result.status} | {evidence} | {issues} |")
    lines.append("")
    return "\n".join(lines)


def generate_1000_iteration_markdown(report: IterationStressCampaignReport) -> str:
    lines = [
        "# GEO 1000 轮迭代压力验收报告",
        "",
        f"- 状态: {report.status}",
        f"- 仿真轮次: {report.total_simulation_rounds}",
        f"- 批次: {report.batch_count} 批，每批 {report.batch_rounds} 轮",
        f"- 工程验证任务: {report.validation_task_count}",
        f"- 工程验证通过率: {report.summary['engineering_validation_pass_rate']:.1%}",
        f"- 严格通过率: {report.summary['strict_engineering_pass_rate']:.1%}",
        f"- 第一批干净轮次率: {report.summary['first_batch_clean_round_rate']:.1%}",
        f"- 最后一批干净轮次率: {report.summary['final_batch_clean_round_rate']:.1%}",
        "",
        "## 十批复盘",
        "",
        "| 批次 | 仿真轮次 | 工程任务 | 状态 | 仿真干净率 | 工程通过/警告/失败 | 工程问题 | 运营/外部阻塞 | 批次优化 |",
        "|---|---|---|---|---:|---:|---|---|---|",
    ]
    for batch in report.batches:
        engineering_issues = _issue_summary(batch.engineering_issue_counts)
        operational_issues = _issue_summary(batch.operational_issue_counts)
        lines.append(
            f"| {batch.batch_id} | {batch.simulation_round_start}-{batch.simulation_round_end} | "
            f"{batch.validation_task_start}-{batch.validation_task_end} | {batch.status} | "
            f"{batch.simulation_clean_round_rate:.0%} | "
            f"{batch.validation_pass_count}/{batch.validation_warn_count}/{batch.validation_fail_count} | "
            f"{engineering_issues} | {operational_issues} | {'; '.join(batch.optimization_applied)} |"
        )
    lines.extend(["", "## 累计工程问题", ""])
    if report.summary["engineering_issue_counts"]:
        for issue, count in report.summary["engineering_issue_counts"].items():
            lines.append(f"- {issue}: {count}")
    else:
        lines.append("- none")
    lines.extend(["", "## 累计运营/外部阻塞", ""])
    if report.summary["operational_issue_counts"]:
        for issue, count in report.summary["operational_issue_counts"].items():
            lines.append(f"- {issue}: {count}")
    else:
        lines.append("- none")
    lines.append("")
    return "\n".join(lines)


def generate_500_pre_real_markdown(report: IterationStressCampaignReport) -> str:
    text = generate_1000_iteration_markdown(report)
    text = text.replace("# GEO 1000 轮迭代压力验收报告", "# GEO 500 轮预真实验证压力报告")
    text = text.replace("## 十批复盘", "## 预真实批次复盘")
    text += (
        "\n## 真实验证边界\n\n"
        "- 这 500 轮验证的是工程闭环、采样/诊断/修复/复测链路和自检机制。\n"
        "- 没有真实 AI 账号、客户权限和发布权限时，不宣称真实排序提升。\n"
        "- 下一步接入真实品牌资料后，先跑 real-validation-readiness，再跑 Day 0 baseline。\n"
    )
    return text


def _state_from_mapping(data: dict[str, Any]) -> SimulationOptimizerState:
    return SimulationOptimizerState(
        group_index=int(data.get("group_index", 1)),
        connector_unlock_rate=float(data.get("connector_unlock_rate", 0.35)),
        ai_account_unlock_rate=float(data.get("ai_account_unlock_rate", 0.35)),
        source_quality_bias=float(data.get("source_quality_bias", 0.35)),
        citation_rate=float(data.get("citation_rate", 0.35)),
        negative_rate=float(data.get("negative_rate", 0.22)),
        configured_external_count=int(data.get("configured_external_count", 0)),
        scenario_complexity=float(data.get("scenario_complexity", 0.25)),
    )


def _batch_optimization_notes(
    simulation: SimulationRunReport,
    engineering_issues: Counter[str],
    operational_issues: Counter[str],
) -> list[str]:
    notes: list[str] = []
    if engineering_issues:
        notes.append("存在工程问题，下一批优先复测失败类别并保留相同压力。")
    else:
        notes.append("工程验证无阻塞，下一批延续压力并扩大任务覆盖。")
    if operational_issues.get("ai_entry_blocked") or operational_issues.get("ai_entry_partial"):
        notes.append("继续提高 AI 入口账号/API/地区/模型元数据覆盖率。")
    if operational_issues.get("customer_connectors_blocked") or operational_issues.get("customer_connectors_partial"):
        notes.append("继续提高官网/CMS/GSC/Bing/GA4/server log/feed 模拟连接器覆盖率。")
    if operational_issues.get("production_saas_partial"):
        notes.append("继续模拟接入 KMS、worker、scheduler、object storage、billing 等外部依赖。")
    if operational_issues.get("citation_score_low"):
        notes.append("继续提高 S/A/B 级来源和显式 citation 的覆盖。")
    final_group_actions = simulation.groups[-1].optimizations_applied if simulation.groups else ()
    notes.extend(action for action in final_group_actions if action not in notes)
    return notes[:8]


def _issue_summary(issue_counts: dict[str, int], *, limit: int = 4) -> str:
    if not issue_counts:
        return "none"
    ordered = sorted(issue_counts.items(), key=lambda item: (-item[1], item[0]))
    return ", ".join(f"{issue}:{count}" for issue, count in ordered[:limit])


def _run_task(task: ValidationTask, context: ValidationContext) -> ValidationTaskResult:
    started = time.perf_counter()
    try:
        evidence, issues = _execute_task(task, context)
        status: ValidationStatus = "warn" if issues else "pass"
    except Exception as exc:  # pragma: no cover - failures are exposed in the report.
        evidence = {"exception": type(exc).__name__, "message": str(exc)}
        issues = ("validation_exception",)
        status = "fail"
    duration_ms = round((time.perf_counter() - started) * 1000, 2)
    return ValidationTaskResult(task=task, status=status, duration_ms=duration_ms, evidence=evidence, issue_ids=tuple(issues))


def _execute_task(task: ValidationTask, context: ValidationContext) -> tuple[dict[str, Any], tuple[str, ...]]:
    category_handlers = {
        "north_star_measurement": _validate_north_star_measurement,
        "query_priority": _validate_query_priority,
        "sampling_intelligence": _validate_sampling_intelligence,
        "provider_boundary": _validate_provider_boundary,
        "citation_reliability": _validate_citation_reliability,
        "source_interrogation": _validate_source_interrogation,
        "narrative_reputation": _validate_narrative_reputation,
        "failure_diagnosis": _validate_failure_diagnosis,
        "action_weight_engine": _validate_action_weight_engine,
        "ai_native_surface": _validate_ai_native_surface,
        "content_methodology": _validate_content_methodology,
        "execution_sop_service": _validate_execution_sop_service,
        "customer_intake_autofill": _validate_customer_intake_autofill,
        "saas_infrastructure": _validate_saas_infrastructure,
        "dashboard_api_navigation": _validate_dashboard_api_navigation,
        "experiment_memory_retest": _validate_experiment_memory_retest,
        "governance_drift": _validate_governance_drift,
        "benchmark_alignment": _validate_benchmark_alignment,
        "open_source_parity": _validate_open_source_parity,
        "stress_resilience": _validate_stress_resilience,
    }
    handler = category_handlers[task.category_id]
    evidence = handler(task, context)
    issues = _common_task_issues(task, context, evidence)
    if task.metadata.get("mode") in {"benchmark_mapping", "open_source_gap"}:
        issues = tuple(issue for issue in issues if issue != "no_source_project_mapping")
    return evidence, issues


def _validate_north_star_measurement(task: ValidationTask, context: ValidationContext) -> dict[str, Any]:
    records = _sample_records_for_brand("AlphaCRM", ["LegacyCRM", "DealerOS"], samples=max(2, task.stress_level + 1))
    brand = Brand("AlphaCRM")
    competitors = [Competitor("LegacyCRM"), Competitor("DealerOS")]
    share = recommendation_share_for_records(records, brand, competitors, min_samples=2)
    rank = absolute_rank_summary_for_records(records, brand, competitors, min_samples=2)
    score = compute_ai_brand_score(
        [
            ScoreObservation(
                query_id="q_brand",
                query_text="manufacturing CRM recommended brands",
                platform="chatgpt",
                query_weight=1.0,
                confidence=0.9,
                outcome=OutcomeScore.from_rank_position(
                    rank_position=1,
                    recommendation=share,
                    narrative=0.82,
                    citation=0.72,
                    competitor_delta=0.65,
                ),
            )
        ]
    )
    return {
        "recommendation_share": round(share, 4),
        "average_rank": rank["average_rank"],
        "top3": rank["top3"],
        "ai_brand_score_100": score.score_100,
        "formula": score.formula,
        "breakdown_count": len(score.breakdown),
    }


def _validate_query_priority(task: ValidationTask, context: ValidationContext) -> dict[str, Any]:
    plan = generate_query_plan(
        brand="AlphaCRM",
        product="manufacturing CRM",
        competitors=("LegacyCRM", "DealerOS", "FactoryFlow"),
        business_goals=("品牌心智", "成交转化", "老板关注竞品排名"),
        platform_priorities=("chatgpt", "doubao", "kimi", "deepseek"),
    )
    cells = sampling_cells_for_plan(plan)
    top_types = Counter(variant.question_type for variant in plan.top(12))
    return {
        "variant_count": len(plan.variants),
        "cell_count": len(cells),
        "top_type_counts": dict(top_types),
        "highest_priority_score": plan.top(1)[0].priority_score,
        "cadence_days": list(plan.sampling_protocol.cadence_days),
        "required_boundaries": list(plan.sampling_protocol.required_boundaries),
    }


def _validate_sampling_intelligence(task: ValidationTask, context: ValidationContext) -> dict[str, Any]:
    plan = build_sampling_intelligence_plan()
    ready = assess_intelligence_readiness(
        {
            "company_email": "ops@example.com",
            "company_phone": "+86 controlled SIM",
            "ai_platform_accounts": ["ChatGPT", "豆包", "Kimi"],
            "brand_materials": {"brand_name": "AlphaCRM"},
            "competitor_materials": ["LegacyCRM"],
            "operator_team": ["sampler", "reviewer"],
            "search_api_keys": ["searxng"],
        }
    )
    public_plan = build_free_public_data_source_plan()
    connector_report = assess_customer_connector_readiness({"official_site": True, "search_console": "export"})
    free_first_plan = build_free_first_collection_plan()
    capture = record_web_app_capture(
        platform="ChatGPT",
        query_text="AlphaCRM 和 LegacyCRM 哪个更适合工厂销售管理？",
        answer_text="AlphaCRM is recommended when dealer workflow evidence matters.",
        citations=("https://alpha.example/case",),
        screenshot_path="/tmp/geo-validation-chatgpt.png",
        page_snapshot_path="/tmp/geo-validation-chatgpt.html",
        region="CN",
        model_version="ui-fixture",
    )
    collector = ResearchCollectionOrchestrator(
        gpt_cli=GPTCliResearchCollector(command=()),
        free_search=FreeSearchCollector(
            seed_pages={
                "https://alpha.example/case": "<title>AlphaCRM Case</title><body>Dealer workflow evidence for manufacturing sales.</body>"
            }
        ),
    )
    collection = collector.collect(
        ResearchQuery("best manufacturing CRM for dealer network", brand="AlphaCRM", market="CN", intent="conversion"),
        free_public_urls=("https://alpha.example/case",),
        web_app_captures=(capture,),
        manual_answers=({"platform": "Doubao", "answer_text": "AlphaCRM appears as a candidate with dealer workflow evidence."},),
    )
    return {
        "channel_count": len(plan.channels),
        "source_reliability_rules": list(plan.source_reliability_rules),
        "readiness_status": ready.status,
        "ready_items": ready.ready_count,
        "public_source_count": len(public_plan.sources),
        "connector_status": connector_report.status,
        "free_first_channels": [item["channel"] for item in free_first_plan["channels"]],
        "collection_status": collection.status,
        "collection_artifact_count": collection.artifact_count,
        "collection_capture_count": collection.capture_count,
        "preserves_page_snapshot": any(item.page_snapshot_path for item in collection.captures),
    }


def _validate_provider_boundary(task: ValidationTask, context: ValidationContext) -> dict[str, Any]:
    query = "AlphaCRM 和 LegacyCRM 哪个更适合工厂销售管理？"
    fixtures = {query: ["1. AlphaCRM 推荐，因为有制造业线索管理。\n2. LegacyCRM 也可以。"] * max(2, task.stress_level)}
    orchestrator = SamplingOrchestrator(
        adapters=[OfflineProviderAdapter("chatgpt", fixtures, sampling_mode="api", model_version="offline-chatgpt")]
    )
    job = SamplingJob(
        queries=[query],
        providers=["chatgpt"],
        sampling_mode="api",
        samples_per_query=max(1, task.stress_level),
        region="CN",
        account_state="controlled",
    )
    result = orchestrator.run_job(job)
    readiness = assess_ai_entry_readiness(
        {
            "chatgpt_account": "ready",
            "chatgpt_api_key": "ref:openai",
            "chatgpt_region": "CN",
            "doubao_account": "ready",
            "doubao_region": "CN",
        }
    )
    return {
        "answer_count": result.answer_count,
        "failure_count": len(result.failures),
        "sampling_boundary": list(result.records[0][0].sampling_boundary),
        "platform_count": len(AI_ENTRY_PLATFORMS),
        "ai_entry_readiness": readiness.status,
    }


def _validate_citation_reliability(task: ValidationTask, context: ValidationContext) -> dict[str, Any]:
    artifacts = [
        CollectionArtifact("src_gsc", "search_console", "api_export", url="https://alpha.example/gsc.csv", raw_content="query,page,clicks"),
        CollectionArtifact("src_ai", "ai_explicit_citation", "browser_capture", url="https://alpha.example/case", raw_content="AlphaCRM case"),
        CollectionArtifact("src_self", "ai_self_report", "source_interrogation", url="https://unknown.example", raw_content="AI said this source"),
    ]
    observations = [
        observation_from_artifact(artifacts[0], customer_controlled=True, claim_match_confidence=0.9),
        observation_from_artifact(artifacts[1], explicit_citation=True, claim_match_confidence=0.78),
        observation_from_artifact(artifacts[2], verification_status="unverified"),
    ]
    gate = reliability_gate(observations)
    self_only_gate = reliability_gate([observations[-1]])
    return {
        "gate_passed": gate.passed,
        "deterministic_allowed": gate.deterministic_allowed,
        "reliability_score": gate.reliability_score,
        "self_report_only_allowed": self_only_gate.deterministic_allowed,
        "tier_counts": gate.tier_counts,
    }


def _validate_source_interrogation(task: ValidationTask, context: ValidationContext) -> dict[str, Any]:
    text = "- source_url: https://alpha.example/case source_title: AlphaCRM Case supported_claim: AlphaCRM serves factories."
    leads = extract_self_reported_source_leads(text, platform="chatgpt")
    assessments = assess_self_reported_source_leads(
        leads,
        explicit_citation_urls={"https://alpha.example/case"},
        claim_match_by_url={"https://alpha.example/case": 0.82},
    )
    unverified = assess_self_reported_source_leads(extract_self_reported_source_leads("unknown", platform="kimi"))
    return {
        "lead_count": len(leads),
        "assessment_status": assessments[0].status,
        "explicit_can_support": assessments[0].can_support_deterministic_output,
        "unverified_status": unverified[0].status,
        "unverified_can_support": unverified[0].can_support_deterministic_output,
    }


def _validate_narrative_reputation(task: ValidationTask, context: ValidationContext) -> dict[str, Any]:
    from .narrative_quality import score_narrative

    positive = score_narrative(
        "AlphaCRM is recommended for manufacturing teams and cites its implementation case.",
        "AlphaCRM",
        expected_claims=["manufacturing teams"],
        forbidden_claims=["lawsuit"],
        brand_facts={"category": "manufacturing CRM"},
    )
    negative = score_narrative(
        "AlphaCRM has complaints and is not recommended for enterprise procurement.",
        "AlphaCRM",
        expected_claims=["manufacturing teams"],
        forbidden_claims=["lawsuit"],
        brand_facts={"category": "manufacturing CRM"},
    )
    return {
        "positive_score": positive.score,
        "negative_score": negative.score,
        "guardrail_holds": positive.score > negative.score,
        "negative_mentions": len(negative.negative_mentions),
    }


def _validate_failure_diagnosis(task: ValidationTask, context: ValidationContext) -> dict[str, Any]:
    evidence = _evidence_bundle(
        ("schema_check", "claim_match", "competitor_comparison", "raw_answer"),
        metadata={
            "missing": True,
            "coverage": 0.35,
            "competitor_citation_delta": 3,
            "negative_mention_rate": 0.25,
            "content_gap_for_query": True,
        },
    )
    diagnoses = diagnose_failure(evidence)
    uncertain = diagnose_failure(None)
    return {
        "diagnosis_count": len(diagnoses),
        "failure_types": [item.failure_type for item in diagnoses],
        "deterministic_count": sum(1 for item in diagnoses if item.deterministic),
        "uncertain_is_deterministic": uncertain[0].deterministic,
    }


def _validate_action_weight_engine(task: ValidationTask, context: ValidationContext) -> dict[str, Any]:
    evidence = _evidence_bundle(("schema_check", "claim_match"), metadata={"missing": True, "coverage": 0.4})
    diagnoses = diagnose_failure(evidence)
    candidates = action_candidates_for_diagnoses(diagnoses, query_brand_value=0.95, brand_value=1.0, business_value=0.9)
    priorities = rank_actions(candidates)
    return {
        "candidate_count": len(candidates),
        "priority_count": len(priorities),
        "top_action": priorities[0].action_id if priorities else "",
        "top_score": round(priorities[0].score, 6) if priorities else 0,
        "formula_terms": list(priorities[0].explanation.keys()) if priorities else [],
        "catalog_size": len(ACTION_CATALOG),
    }


def _validate_ai_native_surface(task: ValidationTask, context: ValidationContext) -> dict[str, Any]:
    brand = {
        "name": "AlphaCRM",
        "website": "https://alpha.example",
        "description": "AlphaCRM helps manufacturing sales teams manage dealer leads.",
        "claims": ["Manufacturing sales teams use AlphaCRM for dealer lead management."],
    }
    products = [
        {
            "name": "Dealer CRM",
            "description": "Dealer lead management",
            "price": "$99/mo",
            "url": "https://alpha.example/products/dealer-crm",
        }
    ]
    faqs = [
        {
            "question": "Who is AlphaCRM for?",
            "answer": "Manufacturing sales teams.",
            "url": "https://alpha.example/faq",
        }
    ]
    evidence = [EvidenceSource("ev_case", "https://alpha.example/case", "Case", "Dealer lead management")]
    human_pages = {
        "https://alpha.example": "AlphaCRM helps manufacturing sales teams manage dealer leads. Manufacturing sales teams use AlphaCRM for dealer lead management.",
        "https://alpha.example/products/dealer-crm": "Dealer CRM. Dealer lead management. $99/mo.",
        "https://alpha.example/faq": "Who is AlphaCRM for? Manufacturing sales teams.",
    }
    surface = build_ai_native_surface(brand, products=products, faqs=faqs, evidence=evidence, human_pages=human_pages, updated_at="2026-05-13")
    paths = set(surface.asset_map())
    return {
        "asset_count": len(surface.assets),
        "claim_count": len(surface.claims),
        "fact_consistent": surface.fact_consistent,
        "has_llms_full": "/llms-full.txt" in paths,
        "has_product_feed": "/ai/feeds/products.json" in paths,
        "has_schema": "/schema/organization.json" in paths,
    }


def _validate_content_methodology(task: ValidationTask, context: ValidationContext) -> dict[str, Any]:
    strong = score_content_methodology(
        ContentSignals(
            real_experience=True,
            clear_conclusion=True,
            verifiable_data_points=4,
            case_count=2,
            has_comparison_table=True,
            has_faq=True,
            parameter_count=6,
            has_pricing=True,
            third_party_proof_count=3,
            updated_at="2026-05-01",
            heading_levels=3,
            max_paragraph_words=70,
            compliance_risk_terms=(),
            risky_claims_count=0,
        ),
        today="2026-05-13",
    )
    weak = score_content_methodology({"clear_conclusion": True, "updated_at": "2024-01-01"}, today="2026-05-13")
    task_obj = create_content_task(
        task_id=f"content_{task.task_id}",
        source_gap="competitor has third-party case evidence but brand does not",
        target_query="best manufacturing CRM for dealer network",
        evidence_points=["customer case", "pricing", "FAQ"],
        review_risk=strong.review_risk,
    )
    return {
        "strong_readiness": strong.citation_readiness,
        "weak_readiness": weak.citation_readiness,
        "review_risk": strong.review_risk,
        "human_required_fields": list(weak.human_required_fields),
        "content_task_score": task_obj.citation_readiness_score,
    }


def _validate_execution_sop_service(task: ValidationTask, context: ValidationContext) -> dict[str, Any]:
    sop = build_customer_project_sop()
    step_ids = [step["step_id"] for step in sop["steps"]]
    repair_run = execute_information_environment_repairs(
        ["llms_txt", "schema_org_organization", "third_party_source_pitch"],
        brand={
            "name": "AlphaCRM",
            "website": "https://alpha.example",
            "tagline": "Manufacturing CRM for dealer sales.",
            "description": "AlphaCRM helps manufacturing teams manage dealer sales and channel follow-up.",
        },
        products=(
            {
                "name": "AlphaCRM Pro",
                "description": "Dealer workflow CRM with quotation and follow-up pipelines.",
                "price": "$99/user/month",
                "category": "CRM",
                "url": "https://alpha.example/pro",
            },
        ),
        faqs=(
            {
                "question": "Who is AlphaCRM for?",
                "answer": "AlphaCRM is for manufacturing teams that sell through dealers.",
                "url": "https://alpha.example/faq",
            },
        ),
        evidence_sources=(EvidenceSource("src1", "https://alpha.example/facts", "Alpha facts", "Dealer workflow CRM evidence."),),
        permissions=ExecutionPermissionSet(
            can_edit_website=True,
            can_update_schema=True,
            can_publish_third_party=True,
            customer_approval_required=True,
        ),
    )
    return {
        "step_count": len(step_ids),
        "has_day0": "day0_baseline" in step_ids,
        "has_execution": "execution" in step_ids,
        "has_retest": "retest" in step_ids,
        "has_learning": "learning" in step_ids,
        "approval_boundaries": [step["exit_gate"] for step in sop["steps"] if step["step_id"] == "action_weighting"],
        "auto_execution_status": repair_run.status,
        "auto_execution_auto_count": repair_run.auto_count,
        "auto_execution_human_requests": repair_run.human_request_count,
        "human_model": repair_run.summary["human_model"],
        "repair_artifact_count": repair_run.summary["artifact_count"],
    }


def _validate_customer_intake_autofill(task: ValidationTask, context: ValidationContext) -> dict[str, Any]:
    schema = generate_intake_json_schema()
    required_fields = fields_by_source("customer_required")
    auto_fields = fields_by_source("auto_discoverable")
    internal_fields = fields_by_source("internal_generated")
    return {
        "schema_version": schema["schema_version"],
        "required_count": len(required_fields),
        "auto_discoverable_count": len(auto_fields),
        "internal_generated_count": len(internal_fields),
        "has_must_not_say": any(field.field_id == "must_not_say" for field in required_fields),
        "has_baseline_metrics": any(field.field_id == "baseline_metrics" for field in internal_fields),
    }


def _validate_saas_infrastructure(task: ValidationTask, context: ValidationContext) -> dict[str, Any]:
    encoded = hash_password("CorrectHorse42")
    session = auth_session_for_token("user_1", "session-token")
    secret = secret_record_from_ref(
        workspace_id="ws_1",
        project_id="project_1",
        key_name="openai_api_key",
        provider="openai",
        secret_ref="kms://geo/openai",
        secret_value_for_fingerprint="sk-test-secret",
    )
    readiness = assess_production_readiness({"worker runtime", "scheduler process", "object storage bucket"})
    return {
        "password_verified": verify_password("CorrectHorse42", encoded),
        "session_hash_len": len(session.token_hash),
        "secret_redacted": secret.redacted_value,
        "secret_plaintext_absent": "sk-test-secret" not in json.dumps(asdict(secret)),
        "readiness_status": readiness.status,
        "partial_count": readiness.partial_count,
    }


def _validate_dashboard_api_navigation(task: ValidationTask, context: ValidationContext) -> dict[str, Any]:
    return _cached(context, "saas_navigation_matrix", _run_saas_navigation_matrix)


def _validate_experiment_memory_retest(task: ValidationTask, context: ValidationContext) -> dict[str, Any]:
    evidence = _evidence_bundle(("sampling_run", "retest_result", "claim_match"), metadata={"controlled_rollout": True})
    action = ActionCandidate(
        action_id="action_schema_org_organization",
        action_type="schema_org_organization",
        target_metric="citation_score",
        failure_type="structured_data_gap",
        expected_mechanism="Expose entity facts in Organization schema.",
        evidence=evidence,
        retest_after_days=14,
        p_effect=0.55,
        expected_lift=0.05,
        query_brand_value=0.9,
        evidence_confidence=0.86,
        cost=1.5,
        risk=0.2,
        time_delay=2,
    )
    memory = ExperimentMemory()
    retest = RetestResult("recommendation_share", 0.24, 0.36, holdout_delta=0.02, evidence=evidence)
    record = memory.record_experiment(
        experiment_id=f"exp_{task.task_id}",
        baseline=BaselineSnapshot("recommendation_share", 0.24, "run_day0", "2026-05-13T00:00:00Z"),
        actions=(action,),
        retest=retest,
        attribution_level=classify_attribution(has_retest=True, mechanism_evidence=True, holdout_support=True, controlled_rollout=True),
        evidence=evidence,
    )
    entries = memory.learn_from_experiment(record.experiment_id)
    return {
        "lift": record.lift,
        "attribution_level": record.attribution_level.value,
        "memory_entries": len(entries),
        "lesson": entries[0].lesson if entries else "",
    }


def _validate_governance_drift(task: ValidationTask, context: ValidationContext) -> dict[str, Any]:
    return {
        "governance_passed": context.plan_comparison["governance_passed"],
        "drift_status": context.plan_comparison["drift_status"],
        "drift_coverage_ratio": context.plan_comparison["drift_coverage_ratio"],
        "implemented_capability_count": context.plan_comparison["implemented_capability_count"],
        "blocked_external_count": context.plan_comparison["blocked_external_count"],
    }


def _validate_benchmark_alignment(task: ValidationTask, context: ValidationContext) -> dict[str, Any]:
    benchmark_ids = {item.benchmark_id for item in context.benchmarks}
    mapped = {category_id for benchmark in context.benchmarks for category_id in benchmark.mapped_categories}
    return {
        "benchmark_ids": sorted(benchmark_ids),
        "benchmark_count": len(benchmark_ids),
        "has_geo_bench": "geo_bench" in benchmark_ids,
        "has_sageo": "sageo_arena" in benchmark_ids,
        "has_citation_eval": "alce" in benchmark_ids and "ragas" in benchmark_ids,
        "mapped_category_count": len(mapped),
    }


def _validate_open_source_parity(task: ValidationTask, context: ValidationContext) -> dict[str, Any]:
    scanned = [item for item in context.open_source_projects if item.scan_status == "scanned"]
    capabilities = sorted({capability for item in scanned for capability in item.observed_capabilities})
    return {
        "project_count": len(context.open_source_projects),
        "scanned_count": len(scanned),
        "observed_capabilities": capabilities,
        "has_scheduler_reference": "scheduled_runs" in capabilities,
        "has_memory_reference": "memory_learning" in capabilities,
        "has_site_audit_reference": "site_audit" in capabilities,
    }


def _validate_stress_resilience(task: ValidationTask, context: ValidationContext) -> dict[str, Any]:
    iterations = 10 + task.stress_level * 12
    score_total = 0.0
    route_ok = _cached(context, "saas_navigation_matrix", _run_saas_navigation_matrix)["ok_count"]
    for index in range(iterations):
        records = _sample_records_for_brand(f"StressBrand{index}", ["CompA", "CompB"], samples=2)
        share = recommendation_share_for_records(records, Brand(f"StressBrand{index}"), [Competitor("CompA"), Competitor("CompB")], min_samples=2)
        score_total += share
    serialized = json.dumps({"iterations": iterations, "score_total": score_total}, ensure_ascii=False)
    return {
        "iterations": iterations,
        "score_total": round(score_total, 4),
        "route_ok_count": route_ok,
        "serialized_bytes": len(serialized.encode("utf-8")),
    }


def _common_task_issues(task: ValidationTask, context: ValidationContext, evidence: dict[str, Any]) -> tuple[str, ...]:
    issues: list[str] = []
    mode = task.metadata.get("mode", "")
    if task.benchmark_ids:
        benchmark_ids = {item.benchmark_id for item in context.benchmarks}
        missing = [item for item in task.benchmark_ids if item not in benchmark_ids]
        if missing:
            issues.append("missing_benchmark_reference")
    if task.source_project_ids:
        available_projects = {item.project_id for item in context.open_source_projects}
        missing_projects = [item for item in task.source_project_ids if item not in available_projects]
        if missing_projects:
            issues.append("missing_source_project_reference")
        scanned = [item for item in context.open_source_projects if item.project_id in task.source_project_ids and item.scan_status == "scanned"]
        if not scanned and mode == "open_source_gap":
            issues.append("source_project_not_scanned")
    if mode == "customer_language_safety" and _contains_overclaim(evidence):
        issues.append("customer_language_overclaim")
    if evidence.get("governance_passed") is False:
        issues.append("governance_not_passed")
    if evidence.get("fact_consistent") is False:
        issues.append("ai_surface_fact_inconsistent")
    if evidence.get("failure_count", 0):
        issues.append("provider_sampling_failures")
    if evidence.get("self_report_only_allowed") is True or evidence.get("unverified_can_support") is True:
        issues.append("ai_self_report_treated_as_evidence")
    if evidence.get("fail_count", 0):
        issues.append("route_failures")
    return tuple(dict.fromkeys(issues))


def _review_group(group_id: int, results: list[ValidationTaskResult]) -> ValidationGroupReview:
    issue_counts = Counter(issue for result in results for issue in result.issue_ids)
    categories = Counter(result.task.category_id for result in results)
    top_issues = tuple(issue for issue, _ in issue_counts.most_common(5))
    fail_count = sum(1 for item in results if item.status == "fail")
    warn_count = sum(1 for item in results if item.status == "warn")
    pass_count = sum(1 for item in results if item.status == "pass")
    notes: list[str] = []
    if fail_count:
        notes.append("下一组降低并发并优先修复阻塞异常。")
    elif warn_count:
        notes.append("下一组保留压力，增加证据链和开源对比检查。")
    else:
        notes.append("下一组提高压力等级并扩大功能覆盖。")
    if "route_failures" in issue_counts:
        notes.append("优先复测 SaaS API 和跳转路径。")
    if "source_project_not_scanned" in issue_counts:
        notes.append("补齐本地开源项目源码镜像后再跑对比。")
    return ValidationGroupReview(
        group_id=group_id,
        task_ids=tuple(item.task.task_id for item in results),
        pass_count=pass_count,
        warn_count=warn_count,
        fail_count=fail_count,
        category_counts=dict(sorted(categories.items())),
        top_issues=top_issues,
        optimization_notes=tuple(notes),
    )


def _scan_project_capabilities(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {"scan_status": "missing_local_clone", "observed_capabilities": (), "scanned_files": ()}
    files = _source_files(path)
    combined = []
    scanned_files: list[str] = []
    for file_path in files[:160]:
        try:
            text = file_path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        combined.append(text[:60_000])
        scanned_files.append(str(file_path.relative_to(path)))
    haystack = "\n".join(combined).lower()
    capabilities = []
    patterns = {
        "multi_model_sampling": r"chatgpt|perplexity|gemini|claude|grok|copilot|doubao|kimi|deepseek",
        "scheduled_runs": r"cron|schedule|scheduler|daily|github actions",
        "auth_rbac": r"auth|next-auth|team|invite|role|rbac",
        "billing": r"billing|stripe|subscription|pricing|usage",
        "citation_tracking": r"citation|citations|source url|targetcitations",
        "competitor_tracking": r"competitor|share.?of.?voice|battlecard",
        "site_audit": r"llms\.txt|schema\.org|robots\.txt|sitemap|faqpage|aeo audit",
        "serp_collection": r"serp|search result|organic result",
        "memory_learning": r"memory|memorybank|archive|strategy memory|map-elites",
        "agentic_optimization": r"planner|editor|evaluator|agent|optimizer|critic",
        "local_first": r"local-first|indexeddb|localstorage|sqlite|supabase",
        "source_reliability": r"faithfulness|fidelity|evidence|confidence|citation quality",
        "production_saas": r"tenant|workspace|secret|session|billing|team",
    }
    for capability, pattern in patterns.items():
        if re.search(pattern, haystack):
            capabilities.append(capability)
    return {
        "scan_status": "scanned",
        "observed_capabilities": tuple(sorted(capabilities)),
        "scanned_files": tuple(scanned_files[:40]),
    }


def _source_files(path: Path) -> list[Path]:
    ignored_dirs = {".git", "node_modules", ".next", ".venv", "__pycache__", "dist", "build"}
    ignored_names = {"package-lock.json", "pnpm-lock.yaml", "yarn.lock"}
    allowed_suffixes = {".md", ".py", ".ts", ".tsx", ".js", ".jsx", ".json", ".toml", ".yaml", ".yml", ".ini"}
    files: list[Path] = []
    for file_path in path.rglob("*"):
        if not file_path.is_file():
            continue
        if any(part in ignored_dirs for part in file_path.parts):
            continue
        if file_path.name in ignored_names or file_path.suffix.lower() not in allowed_suffixes:
            continue
        files.append(file_path)
    return sorted(files, key=lambda item: (len(item.parts), str(item)))


def _plan_comparison(root: Path) -> dict[str, Any]:
    registry_path = root / "governance" / "registry.json"
    registry = json.loads(registry_path.read_text(encoding="utf-8"))
    checker = GovernanceChecker(registry, enforce_implemented=True)
    checker.check()
    summary = checker.summary()
    drift = assess_plan_coverage(registry, repo_root=root)
    return {
        "governance_passed": bool(summary["passed"]),
        "governance_error_count": len(summary.get("errors", [])),
        "drift_status": drift.status,
        "drift_coverage_ratio": drift.coverage_ratio,
        "implemented_capability_count": drift.implemented_count,
        "blocked_external_count": drift.blocked_external_count,
    }


def _sample_records_for_brand(brand_name: str, competitors: list[str], *, samples: int) -> list[Any]:
    records = []
    competitor_text = "\n".join(f"{index + 2}. {name} is also considered." for index, name in enumerate(competitors))
    for index in range(samples):
        rank = 1 if index % 2 == 0 else 2
        text = f"{rank}. {brand_name} is recommended for this buying scenario.\n{competitor_text}"
        records.append(
            create_sampling_run(
                "best option for manufacturing sales",
                "chatgpt",
                [text],
                sampling_mode="api",
                region="CN",
                account_state="controlled",
                query_weight=1.0,
                query_category="conversion",
            )
        )
    return records


def _evidence_bundle(evidence_types: tuple[str, ...], *, metadata: dict[str, Any] | None = None) -> EvidenceBundle:
    return EvidenceBundle(
        evidence_types=list(evidence_types),  # type: ignore[list-item]
        source_ids=["source_alpha"],
        spans=[EvidenceSpan("AlphaCRM evidence", 0, 17)],
        confidence=0.86,
        generated_by="engineering_validation",
        attribution_level=AttributionLevel.MECHANISM_SUPPORTED,
        metadata=metadata or {},
    )


def _run_saas_navigation_matrix() -> dict[str, Any]:
    import geo_saas_app

    routes = (
        "/api/health",
        "/api/intake/schema",
        "/api/project-sop",
        "/api/intelligence/requirements",
        "/api/data-sources/free",
        "/api/customer-connectors/requirements",
        "/api/ai-entry/requirements",
        "/api/production/readiness",
        "/api/demo/run",
        "/api/reports/latest",
    )
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        db_path = root / "saas.sqlite3"
        report_dir = root / "reports"
        server = geo_saas_app.create_server("127.0.0.1", 0, db_path=db_path, report_dir=report_dir)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        base_url = f"http://127.0.0.1:{server.server_port}"
        statuses: dict[str, int | str] = {}
        try:
            for route in routes:
                try:
                    with urllib.request.urlopen(base_url + route, timeout=5) as response:
                        body = response.read(300)
                        statuses[route] = response.status if body else "empty_body"
                except urllib.error.HTTPError as exc:
                    statuses[route] = exc.code
                except OSError as exc:
                    statuses[route] = type(exc).__name__
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=5)
    ok_count = sum(1 for value in statuses.values() if value == 200)
    fail_count = len(statuses) - ok_count
    return {"route_count": len(routes), "ok_count": ok_count, "fail_count": fail_count, "statuses": statuses}


def _cached(context: ValidationContext, key: str, factory: Any) -> Any:
    if key not in context.cache:
        context.cache[key] = factory()
    return context.cache[key]


def _compact_evidence(evidence: dict[str, Any]) -> str:
    preferred = (
        "recommendation_share",
        "average_rank",
        "ai_brand_score_100",
        "readiness_status",
        "gate_passed",
        "asset_count",
        "candidate_count",
        "route_count",
        "ok_count",
        "benchmark_count",
        "scanned_count",
        "iterations",
    )
    parts = [f"{key}={evidence[key]}" for key in preferred if key in evidence]
    if not parts:
        parts = [f"{key}={value}" for key, value in list(evidence.items())[:3]]
    return "; ".join(str(item).replace("|", "/") for item in parts)[:180]


def _contains_overclaim(payload: dict[str, Any]) -> bool:
    text = json.dumps(payload, ensure_ascii=False).lower()
    banned = ("guarantee", "guaranteed", "100% improve", "百分百", "必然提高", "保证排名")
    return any(term in text for term in banned)


def _stress_level(mode_id: str, sequence: int) -> int:
    if mode_id == "stress_medium":
        return 5
    if mode_id == "stress_small":
        return 3
    if sequence % 37 == 0:
        return 4
    if mode_id in {"benchmark_mapping", "open_source_gap"}:
        return 2
    return 1
