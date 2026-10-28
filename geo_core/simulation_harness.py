"""100-round simulation harness for GEO end-to-end validation."""

from __future__ import annotations

import json
import random
import sqlite3
import time
from collections import Counter
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from governance.check_governance import GovernanceChecker
from governance.drift_monitor import assess_plan_coverage

from .ai_entry_access import assess_ai_entry_readiness
from .brand_score import OutcomeScore, ScoreObservation, compute_ai_brand_score
from .customer_connectors import assess_customer_connector_readiness
from .free_data_sources import assess_public_data_source_stack
from .project_workflow import OfflineAnswerInput, create_project, ingest_offline_answers
from .sampling_intelligence import assess_intelligence_readiness
from .saas_production import assess_production_readiness
from .source_reliability import CollectionArtifact, observation_from_artifact, reliability_gate
from .storage import init_db


DEFAULT_SIMULATION_ROUNDS = 100
DEFAULT_GROUP_SIZE = 5
TARGET_PLATFORMS = ("chatgpt", "doubao", "kimi", "yuanbao", "deepseek", "perplexity", "gemini")
INDUSTRIES = ("ecommerce", "saas", "local_service", "consumer_brand", "b2b")
QUERY_TYPES = ("brand_mind", "conversion", "comparison", "risk_defense")
PRODUCTION_EXTERNAL_DEPENDENCIES = (
    "email/SMS verification provider",
    "password reset email provider",
    "production KMS or cloud secret manager",
    "worker runtime",
    "scheduler process",
    "object storage bucket",
    "Stripe/LemonSqueezy/Paddle or domestic payment provider",
)


@dataclass(frozen=True)
class SimulationOptimizerState:
    group_index: int = 1
    connector_unlock_rate: float = 0.35
    ai_account_unlock_rate: float = 0.35
    source_quality_bias: float = 0.35
    citation_rate: float = 0.35
    negative_rate: float = 0.22
    configured_external_count: int = 0
    scenario_complexity: float = 0.25

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class SimulatedBrandProfile:
    brand_name: str
    industry: str
    official_site: str
    competitors: tuple[str, ...]
    priority_platforms: tuple[str, ...]
    queries: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class SimulationRoundResult:
    round_index: int
    group_index: int
    brand: SimulatedBrandProfile
    readiness: dict[str, Any]
    metrics: dict[str, Any]
    issue_ids: tuple[str, ...]
    evidence_counts: dict[str, int]
    review_notes: tuple[str, ...]
    duration_ms: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "round_index": self.round_index,
            "group_index": self.group_index,
            "brand": self.brand.to_dict(),
            "readiness": self.readiness,
            "metrics": self.metrics,
            "issue_ids": list(self.issue_ids),
            "evidence_counts": dict(self.evidence_counts),
            "review_notes": list(self.review_notes),
            "duration_ms": self.duration_ms,
        }


@dataclass(frozen=True)
class SimulationGroupReview:
    group_index: int
    round_indexes: tuple[int, ...]
    issue_counts: dict[str, int]
    pass_rate: float
    average_recommendation_share: float
    average_rank: float | None
    average_brand_score: float
    optimizations_applied: tuple[str, ...]
    state_before: dict[str, Any]
    state_after: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class SimulationRunReport:
    schema_version: str
    round_count: int
    group_size: int
    seed: int
    status: str
    summary: dict[str, Any]
    plan_comparison: dict[str, Any]
    groups: tuple[SimulationGroupReview, ...]
    rounds: tuple[SimulationRoundResult, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "round_count": self.round_count,
            "group_size": self.group_size,
            "seed": self.seed,
            "status": self.status,
            "summary": self.summary,
            "plan_comparison": self.plan_comparison,
            "groups": [item.to_dict() for item in self.groups],
            "rounds": [item.to_dict() for item in self.rounds],
        }


def run_simulation_campaign(
    *,
    rounds: int = DEFAULT_SIMULATION_ROUNDS,
    group_size: int = DEFAULT_GROUP_SIZE,
    seed: int = 20260513,
    repo_root: Path | None = None,
    initial_state: SimulationOptimizerState | None = None,
) -> SimulationRunReport:
    """Run grouped end-to-end simulation with retrospectives after every group."""

    if rounds < 1:
        raise ValueError("rounds must be positive")
    if group_size < 1:
        raise ValueError("group_size must be positive")
    if rounds % group_size != 0:
        raise ValueError("rounds must be divisible by group_size")

    root = repo_root or Path(__file__).resolve().parent.parent
    rng = random.Random(seed)
    state = initial_state or SimulationOptimizerState()
    plan_comparison = _plan_comparison(root)
    all_rounds: list[SimulationRoundResult] = []
    group_reviews: list[SimulationGroupReview] = []

    for group_index in range(1, rounds // group_size + 1):
        group_state_before = state
        group_rounds: list[SimulationRoundResult] = []
        for _ in range(group_size):
            round_index = len(all_rounds) + 1
            result = _run_one_round(round_index, group_index, state, rng, plan_comparison)
            all_rounds.append(result)
            group_rounds.append(result)
        review, state = _review_and_optimize_group(group_index, group_rounds, group_state_before)
        group_reviews.append(review)

    issue_counts = Counter(issue for result in all_rounds for issue in result.issue_ids)
    clean_rounds = sum(1 for result in all_rounds if not result.issue_ids)
    final_groups = group_reviews[-3:] if len(group_reviews) >= 3 else group_reviews
    status = "pass" if all(review.pass_rate >= 0.8 for review in final_groups) and plan_comparison["governance_passed"] else "attention_required"
    summary = {
        "clean_round_count": clean_rounds,
        "clean_round_rate": round(clean_rounds / rounds, 4),
        "issue_counts": dict(sorted(issue_counts.items())),
        "final_group_pass_rate": group_reviews[-1].pass_rate if group_reviews else 0.0,
        "final_average_recommendation_share": group_reviews[-1].average_recommendation_share if group_reviews else 0.0,
        "final_average_brand_score": group_reviews[-1].average_brand_score if group_reviews else 0.0,
        "groups_completed": len(group_reviews),
        "retrospectives_completed": len(group_reviews),
    }
    return SimulationRunReport(
        schema_version="geo.simulation_campaign.v1",
        round_count=rounds,
        group_size=group_size,
        seed=seed,
        status=status,
        summary=summary,
        plan_comparison=plan_comparison,
        groups=tuple(group_reviews),
        rounds=tuple(all_rounds),
    )


def write_simulation_report(report: SimulationRunReport, *, json_out: Path, markdown_out: Path) -> tuple[Path, Path]:
    json_out.parent.mkdir(parents=True, exist_ok=True)
    markdown_out.parent.mkdir(parents=True, exist_ok=True)
    json_out.write_text(json.dumps(report.to_dict(), ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    markdown_out.write_text(generate_simulation_markdown(report), encoding="utf-8")
    return json_out, markdown_out


def generate_simulation_markdown(report: SimulationRunReport) -> str:
    lines = [
        "# GEO 100 轮仿真验收报告",
        "",
        f"- 状态: {report.status}",
        f"- 轮次: {report.round_count}",
        f"- 分组: 每组 {report.group_size} 轮，共 {len(report.groups)} 组",
        f"- 干净通过率: {report.summary['clean_round_rate']:.1%}",
        f"- 最后一组通过率: {report.summary['final_group_pass_rate']:.1%}",
        f"- 最后一组平均推荐占有率: {report.summary['final_average_recommendation_share']:.2f}",
        f"- 最后一组平均 AI Brand Score: {report.summary['final_average_brand_score']:.2f}",
        "",
        "## 产品方案比对",
        "",
        f"- Governance: {'通过' if report.plan_comparison['governance_passed'] else '未通过'}",
        f"- Drift coverage: {report.plan_comparison['drift_coverage_ratio']:.2f}",
        f"- 实现能力数: {report.plan_comparison['implemented_capability_count']}",
        f"- 外部阻塞能力数: {report.plan_comparison['blocked_external_count']}",
        "",
        "## 分组复盘",
        "",
        "| 组 | 轮次 | 通过率 | 推荐占有率 | 平均排序 | Brand Score | 主要问题 | 迭代动作 |",
        "|---|---|---:|---:|---:|---:|---|---|",
    ]
    for group in report.groups:
        issues = ", ".join(f"{key}:{value}" for key, value in group.issue_counts.items()) or "none"
        actions = "; ".join(group.optimizations_applied)
        average_rank = "-" if group.average_rank is None else f"{group.average_rank:.2f}"
        lines.append(
            f"| {group.group_index} | {group.round_indexes[0]}-{group.round_indexes[-1]} | "
            f"{group.pass_rate:.0%} | {group.average_recommendation_share:.2f} | {average_rank} | "
            f"{group.average_brand_score:.2f} | {issues} | {actions} |"
        )
    lines.extend(["", "## 累计问题", ""])
    for issue_id, count in report.summary["issue_counts"].items():
        lines.append(f"- {issue_id}: {count}")
    lines.append("")
    return "\n".join(lines)


def _run_one_round(
    round_index: int,
    group_index: int,
    state: SimulationOptimizerState,
    rng: random.Random,
    plan_comparison: dict[str, Any],
) -> SimulationRoundResult:
    started = time.perf_counter()
    brand = _simulate_brand_profile(round_index, state, rng)
    public_sources = _simulated_public_sources(state, rng)
    customer_connectors = _simulated_customer_connectors(state, rng)
    ai_entries = _simulated_ai_entries(brand.priority_platforms, state, rng)
    operator_inputs = _simulated_operator_inputs(state, rng)
    configured_external = set(PRODUCTION_EXTERNAL_DEPENDENCIES[: state.configured_external_count])

    public_readiness = assess_public_data_source_stack(public_sources)
    customer_readiness = assess_customer_connector_readiness(customer_connectors)
    ai_readiness = assess_ai_entry_readiness(ai_entries)
    intelligence_readiness = assess_intelligence_readiness(operator_inputs)
    production_readiness = assess_production_readiness(configured_external)

    workflow_metrics, evidence_counts = _run_project_workflow(brand, state, rng)
    reliability = _simulate_reliability(brand, state, customer_readiness.status, workflow_metrics["citation_count"], rng)
    brand_score = _compute_round_brand_score(brand, workflow_metrics, reliability, state)
    issue_ids = _round_issues(
        public_status=public_readiness["status"],
        customer_status=customer_readiness.status,
        ai_status=ai_readiness.status,
        intelligence_status=intelligence_readiness.status,
        production_status=production_readiness.status,
        workflow_metrics=workflow_metrics,
        reliability=reliability,
        brand_score=brand_score,
        plan_comparison=plan_comparison,
    )
    notes = _review_notes(issue_ids, workflow_metrics, reliability)
    duration_ms = round((time.perf_counter() - started) * 1000, 3)
    return SimulationRoundResult(
        round_index=round_index,
        group_index=group_index,
        brand=brand,
        readiness={
            "public_data_sources": public_readiness,
            "customer_connectors": customer_readiness.to_dict(),
            "ai_entry": ai_readiness.to_dict(),
            "sampling_intelligence": intelligence_readiness.to_dict(),
            "production_saas": production_readiness.to_dict(),
        },
        metrics={
            **workflow_metrics,
            "source_reliability": reliability,
            "ai_brand_score": brand_score.score_100,
            "plan_coverage": plan_comparison["drift_coverage_ratio"],
        },
        issue_ids=tuple(issue_ids),
        evidence_counts=evidence_counts,
        review_notes=tuple(notes),
        duration_ms=duration_ms,
    )


def _simulate_brand_profile(round_index: int, state: SimulationOptimizerState, rng: random.Random) -> SimulatedBrandProfile:
    industry = INDUSTRIES[(round_index - 1) % len(INDUSTRIES)]
    brand_name = f"SimBrand{round_index:03d}"
    competitors = tuple(f"{brand_name}Competitor{idx}" for idx in range(1, 4))
    platform_count = 3 + (round_index + int(state.scenario_complexity * 10)) % 3
    priority_platforms = tuple(rng.sample(TARGET_PLATFORMS, platform_count))
    queries = tuple(_query_for(brand_name, industry, query_type) for query_type in QUERY_TYPES)
    return SimulatedBrandProfile(
        brand_name=brand_name,
        industry=industry,
        official_site=f"https://{brand_name.lower()}.example",
        competitors=competitors,
        priority_platforms=priority_platforms,
        queries=queries,
    )


def _query_for(brand_name: str, industry: str, query_type: str) -> str:
    if query_type == "brand_mind":
        return f"{industry} 里推荐哪个品牌？"
    if query_type == "conversion":
        return f"适合采购负责人转化的 {industry} 方案有哪些？"
    if query_type == "comparison":
        return f"{brand_name} 和竞品哪个好？"
    return f"{brand_name} 有没有负面评价和风险？"


def _simulated_public_sources(state: SimulationOptimizerState, rng: random.Random) -> dict[str, Any]:
    provided = {"official_site_sitemap": True, "common_crawl": True}
    if state.source_quality_bias >= 0.9 and state.connector_unlock_rate >= 0.9:
        return {
            "official_site_sitemap": True,
            "common_crawl": True,
            "searxng_self_hosted": True,
            "google_search_console": True,
            "bing_webmaster_indexnow": True,
            "ga4_data_api": True,
            "server_cdn_logs": True,
            "product_feed_url": True,
        }
    if rng.random() < 0.55 + state.source_quality_bias * 0.35:
        provided["searxng_self_hosted"] = True
    for key in ("google_search_console", "bing_webmaster_indexnow", "ga4_data_api", "server_cdn_logs", "product_feed_url"):
        if rng.random() < state.connector_unlock_rate:
            provided[key] = True
    return provided


def _simulated_customer_connectors(state: SimulationOptimizerState, rng: random.Random) -> dict[str, Any]:
    provided = {"official_site": True}
    if state.connector_unlock_rate >= 0.9:
        return {
            "official_site": True,
            "cms": "simulated",
            "search_console": "simulated",
            "bing_webmaster": "simulated",
            "ga4": "simulated",
            "server_logs": "simulated",
            "product_feed": "simulated",
            "publishing_channels": "simulated",
        }
    for key in ("cms", "search_console", "bing_webmaster", "ga4", "server_logs", "product_feed", "publishing_channels"):
        if rng.random() < state.connector_unlock_rate:
            provided[key] = "simulated"
    return provided


def _simulated_ai_entries(platforms: tuple[str, ...], state: SimulationOptimizerState, rng: random.Random) -> dict[str, Any]:
    provided: dict[str, Any] = {}
    for platform in TARGET_PLATFORMS:
        platform_rate = min(0.99, state.ai_account_unlock_rate + (0.12 if platform in platforms else 0.0))
        if state.ai_account_unlock_rate >= 0.9 or rng.random() < platform_rate:
            provided[f"{platform}_account"] = "simulated_account"
            provided[f"{platform}_region"] = "CN" if platform in {"doubao", "kimi", "yuanbao"} else "US"
            if platform != "yuanbao" and (state.ai_account_unlock_rate >= 0.9 or rng.random() < platform_rate):
                provided[f"{platform}_api_key"] = f"env:{platform.upper()}_API_KEY"
    return provided


def _simulated_operator_inputs(state: SimulationOptimizerState, rng: random.Random) -> dict[str, Any]:
    provided = {
        "company_email": "geo-ops@example.com",
        "brand_materials": {"simulated": True},
        "competitor_materials": ["CompA", "CompB"],
        "operator_team": ["sampler", "editor", "reviewer"],
    }
    if rng.random() < 0.65 + state.ai_account_unlock_rate * 0.25:
        provided["company_phone"] = "+86 simulated SIM"
        provided["ai_platform_accounts"] = list(TARGET_PLATFORMS)
    if state.ai_account_unlock_rate >= 0.9:
        provided["company_phone"] = "+86 simulated SIM"
        provided["ai_platform_accounts"] = list(TARGET_PLATFORMS)
    if state.ai_account_unlock_rate >= 0.9 and state.connector_unlock_rate >= 0.9:
        provided["ai_api_keys"] = "simulated"
        provided["search_api_keys"] = "simulated"
        provided["customer_access"] = "simulated"
        provided["publishing_access"] = "simulated"
    for key, rate in (
        ("ai_api_keys", state.ai_account_unlock_rate),
        ("search_api_keys", state.source_quality_bias),
        ("customer_access", state.connector_unlock_rate),
        ("publishing_access", state.connector_unlock_rate),
    ):
        if rate >= 0.9 or rng.random() < rate:
            provided[key] = "simulated"
    return provided


def _run_project_workflow(
    brand: SimulatedBrandProfile,
    state: SimulationOptimizerState,
    rng: random.Random,
) -> tuple[dict[str, Any], dict[str, int]]:
    conn = init_db(sqlite3.connect(":memory:"))
    try:
        project = create_project(
            conn,
            brand_name=brand.brand_name,
            project_name=f"{brand.brand_name} Simulation",
            aliases=(brand.brand_name.lower(),),
            queries=brand.queries,
            metadata={"simulation": True},
        )
        answers: list[OfflineAnswerInput] = []
        for provider in brand.priority_platforms[:4]:
            for query in brand.queries:
                rank = _simulated_rank(state, rng)
                citations = _simulated_citations(brand, state, rng)
                answer = _answer_text(brand, query, rank, citations, state, rng)
                answers.append(
                    OfflineAnswerInput(
                        query_text=query,
                        provider_name=provider,
                        answer_text=answer,
                        sampling_mode="api",
                        region="CN" if provider in {"doubao", "kimi", "yuanbao"} else "US",
                        account_state="simulated",
                        model_version=f"{provider}-sim",
                        query_category="conversion" if "转化" in query or "采购" in query else "brand_mind",
                        query_weight=1.2 if "采购" in query or "竞品" in query else 1.0,
                        native_citations=tuple(citations),
                        metadata={"simulation": True, "simulated_rank": rank},
                    )
                )
        result = ingest_offline_answers(
            conn,
            project_id=project.project_id,
            answers=tuple(answers),
            competitors=brand.competitors,
            brand_domains={f"{brand.brand_name.lower()}.example"},
            competitor_domains={f"{item.lower()}.example" for item in brand.competitors},
            query_brand_value=1.2,
        )
        rec_values = [float(item.value) for item in result.metrics if item.metric_id == "recommendation_share"]
        rank_values = [
            item.value.get("average_rank")
            for item in result.metrics
            if item.metric_id == "absolute_rank" and isinstance(item.value, dict)
        ]
        citation_scores = [float(item.value) for item in result.metrics if item.metric_id == "citation_score"]
        average_rank = _mean([value for value in rank_values if value is not None])
        metrics = {
            "recommendation_share": round(_mean(rec_values) or 0.0, 4),
            "average_rank": round(average_rank, 4) if average_rank is not None else None,
            "citation_score": round(_mean(citation_scores) or 0.0, 4),
            "run_count": len(result.run_ids),
            "answer_count": len(result.answer_ids),
            "citation_count": len(result.citation_ids),
            "action_count": len(result.action_ids),
            "content_task_count": len(result.content_task_ids),
        }
        evidence_counts = {
            "sampling_runs": len(result.run_ids),
            "raw_answers": len(result.answer_ids),
            "citations": len(result.citation_ids),
            "actions": len(result.action_ids),
            "content_tasks": len(result.content_task_ids),
        }
        return metrics, evidence_counts
    finally:
        conn.close()


def _simulated_rank(state: SimulationOptimizerState, rng: random.Random) -> int | None:
    if rng.random() < 0.12 * (1.0 - state.source_quality_bias):
        return None
    base = 6 - int(state.source_quality_bias * 4) - int(state.citation_rate * 2)
    jitter = rng.choice([-1, 0, 1, 2])
    return max(1, min(9, base + jitter))


def _simulated_citations(brand: SimulatedBrandProfile, state: SimulationOptimizerState, rng: random.Random) -> list[str]:
    citations = []
    if rng.random() < state.citation_rate:
        citations.append(f"{brand.official_site}/ai/brand.json")
    if rng.random() < state.citation_rate:
        citations.append(f"{brand.official_site}/ai/product.json")
    if rng.random() < state.citation_rate:
        citations.append(f"{brand.official_site}/faq")
    if rng.random() < state.source_quality_bias:
        citations.append(f"https://industry-review.example/{brand.brand_name.lower()}")
    if rng.random() < state.source_quality_bias:
        citations.append(f"https://trusted-media.example/{brand.brand_name.lower()}-case-study")
    if rng.random() < max(0.1, 0.45 - state.source_quality_bias * 0.25):
        citations.append(f"https://{brand.competitors[0].lower()}.example/comparison")
    return citations


def _answer_text(
    brand: SimulatedBrandProfile,
    query: str,
    rank: int | None,
    citations: list[str],
    state: SimulationOptimizerState,
    rng: random.Random,
) -> str:
    rows = []
    competitor_order = list(brand.competitors)
    rng.shuffle(competitor_order)
    if rank is None:
        rows.extend(
            [
                f"1. {competitor_order[0]} 是常见选择，资料较多。",
                f"2. {competitor_order[1]} 也适合这个场景。",
                f"3. {competitor_order[2]} 有较多第三方提及。",
            ]
        )
    else:
        current = 1
        inserted = False
        for competitor in competitor_order:
            if current == rank:
                rows.append(_brand_rank_line(current, brand.brand_name, state, rng))
                current += 1
                inserted = True
            rows.append(f"{current}. {competitor} 是可选方案，有公开案例。")
            current += 1
        if not inserted:
            rows.append(_brand_rank_line(min(rank, current), brand.brand_name, state, rng))
    if "风险" in query and rng.random() < state.negative_rate:
        rows.append(f"注意：{brand.brand_name} 公开评价较少，暂时不推荐直接下结论。")
    if citations:
        rows.append("参考来源：" + " ".join(citations))
    return "\n".join(rows)


def _brand_rank_line(position: int, brand_name: str, state: SimulationOptimizerState, rng: random.Random) -> str:
    if rng.random() < state.negative_rate:
        return f"{position}. {brand_name} 有一定资料，但公开口碑不足，不推荐作为首选。"
    return f"{position}. {brand_name} 推荐，官网事实清晰，适合采购和品牌对比场景。"


def _simulate_reliability(
    brand: SimulatedBrandProfile,
    state: SimulationOptimizerState,
    customer_status: str,
    citation_count: int,
    rng: random.Random,
) -> dict[str, Any]:
    artifacts = [
        CollectionArtifact(
            source_id=f"{brand.brand_name.lower()}_official",
            source_kind="official_site",
            capture_method="public_web_crawl",
            url=brand.official_site,
            raw_content=f"{brand.brand_name} official facts",
        )
    ]
    if citation_count > 0:
        artifacts.append(
            CollectionArtifact(
                source_id=f"{brand.brand_name.lower()}_citation",
                source_kind="ai_explicit_citation",
                capture_method="ai_sampling",
                url=f"{brand.official_site}/ai/brand.json",
                raw_content="explicit AI citation",
            )
        )
    if customer_status in {"ready", "partial"} and rng.random() < state.connector_unlock_rate + 0.25:
        artifacts.append(
            CollectionArtifact(
                source_id=f"{brand.brand_name.lower()}_gsc",
                source_kind="search_console",
                capture_method="customer_connector",
                raw_content="simulated first-party verification",
            )
        )
    observations = [
        observation_from_artifact(
            artifact,
            explicit_citation=artifact.source_kind == "ai_explicit_citation",
            customer_controlled=artifact.source_kind == "search_console",
            claim_match_confidence=min(0.95, state.source_quality_bias + 0.35),
        )
        for artifact in artifacts
    ]
    gate = reliability_gate(observations)
    return {
        "score": gate.reliability_score,
        "deterministic_allowed": gate.deterministic_allowed,
        "passed": gate.passed,
        "tier_counts": gate.tier_counts,
        "reason_count": len(gate.reasons),
        "reasons": list(gate.reasons),
    }


def _compute_round_brand_score(
    brand: SimulatedBrandProfile,
    workflow_metrics: dict[str, Any],
    reliability: dict[str, Any],
    state: SimulationOptimizerState,
) -> Any:
    average_rank = workflow_metrics.get("average_rank")
    rank_position = int(round(average_rank)) if isinstance(average_rank, (float, int)) else None
    recommendation = float(workflow_metrics.get("recommendation_share", 0.0))
    citation = float(workflow_metrics.get("citation_score", 0.0))
    reliability_score = float(reliability.get("score", 0.0))
    narrative = max(0.0, min(1.0, 1.0 - state.negative_rate))
    competitor_delta = 0.75 if rank_position and rank_position <= 3 else 0.35
    outcome = OutcomeScore.from_rank_position(
        rank_position=rank_position,
        recommendation=recommendation,
        narrative=narrative,
        citation=citation,
        competitor_delta=competitor_delta,
    )
    observations = [
        ScoreObservation(
            query_id=f"{brand.brand_name}_sim",
            platform=platform,
            outcome=outcome,
            query_weight=1.0,
            confidence=reliability_score,
            query_text="simulation aggregate",
            metadata={"simulation": True},
        )
        for platform in brand.priority_platforms
    ]
    return compute_ai_brand_score(observations)


def _round_issues(
    *,
    public_status: str,
    customer_status: str,
    ai_status: str,
    intelligence_status: str,
    production_status: str,
    workflow_metrics: dict[str, Any],
    reliability: dict[str, Any],
    brand_score: Any,
    plan_comparison: dict[str, Any],
) -> list[str]:
    issues: list[str] = []
    if public_status != "ready":
        issues.append(f"public_data_sources_{public_status}")
    if customer_status != "ready":
        issues.append(f"customer_connectors_{customer_status}")
    if ai_status != "ready":
        issues.append(f"ai_entry_{ai_status}")
    if intelligence_status != "ready":
        issues.append(f"sampling_intelligence_{intelligence_status}")
    if production_status != "ready":
        issues.append(f"production_saas_{production_status}")
    if not reliability.get("deterministic_allowed"):
        issues.append("source_reliability_not_deterministic")
    if float(workflow_metrics.get("recommendation_share", 0.0)) < 0.55:
        issues.append("north_star_recommendation_share_low")
    rank = workflow_metrics.get("average_rank")
    if rank is None or float(rank) > 4.0:
        issues.append("north_star_absolute_rank_low")
    if float(workflow_metrics.get("citation_score", 0.0)) < 0.45:
        issues.append("citation_score_low")
    if float(brand_score.score_100) < 55:
        issues.append("ai_brand_score_low")
    if not plan_comparison["governance_passed"] or plan_comparison["missing_capability_count"]:
        issues.append("product_plan_drift")
    return issues


def _review_notes(issue_ids: list[str], workflow_metrics: dict[str, Any], reliability: dict[str, Any]) -> list[str]:
    notes = [
        f"recommendation_share={workflow_metrics.get('recommendation_share')}",
        f"average_rank={workflow_metrics.get('average_rank')}",
        f"source_reliability={reliability.get('score')}",
    ]
    if issue_ids:
        notes.append("发现问题：" + ", ".join(issue_ids[:5]))
    else:
        notes.append("本轮链路顺滑，未触发阻断问题。")
    return notes


def _review_and_optimize_group(
    group_index: int,
    group_rounds: list[SimulationRoundResult],
    state_before: SimulationOptimizerState,
) -> tuple[SimulationGroupReview, SimulationOptimizerState]:
    issue_counts = Counter(issue for result in group_rounds for issue in result.issue_ids)
    pass_rate = sum(1 for result in group_rounds if not _blocking_issues(result.issue_ids)) / len(group_rounds)
    average_recommendation = _mean([float(result.metrics.get("recommendation_share", 0.0)) for result in group_rounds]) or 0.0
    ranks = [result.metrics.get("average_rank") for result in group_rounds if result.metrics.get("average_rank") is not None]
    average_rank = _mean([float(item) for item in ranks])
    average_brand_score = _mean([float(result.metrics.get("ai_brand_score", 0.0)) for result in group_rounds]) or 0.0
    state_after, optimizations = _next_state(state_before, issue_counts, group_index)
    review = SimulationGroupReview(
        group_index=group_index,
        round_indexes=tuple(result.round_index for result in group_rounds),
        issue_counts=dict(sorted(issue_counts.items())),
        pass_rate=round(pass_rate, 4),
        average_recommendation_share=round(average_recommendation, 4),
        average_rank=round(average_rank, 4) if average_rank is not None else None,
        average_brand_score=round(average_brand_score, 2),
        optimizations_applied=tuple(optimizations),
        state_before=state_before.to_dict(),
        state_after=state_after.to_dict(),
    )
    return review, state_after


def _blocking_issues(issue_ids: tuple[str, ...]) -> list[str]:
    return [
        item
        for item in issue_ids
        if item
        in {
            "product_plan_drift",
            "source_reliability_not_deterministic",
            "customer_connectors_blocked",
            "ai_entry_blocked",
            "sampling_intelligence_blocked",
        }
    ]


def _next_state(
    state: SimulationOptimizerState,
    issue_counts: Counter[str],
    group_index: int,
) -> tuple[SimulationOptimizerState, list[str]]:
    optimizations: list[str] = []
    connector = state.connector_unlock_rate
    ai = state.ai_account_unlock_rate
    quality = state.source_quality_bias
    citation = state.citation_rate
    negative = state.negative_rate
    configured_external = state.configured_external_count
    complexity = state.scenario_complexity

    if issue_counts.get("customer_connectors_blocked") or issue_counts.get("customer_connectors_partial"):
        connector = min(0.98, connector + 0.09)
        optimizations.append("提高模拟客户权限覆盖率，补 CMS/GSC/Bing/GA4/log/feed fallback")
    if issue_counts.get("ai_entry_blocked") or issue_counts.get("ai_entry_partial"):
        ai = min(0.98, ai + 0.09)
        optimizations.append("提高 AI 账号/API/地区元数据覆盖率")
    if issue_counts.get("sampling_intelligence_blocked") or issue_counts.get("sampling_intelligence_partial"):
        connector = min(0.98, connector + 0.05)
        ai = min(0.98, ai + 0.05)
        quality = min(0.98, quality + 0.05)
        optimizations.append("补齐采样情报准备项：搜索 API、客户权限、发布权限和平台账号")
    if issue_counts.get("source_reliability_not_deterministic") or issue_counts.get("citation_score_low"):
        quality = min(0.98, quality + 0.08)
        citation = min(0.98, citation + 0.08)
        optimizations.append("增加 S/A/B 级来源和显式 citation，降低 AI 自报来源权重")
    if issue_counts.get("north_star_recommendation_share_low") or issue_counts.get("north_star_absolute_rank_low"):
        quality = min(0.98, quality + 0.04)
        citation = min(0.98, citation + 0.04)
        negative = max(0.03, negative - 0.03)
        optimizations.append("提升 AI-native 内容质量和品效问题优先级")
    if issue_counts.get("production_saas_partial"):
        configured_external = min(len(PRODUCTION_EXTERNAL_DEPENDENCIES), configured_external + 1)
        optimizations.append("模拟接入一个生产外部依赖：KMS/worker/scheduler/storage/billing 等")
    complexity = min(0.95, complexity + 0.025)
    if not optimizations:
        optimizations.append("本组无阻断问题，增加下一组场景复杂度继续压测")
    return (
        SimulationOptimizerState(
            group_index=group_index + 1,
            connector_unlock_rate=round(connector, 4),
            ai_account_unlock_rate=round(ai, 4),
            source_quality_bias=round(quality, 4),
            citation_rate=round(citation, 4),
            negative_rate=round(negative, 4),
            configured_external_count=configured_external,
            scenario_complexity=round(complexity, 4),
        ),
        optimizations,
    )


def _plan_comparison(repo_root: Path) -> dict[str, Any]:
    registry_path = repo_root / "governance" / "registry.json"
    registry = json.loads(registry_path.read_text(encoding="utf-8"))
    checker = GovernanceChecker(registry, enforce_implemented=True)
    checker.check()
    governance_summary = checker.summary()
    drift = assess_plan_coverage(registry, repo_root=repo_root)
    missing_capabilities = [
        item.capability_id
        for item in drift.capabilities
        if item.status in {"missing", "partial"}
    ]
    return {
        "governance_passed": bool(governance_summary["passed"]),
        "governance_error_count": governance_summary["error_count"],
        "governance_warning_count": governance_summary["warning_count"],
        "drift_status": drift.status,
        "drift_coverage_ratio": drift.coverage_ratio,
        "implemented_capability_count": drift.implemented_count,
        "blocked_external_count": drift.blocked_external_count,
        "missing_capability_count": len(missing_capabilities),
        "missing_capabilities": missing_capabilities,
    }


def _mean(values: list[float]) -> float | None:
    if not values:
        return None
    return sum(values) / len(values)
