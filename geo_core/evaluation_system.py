"""Systematic evaluation and iteration loop for Hedgehog real projects."""

from __future__ import annotations

import json
import csv
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Mapping, Sequence

from .models import new_id, utc_now_iso
from .query_strategy import QueryPlan, build_sampling_protocol, generate_query_plan, sampling_cells_for_plan


@dataclass(frozen=True)
class MetricDefinition:
    metric_id: str
    name: str
    formula: str
    why_it_matters: str
    evidence_required: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class BrandRankingWeightModel:
    brand_mind: float = 0.42
    category_share: float = 0.24
    conversion_intent: float = 0.18
    risk_defense: float = 0.10
    core_product_support: float = 0.06

    def __post_init__(self) -> None:
        total = self.brand_mind + self.category_share + self.conversion_intent + self.risk_defense + self.core_product_support
        if abs(total - 1.0) > 0.0001:
            raise ValueError("brand ranking weights must sum to 1.0")

    def to_dict(self) -> dict[str, float]:
        return asdict(self)


@dataclass(frozen=True)
class BlackBoxCitationSignal:
    signal_id: str
    name: str
    weight: float
    observable_proxy: str
    fastest_action: str

    def __post_init__(self) -> None:
        if self.weight < 0 or self.weight > 1:
            raise ValueError("signal weight must be between 0 and 1")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class EvaluationPhase:
    phase_id: str
    name: str
    purpose: str
    improves_ranking_directly: bool
    exit_gate: str
    output_artifacts: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class EvaluationFramework:
    schema_version: str
    north_star: tuple[str, ...]
    brand_weight_model: BrandRankingWeightModel
    metrics: tuple[MetricDefinition, ...]
    black_box_signals: tuple[BlackBoxCitationSignal, ...]
    phases: tuple[EvaluationPhase, ...]
    iteration_cadence_days: tuple[int, ...]
    acceleration_principles: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "north_star": list(self.north_star),
            "brand_weight_model": self.brand_weight_model.to_dict(),
            "metrics": [item.to_dict() for item in self.metrics],
            "black_box_signals": [item.to_dict() for item in self.black_box_signals],
            "phases": [item.to_dict() for item in self.phases],
            "iteration_cadence_days": list(self.iteration_cadence_days),
            "acceleration_principles": list(self.acceleration_principles),
        }


@dataclass(frozen=True)
class EvaluationCycleSnapshot:
    project_id: str
    cycle_id: str
    day: int
    phase: str
    metrics: Mapping[str, float]
    evidence_refs: tuple[str, ...] = ()
    action_ids: tuple[str, ...] = ()
    created_at: str = field(default_factory=utc_now_iso)

    def to_dict(self) -> dict[str, Any]:
        return {
            "project_id": self.project_id,
            "cycle_id": self.cycle_id,
            "day": self.day,
            "phase": self.phase,
            "metrics": dict(self.metrics),
            "evidence_refs": list(self.evidence_refs),
            "action_ids": list(self.action_ids),
            "created_at": self.created_at,
        }


@dataclass(frozen=True)
class CycleEvaluation:
    schema_version: str
    project_id: str
    cycle_id: str
    day: int
    phase: str
    north_star_score: float
    recommendation_share: float
    absolute_rank_score: float
    narrative_quality: float
    citation_quality: float
    evaluation_confidence: float
    evidence_grade: str
    missing_metric_ids: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class CycleComparison:
    schema_version: str
    baseline_cycle_id: str
    retest_cycle_id: str
    days_elapsed: int
    north_star_lift: float
    recommendation_share_lift: float
    absolute_rank_lift: float
    narrative_lift: float
    citation_lift: float
    speed_score: float
    impact_detected: bool
    attribution_level: str
    next_iteration_actions: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["next_iteration_actions"] = list(self.next_iteration_actions)
        return payload


@dataclass(frozen=True)
class RealExecutionPack:
    schema_version: str
    project_id: str
    brand: str
    core_product: str
    execution_mode: str
    domestic_platforms: tuple[str, ...]
    query_plan: QueryPlan
    sampling_cell_count: int
    phase_plan: tuple[EvaluationPhase, ...]
    immediate_outputs: tuple[str, ...]
    blockers_not_needed_for_start: tuple[str, ...]
    created_at: str = field(default_factory=utc_now_iso)

    def to_dict(self) -> dict[str, Any]:
        top_queries = [
            {
                "text": item.text,
                "question_type": item.question_type,
                "platform": item.platform,
                "priority_score": item.priority_score,
                "intent": item.intent,
            }
            for item in self.query_plan.top(18)
        ]
        return {
            "schema_version": self.schema_version,
            "project_id": self.project_id,
            "brand": self.brand,
            "core_product": self.core_product,
            "execution_mode": self.execution_mode,
            "created_at": self.created_at,
            "domestic_platforms": list(self.domestic_platforms),
            "sampling_cell_count": self.sampling_cell_count,
            "query_plan": {
                "brand": self.query_plan.brand,
                "product_scope": self.query_plan.product,
                "competitors": list(self.query_plan.competitors),
                "business_goals": list(self.query_plan.business_goals),
                "platform_priorities": self.query_plan.platform_priorities,
                "top_queries": top_queries,
                "sampling_protocol": {
                    "min_rounds_per_query_platform": self.query_plan.sampling_protocol.min_rounds_per_query_platform,
                    "modes": list(self.query_plan.sampling_protocol.modes),
                    "cadence_days": list(self.query_plan.sampling_protocol.cadence_days),
                    "required_boundaries": list(self.query_plan.sampling_protocol.required_boundaries),
                },
            },
            "phase_plan": [item.to_dict() for item in self.phase_plan],
            "immediate_outputs": list(self.immediate_outputs),
            "blockers_not_needed_for_start": list(self.blockers_not_needed_for_start),
        }


@dataclass(frozen=True)
class Day0SamplingTask:
    task_id: str
    project_id: str
    platform: str
    portal_url: str
    query_text: str
    question_type: str
    sampling_mode: str
    round_index: int
    day: int = 0
    status: str = "pending"
    evidence_required: tuple[str, ...] = ("raw_answer", "timestamp", "account_state", "screenshot_or_page_snapshot")
    notes: str = "Keep prompt unchanged; do not ask follow-up questions inside the same sample."

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["evidence_required"] = list(self.evidence_required)
        return payload


DOMESTIC_AI_PLATFORM_PRIORITIES: dict[str, float] = {
    "yuanbao": 1.00,
    "doubao": 0.96,
    "kimi": 0.92,
    "deepseek": 0.90,
    "tongyi_qwen": 0.86,
    "wenxin": 0.84,
    "xunfei_spark": 0.80,
    "quark_ai_search": 0.76,
    "nami_ai": 0.74,
    "metaso": 0.72,
    "zhihu_zhida": 0.70,
    "zhipu_qingyan": 0.66,
}

DOMESTIC_AI_PORTALS: dict[str, str] = {
    "yuanbao": "https://yuanbao.tencent.com/",
    "doubao": "https://www.doubao.com/chat/",
    "kimi": "https://www.kimi.com/",
    "deepseek": "https://chat.deepseek.com/",
    "tongyi_qwen": "https://www.tongyi.com/",
    "wenxin": "https://yiyan.baidu.com/",
    "xunfei_spark": "https://xinghuo.xfyun.cn/",
    "quark_ai_search": "https://www.quark.cn/",
    "nami_ai": "https://n.cn/",
    "metaso": "https://metaso.cn/",
    "zhihu_zhida": "https://zhida.zhihu.com/",
    "zhipu_qingyan": "https://chatglm.cn/",
}


def build_systematic_evaluation_framework() -> EvaluationFramework:
    return EvaluationFramework(
        schema_version="hedgehog.systematic_evaluation_framework.v1",
        north_star=("AI recommendation share lift", "absolute AI rank lift"),
        brand_weight_model=BrandRankingWeightModel(),
        metrics=(
            MetricDefinition(
                "recommendation_share",
                "AI 推荐占有率",
                "recommended_samples / valid_samples, weighted by query and platform value",
                "品牌是否被 AI 主动推荐，是北极星的第一半。",
                ("raw_answer", "sampling_run"),
            ),
            MetricDefinition(
                "absolute_rank_score",
                "绝对 AI 排序分",
                "1 - min(rank - 1, max_rank - 1) / (max_rank - 1)",
                "品牌排得越靠前，越接近真实成交入口。",
                ("raw_answer", "ranking_item"),
            ),
            MetricDefinition(
                "narrative_quality",
                "描述准确与美誉度",
                "(core_claim_hits - fact_errors - negative_mentions) normalized to 0..1",
                "只提高曝光但内容是负面的，不能交付给品牌。",
                ("raw_answer", "claim_match"),
            ),
            MetricDefinition(
                "citation_quality",
                "引用质量",
                "source_quality * explicit_citation_rate * brand_source_fit",
                "引用源越接近平台采纳逻辑，动作越可能生效。",
                ("citation", "source_snapshot"),
            ),
            MetricDefinition(
                "black_box_explainability",
                "黑盒解释度",
                "known_signal_weight / total_signal_weight for observed citations and answer shifts",
                "把 AI 为什么引用谁拆成可测试变量，避免玄学。",
                ("citation", "competitor_comparison", "retest_result"),
            ),
            MetricDefinition(
                "speed_to_impact",
                "排序提速指标",
                "positive_lift ? max(0, 1 - days_to_lift / 30) : 0",
                "越短时间看到可复测变化，商业价值越高。",
                ("sampling_run", "retest_result"),
            ),
        ),
        black_box_signals=(
            BlackBoxCitationSignal("source_proximity", "靠近 AI 入口的信息源", 0.20, "AI citation URL / platform-native source frequency", "先改已有高权重页和平台内可见页"),
            BlackBoxCitationSignal("crawlability", "可抓取与可解析", 0.16, "robots, status code, clean text, schema coverage", "修 robots、schema、llms.txt、FAQ"),
            BlackBoxCitationSignal("entity_consistency", "品牌实体一致性", 0.14, "brand aliases, official English name, product naming consistency", "统一火火兔 / Alilo / V12 表达"),
            BlackBoxCitationSignal("query_intent_match", "问题意图匹配", 0.14, "priority query answer coverage and FAQ match", "按品牌型、品类型、转化型、风险型补内容"),
            BlackBoxCitationSignal("source_authority", "可信源强度", 0.13, "third-party source quality and competitor source delta", "补可信第三方信源而不是盲发文章"),
            BlackBoxCitationSignal("freshness", "新鲜度", 0.09, "last modified time, stale claim count", "优先更新旧事实和主推产品"),
            BlackBoxCitationSignal("narrative_safety", "美誉度与合规安全", 0.08, "negative/risky claim rate", "修负面、禁绝对化表达"),
            BlackBoxCitationSignal("platform_native_fit", "平台原生偏好", 0.06, "source mix by platform", "元宝偏微信生态、豆包偏抖音生态等分平台处理"),
        ),
        phases=default_real_execution_phases(),
        iteration_cadence_days=(0, 7, 14, 30),
        acceleration_principles=(
            "先做离 AI 入口最近、已经有权重的页面和平台源。",
            "每轮动作尽量保留可解释变量，避免一次改太多导致归因失真。",
            "品牌排序优先，主推产品作为品牌证据节点加权，不把项目缩成单品 SEO。",
            "没有一方后台也能启动，但归因等级必须降级。",
        ),
    )


def default_real_execution_phases() -> tuple[EvaluationPhase, ...]:
    return (
        EvaluationPhase(
            "intake",
            "资料接入和证据分层",
            "收品牌、产品、竞品、转化页、FAQ、禁用 claim、账号和可改权限。",
            False,
            "敏感信息脱敏，品牌核心资料和禁用 claim 明确。",
            ("brand_profile", "secret_manifest", "claim_guardrails"),
        ),
        EvaluationPhase(
            "day0_baseline",
            "Day 0 真实基线采样",
            "在国内 AI 入口采推荐占有率、绝对排序、引用源和叙事质量。",
            False,
            "每个 sampling cell 有原始答案、时间、平台、账号状态和证据。",
            ("raw_answers", "baseline_score", "citation_map"),
        ),
        EvaluationPhase(
            "diagnosis",
            "黑盒诊断和引用逻辑拆解",
            "用引用源、竞品源、内容缺口和平台偏好判断为什么 AI 推荐或不推荐。",
            False,
            "每个诊断都有证据，不用 AI 自报来源当确定证据。",
            ("failure_diagnosis", "black_box_signal_map", "action_candidates"),
        ),
        EvaluationPhase(
            "repair",
            "信息环境修复",
            "执行 FAQ、schema、llms.txt、商品页、平台内容、第三方信源和负面修正。",
            True,
            "动作绑定目标指标、预期机制、复测日和审核状态。",
            ("repair_artifacts", "publish_checklist", "action_queue"),
        ),
        EvaluationPhase(
            "retest",
            "Day 7/14/30 复测",
            "用同一 query x platform x mode 边界复测，计算 lift 和归因等级。",
            True,
            "输出推荐占有率、绝对排序、叙事和引用源变化。",
            ("retest_score", "lift_report", "attribution_grade"),
        ),
        EvaluationPhase(
            "learning",
            "策略记忆和下一轮权重更新",
            "把有效/无效动作写回策略库，更新动作权重和平台偏好。",
            True,
            "下一轮 backlog 由实际 lift 和证据强度驱动。",
            ("strategy_memory", "next_iteration_backlog"),
        ),
    )


def evaluate_cycle(snapshot: EvaluationCycleSnapshot, framework: EvaluationFramework | None = None) -> CycleEvaluation:
    framework = framework or build_systematic_evaluation_framework()
    metrics = {key: _clamp01(float(value)) for key, value in snapshot.metrics.items()}
    missing = tuple(
        metric_id
        for metric_id in ("recommendation_share", "absolute_rank_score", "narrative_quality", "citation_quality")
        if metric_id not in metrics
    )
    recommendation_share = metrics.get("recommendation_share", 0.0)
    absolute_rank_score = metrics.get("absolute_rank_score", 0.0)
    narrative_quality = metrics.get("narrative_quality", 0.0)
    citation_quality = metrics.get("citation_quality", 0.0)
    confidence = _clamp01(
        metrics.get("evidence_confidence", 0.5)
        * metrics.get("sampling_reproducibility", 0.5)
        * (0.75 if missing else 1.0)
    )
    north_star_score = round(
        recommendation_share * 0.45
        + absolute_rank_score * 0.35
        + narrative_quality * 0.10
        + citation_quality * 0.10,
        4,
    )
    return CycleEvaluation(
        schema_version="hedgehog.cycle_evaluation.v1",
        project_id=snapshot.project_id,
        cycle_id=snapshot.cycle_id,
        day=snapshot.day,
        phase=snapshot.phase,
        north_star_score=north_star_score,
        recommendation_share=recommendation_share,
        absolute_rank_score=absolute_rank_score,
        narrative_quality=narrative_quality,
        citation_quality=citation_quality,
        evaluation_confidence=round(confidence, 4),
        evidence_grade=_evidence_grade(confidence, len(snapshot.evidence_refs)),
        missing_metric_ids=missing,
    )


def compare_cycles(baseline: CycleEvaluation, retest: CycleEvaluation) -> CycleComparison:
    days = max(0, retest.day - baseline.day)
    north_star_lift = round(retest.north_star_score - baseline.north_star_score, 4)
    recommendation_lift = round(retest.recommendation_share - baseline.recommendation_share, 4)
    rank_lift = round(retest.absolute_rank_score - baseline.absolute_rank_score, 4)
    narrative_lift = round(retest.narrative_quality - baseline.narrative_quality, 4)
    citation_lift = round(retest.citation_quality - baseline.citation_quality, 4)
    impact_detected = north_star_lift > 0.02 or recommendation_lift > 0.02 or rank_lift > 0.02
    speed_score = round(max(0.0, 1.0 - days / 30.0), 4) if impact_detected else 0.0
    attribution = _attribution_level(baseline, retest, impact_detected)
    return CycleComparison(
        schema_version="hedgehog.cycle_comparison.v1",
        baseline_cycle_id=baseline.cycle_id,
        retest_cycle_id=retest.cycle_id,
        days_elapsed=days,
        north_star_lift=north_star_lift,
        recommendation_share_lift=recommendation_lift,
        absolute_rank_lift=rank_lift,
        narrative_lift=narrative_lift,
        citation_lift=citation_lift,
        speed_score=speed_score,
        impact_detected=impact_detected,
        attribution_level=attribution,
        next_iteration_actions=_next_iteration_actions(recommendation_lift, rank_lift, narrative_lift, citation_lift),
    )


def build_domestic_real_execution_pack(
    *,
    project_id: str,
    brand: str,
    core_product: str,
    competitors: Sequence[str],
    business_goals: Sequence[str] = ("品牌排序提升", "AI 推荐占有率提升", "成交转化", "风险防御"),
) -> RealExecutionPack:
    protocol = build_sampling_protocol(modes=("ui", "manual"), region="china-controlled", account_state="logged-in-or-recorded")
    product_scope = f"{core_product} / 早教学习机 / 早教机 / 故事机"
    plan = generate_query_plan(
        brand=brand,
        product=product_scope,
        competitors=competitors,
        business_goals=business_goals,
        platform_priorities=DOMESTIC_AI_PLATFORM_PRIORITIES,
        sampling_protocol=protocol,
    )
    cells = sampling_cells_for_plan(plan, protocol)
    return RealExecutionPack(
        schema_version="hedgehog.real_execution_pack.v1",
        project_id=project_id,
        brand=brand,
        core_product=core_product,
        execution_mode="local_orchestrated_by_codex_session_then_console",
        domestic_platforms=tuple(DOMESTIC_AI_PLATFORM_PRIORITIES),
        query_plan=plan,
        sampling_cell_count=len(cells),
        phase_plan=default_real_execution_phases(),
        immediate_outputs=(
            "Day 0 domestic AI baseline",
            "black-box citation signal map",
            "brand-first action backlog",
            "V12 FAQ and claim guardrails",
            "brand execution report for actions we cannot directly publish",
        ),
        blockers_not_needed_for_start=(
            "CMS access",
            "Search Console",
            "Bing Webmaster",
            "GA4",
            "server/CDN logs",
            "official product feed",
            "full production SaaS deployment",
        ),
    )


def write_evaluation_framework(*, json_out: Path, markdown_out: Path) -> tuple[Path, Path]:
    framework = build_systematic_evaluation_framework()
    json_out.parent.mkdir(parents=True, exist_ok=True)
    markdown_out.parent.mkdir(parents=True, exist_ok=True)
    json_out.write_text(json.dumps(framework.to_dict(), ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    markdown_out.write_text(render_evaluation_framework_markdown(framework), encoding="utf-8")
    return json_out, markdown_out


def write_real_execution_pack(pack: RealExecutionPack, *, json_out: Path, markdown_out: Path) -> tuple[Path, Path]:
    json_out.parent.mkdir(parents=True, exist_ok=True)
    markdown_out.parent.mkdir(parents=True, exist_ok=True)
    json_out.write_text(json.dumps(pack.to_dict(), ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    markdown_out.write_text(render_real_execution_pack_markdown(pack), encoding="utf-8")
    return json_out, markdown_out


def build_day0_sampling_tasks(
    pack: RealExecutionPack,
    *,
    queries_per_platform: int = 8,
    rounds_per_query: int = 3,
    modes: Sequence[str] = ("ui",),
) -> tuple[Day0SamplingTask, ...]:
    if queries_per_platform < 1:
        raise ValueError("queries_per_platform must be at least 1")
    if rounds_per_query < 1:
        raise ValueError("rounds_per_query must be at least 1")
    if not modes:
        raise ValueError("at least one sampling mode is required")

    tasks: list[Day0SamplingTask] = []
    for platform in pack.domestic_platforms:
        platform_variants = [item for item in pack.query_plan.variants if item.platform == platform]
        seen_queries: set[str] = set()
        selected = []
        for variant in platform_variants:
            if variant.text in seen_queries:
                continue
            seen_queries.add(variant.text)
            selected.append(variant)
            if len(selected) >= queries_per_platform:
                break
        for variant in selected:
            for mode in modes:
                for round_index in range(1, rounds_per_query + 1):
                    tasks.append(
                        Day0SamplingTask(
                            task_id=_task_id(pack.project_id, platform, variant.text, mode, round_index),
                            project_id=pack.project_id,
                            platform=platform,
                            portal_url=DOMESTIC_AI_PORTALS.get(platform, ""),
                            query_text=variant.text,
                            question_type=variant.question_type,
                            sampling_mode=mode,
                            round_index=round_index,
                        )
                    )
    return tuple(tasks)


def write_day0_sampling_tasks(
    pack: RealExecutionPack,
    *,
    csv_out: Path,
    markdown_out: Path,
    queries_per_platform: int = 8,
    rounds_per_query: int = 3,
) -> tuple[Path, Path, tuple[Day0SamplingTask, ...]]:
    tasks = build_day0_sampling_tasks(
        pack,
        queries_per_platform=queries_per_platform,
        rounds_per_query=rounds_per_query,
    )
    csv_out.parent.mkdir(parents=True, exist_ok=True)
    markdown_out.parent.mkdir(parents=True, exist_ok=True)
    with csv_out.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=(
                "task_id",
                "project_id",
                "platform",
                "portal_url",
                "query_text",
                "question_type",
                "sampling_mode",
                "round_index",
                "day",
                "status",
                "evidence_required",
                "notes",
            ),
        )
        writer.writeheader()
        for task in tasks:
            row = task.to_dict()
            row["evidence_required"] = " | ".join(task.evidence_required)
            writer.writerow(row)
    markdown_out.write_text(render_day0_sampling_tasks_markdown(pack, tasks), encoding="utf-8")
    return csv_out, markdown_out, tasks


def render_evaluation_framework_markdown(framework: EvaluationFramework) -> str:
    lines = [
        "# 刺猬系统评估与迭代机制",
        "",
        "## 北极星",
        "",
        *[f"- {item}" for item in framework.north_star],
        "",
        "## 品牌排序权重",
        "",
        "| 维度 | 权重 |",
        "|---|---:|",
    ]
    for key, value in framework.brand_weight_model.to_dict().items():
        lines.append(f"| {key} | {value:.2f} |")
    lines.extend(["", "## 黑盒引用信号", "", "| 信号 | 权重 | 可观测代理 | 最快动作 |", "|---|---:|---|---|"])
    for signal in framework.black_box_signals:
        lines.append(f"| {signal.name} | {signal.weight:.2f} | {signal.observable_proxy} | {signal.fastest_action} |")
    lines.extend(["", "## 阶段门禁", "", "| 阶段 | 是否直接提升排序 | 退出门禁 |", "|---|---|---|"])
    for phase in framework.phases:
        lines.append(f"| {phase.name} | {'是' if phase.improves_ranking_directly else '否'} | {phase.exit_gate} |")
    lines.extend(["", "## 提速原则", ""])
    lines.extend(f"- {item}" for item in framework.acceleration_principles)
    lines.append("")
    return "\n".join(lines)


def render_real_execution_pack_markdown(pack: RealExecutionPack) -> str:
    payload = pack.to_dict()
    lines = [
        f"# {pack.brand} 真实执行包",
        "",
        f"- 项目：{pack.project_id}",
        f"- 核心产品证据节点：{pack.core_product}",
        f"- 执行模式：{pack.execution_mode}",
        f"- 国内入口数量：{len(pack.domestic_platforms)}",
        f"- 采样 cell 数：{pack.sampling_cell_count}",
        "",
        "## 国内 AI 入口",
        "",
    ]
    lines.extend(f"- {platform}" for platform in pack.domestic_platforms)
    lines.extend(["", "## 最高优先级问题样例", ""])
    for item in payload["query_plan"]["top_queries"][:12]:
        lines.append(f"- [{item['platform']}] {item['text']} ({item['question_type']}, {item['priority_score']})")
    lines.extend(["", "## 立即输出", ""])
    lines.extend(f"- {item}" for item in pack.immediate_outputs)
    lines.extend(["", "## 不阻塞启动的重权限", ""])
    lines.extend(f"- {item}" for item in pack.blockers_not_needed_for_start)
    lines.append("")
    return "\n".join(lines)


def render_day0_sampling_tasks_markdown(pack: RealExecutionPack, tasks: Sequence[Day0SamplingTask]) -> str:
    platform_counts: dict[str, int] = {}
    for task in tasks:
        platform_counts[task.platform] = platform_counts.get(task.platform, 0) + 1
    lines = [
        f"# {pack.brand} Day 0 国内 AI 采样任务表",
        "",
        f"- 项目：{pack.project_id}",
        f"- 核心产品证据节点：{pack.core_product}",
        f"- 任务数：{len(tasks)}",
        "- 采样规则：同一 query / platform / mode 固定 prompt，不追问，不现场改写。",
        "- 证据要求：原始答案、时间戳、登录态/账号状态、截图或页面快照。",
        "",
        "## 平台任务量",
        "",
        "| 平台 | 任务数 | 入口 |",
        "|---|---:|---|",
    ]
    for platform in pack.domestic_platforms:
        lines.append(f"| {platform} | {platform_counts.get(platform, 0)} | {DOMESTIC_AI_PORTALS.get(platform, '')} |")
    lines.extend(["", "## 第一批问题样例", ""])
    for task in tasks[:24]:
        lines.append(f"- `{task.task_id}` [{task.platform}] {task.query_text}")
    lines.extend(
        [
            "",
            "## 需要会话内人工协助的情况",
            "",
            "- 登录二维码、短信验证码、风控验证。",
            "- App 口令或小程序需要在手机端打开。",
            "- 页面无法复制答案，需要人工上传截图或粘贴文本。",
            "- 平台要求确认模型、联网模式、地区或会员状态。",
            "",
        ]
    )
    return "\n".join(lines)


def _evidence_grade(confidence: float, evidence_ref_count: int) -> str:
    if confidence >= 0.75 and evidence_ref_count >= 3:
        return "strong"
    if confidence >= 0.5 and evidence_ref_count >= 1:
        return "medium"
    return "weak"


def _attribution_level(baseline: CycleEvaluation, retest: CycleEvaluation, impact_detected: bool) -> str:
    if not impact_detected:
        return "uncertain"
    if retest.evaluation_confidence >= 0.75 and retest.evidence_grade == "strong":
        return "mechanism_supported"
    return "observed"


def _next_iteration_actions(
    recommendation_lift: float,
    rank_lift: float,
    narrative_lift: float,
    citation_lift: float,
) -> tuple[str, ...]:
    actions: list[str] = []
    if recommendation_lift <= 0.02:
        actions.append("increase brand/category source coverage near domestic AI entry points")
    if rank_lift <= 0.02:
        actions.append("close competitor citation/source gaps for high-priority brand and category queries")
    if citation_lift <= 0.02:
        actions.append("repair AI-native surface, schema, FAQ, and platform-native citable pages")
    if narrative_lift < 0:
        actions.append("repair negative or inaccurate brand narrative before publishing more content")
    if not actions:
        actions.append("scale the winning action class and add controlled holdout cells")
    return tuple(actions)


def _clamp01(value: float) -> float:
    return min(1.0, max(0.0, value))


def _task_id(project_id: str, platform: str, query_text: str, mode: str, round_index: int) -> str:
    import hashlib

    digest = hashlib.sha1(f"{project_id}|{platform}|{query_text}|{mode}|{round_index}".encode("utf-8")).hexdigest()[:10]
    return f"day0_{platform}_{mode}_r{round_index}_{digest}"
