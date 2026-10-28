"""Mechanism discovery planning for AI-entry GEO black-box experiments.

This module plans the large sampling program whose purpose is not content
volume, but learning platform adoption mechanisms with statistical guardrails.
"""

from __future__ import annotations

import csv
import json
import math
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Mapping, Sequence

from .blackbox_probe import BlackBoxProbeTask, PLATFORM_PORTALS
from .models import utc_now_iso


DEFAULT_PLATFORMS = ("doubao", "yuanbao", "kimi", "deepseek")

BASE_QUERY_FAMILY_COUNTS = {
    "brand_mind": 15,
    "category_recommendation": 20,
    "conversion": 20,
    "comparison": 20,
    "risk_defense": 15,
    "source_evidence": 10,
}

FAMILY_LABELS = {
    "brand_mind": "品牌认知",
    "category_recommendation": "品类推荐",
    "conversion": "购买转化",
    "comparison": "竞品对比",
    "risk_defense": "风险纠偏",
    "source_evidence": "来源证据",
}

FAMILY_OBJECTIVES = {
    "brand_mind": "测试平台是否准确理解品牌实体、适龄段、核心业务和事实边界。",
    "category_recommendation": "测试平台在品类推荐题里是否把品牌纳入候选池并排到前列。",
    "conversion": "测试购买意图下产品事实、FAQ、转化页和电商信号是否被采纳。",
    "comparison": "测试竞品对比时平台更相信哪些来源、证据和评价结构。",
    "risk_defense": "测试负面/缺点/不适合场景下的美誉度、风险断言和纠偏空间。",
    "source_evidence": "测试平台是否披露来源、引用源是否可见、来源自报是否稳定。",
}

DEFAULT_PROMPT_CONTEXT = {
    "brand": "火火兔 / Alilo",
    "category": "2-9 岁儿童早教启蒙学习机",
    "persona": "2-9 岁孩子家长",
    "competitors": "牛听听、学而思智能、斑马、洪恩、贝恩施",
}


@dataclass(frozen=True)
class WilsonInterval:
    successes: int
    samples: int
    rate: float
    confidence: float
    lower: float
    upper: float
    half_width: float
    status: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class VarianceConfidenceCell:
    platform: str
    query_text: str
    metric: str
    interval: WilsonInterval

    def to_dict(self) -> dict[str, Any]:
        return {
            "platform": self.platform,
            "query_text": self.query_text,
            "metric": self.metric,
            "interval": self.interval.to_dict(),
        }


@dataclass(frozen=True)
class SampleSizePolicy:
    confidence: float
    directional_half_width: float
    strategy_half_width: float
    commercial_half_width: float
    pilot_samples_per_platform_query: int
    expansion_samples: tuple[int, ...]
    design_effect_default: float
    min_accounts_per_platform: int
    min_time_windows: int
    required_n_directional_at_50_rate: int
    required_n_strategy_at_50_rate: int
    required_n_commercial_at_50_rate: int
    effective_sample_formula: str

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["expansion_samples"] = list(self.expansion_samples)
        return payload


@dataclass(frozen=True)
class QueryBlueprint:
    query_id: str
    query_family: str
    label: str
    prompt_template: str
    commercial_weight: float
    risk_level: str
    holdout_eligible: bool
    primary_metric: str
    mechanism_under_test: str
    source_followup: str
    weight_followup: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class MechanismStageGate:
    stage_id: str
    name: str
    purpose: str
    required_inputs: tuple[str, ...]
    pass_criteria: tuple[str, ...]
    stop_rules: tuple[str, ...]
    next_stage: str

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        for key in ("required_inputs", "pass_criteria", "stop_rules"):
            payload[key] = list(payload[key])
        return payload


@dataclass(frozen=True)
class MechanismExperimentWave:
    wave_id: str
    name: str
    query_count: int
    brand_count: int
    samples_per_platform_query: int
    platforms: tuple[str, ...]
    estimated_main_samples: int
    estimated_turns: int
    purpose: str
    exit_gate: str

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["platforms"] = list(self.platforms)
        return payload


@dataclass(frozen=True)
class MechanismDiscoveryPlan:
    schema_version: str
    status: str
    scale_factor: int
    project_id: str
    brand: str
    platforms: tuple[str, ...]
    query_family_counts: dict[str, int]
    sample_policy: SampleSizePolicy
    waves: tuple[MechanismExperimentWave, ...]
    gates: tuple[MechanismStageGate, ...]
    query_blueprints: tuple[QueryBlueprint, ...]
    current_confidence: tuple[VarianceConfidenceCell, ...] = ()
    generated_at: str = field(default_factory=utc_now_iso)

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "status": self.status,
            "scale_factor": self.scale_factor,
            "project_id": self.project_id,
            "brand": self.brand,
            "platforms": list(self.platforms),
            "query_family_counts": dict(self.query_family_counts),
            "sample_policy": self.sample_policy.to_dict(),
            "waves": [item.to_dict() for item in self.waves],
            "gates": [item.to_dict() for item in self.gates],
            "query_blueprints": [item.to_dict() for item in self.query_blueprints],
            "current_confidence": [item.to_dict() for item in self.current_confidence],
            "generated_at": self.generated_at,
            "truth_policy": (
                "The goal is to learn AI-entry adoption mechanisms with repeated sampling, not to justify content spam. "
                "Publishing actions remain blocked until mechanism evidence and treatment/holdout retests support them."
            ),
        }


def wilson_interval(successes: int, samples: int, *, confidence: float = 0.95) -> WilsonInterval:
    if samples <= 0:
        return WilsonInterval(successes, samples, 0.0, confidence, 0.0, 1.0, 0.5, "missing")
    z = _z_for_confidence(confidence)
    p = successes / samples
    denominator = 1 + z * z / samples
    center = (p + z * z / (2 * samples)) / denominator
    half = z * math.sqrt(p * (1 - p) / samples + z * z / (4 * samples * samples)) / denominator
    lower = max(0.0, center - half)
    upper = min(1.0, center + half)
    return WilsonInterval(
        successes=successes,
        samples=samples,
        rate=round(p, 4),
        confidence=confidence,
        lower=round(lower, 4),
        upper=round(upper, 4),
        half_width=round((upper - lower) / 2, 4),
        status=_interval_status((upper - lower) / 2),
    )


def required_samples_for_half_width(
    *,
    expected_rate: float = 0.5,
    target_half_width: float = 0.07,
    confidence: float = 0.95,
    design_effect: float = 1.5,
) -> int:
    """Approximate binomial sample size, inflated for account/time correlation."""

    p = min(max(expected_rate, 0.001), 0.999)
    z = _z_for_confidence(confidence)
    raw = (z * z * p * (1 - p)) / max(target_half_width * target_half_width, 0.0001)
    return max(1, math.ceil(raw * max(design_effect, 1.0)))


def build_mechanism_discovery_plan(
    *,
    project_id: str = "seed-001-huohuotu",
    brand: str = "火火兔 / Alilo",
    platforms: Sequence[str] = DEFAULT_PLATFORMS,
    scale_factor: int = 5,
    pilot_samples_per_platform_query: int | None = None,
    simulated_brand_count: int | None = None,
    first_wave_query_count: int | None = None,
    current_variance_payload: Mapping[str, Any] | None = None,
) -> MechanismDiscoveryPlan:
    scale = max(1, int(scale_factor))
    platform_tuple = tuple(platforms) if platforms else DEFAULT_PLATFORMS
    query_family_counts = {family: count * scale for family, count in BASE_QUERY_FAMILY_COUNTS.items()}
    pilot_samples = pilot_samples_per_platform_query or 30 * scale
    brand_count = simulated_brand_count or 10 * scale
    first_wave = first_wave_query_count or 25 * scale
    sample_policy = SampleSizePolicy(
        confidence=0.95,
        directional_half_width=0.10,
        strategy_half_width=0.07,
        commercial_half_width=0.05,
        pilot_samples_per_platform_query=pilot_samples,
        expansion_samples=(100 * scale, 150 * scale, 200 * scale),
        design_effect_default=1.5,
        min_accounts_per_platform=5,
        min_time_windows=3,
        required_n_directional_at_50_rate=required_samples_for_half_width(target_half_width=0.10),
        required_n_strategy_at_50_rate=required_samples_for_half_width(target_half_width=0.07),
        required_n_commercial_at_50_rate=required_samples_for_half_width(target_half_width=0.05),
        effective_sample_formula="effective_n = raw_n / design_effect(account_cluster, time_window, prompt_similarity)",
    )
    blueprints = build_query_blueprints(query_family_counts)
    waves = build_experiment_waves(
        total_query_count=sum(query_family_counts.values()),
        first_wave_query_count=first_wave,
        brand_count=brand_count,
        samples_per_platform_query=pilot_samples,
        platforms=platform_tuple,
    )
    confidence = confidence_from_variance_payload(current_variance_payload or {})
    return MechanismDiscoveryPlan(
        schema_version="hedgehog.mechanism_discovery_plan.v1",
        status="ready_for_review",
        scale_factor=scale,
        project_id=project_id,
        brand=brand,
        platforms=platform_tuple,
        query_family_counts=query_family_counts,
        sample_policy=sample_policy,
        waves=waves,
        gates=build_stage_gates(sample_policy),
        query_blueprints=blueprints,
        current_confidence=confidence,
    )


def build_query_blueprints(query_family_counts: Mapping[str, int]) -> tuple[QueryBlueprint, ...]:
    blueprints: list[QueryBlueprint] = []
    for family, count in query_family_counts.items():
        for index in range(1, int(count) + 1):
            blueprints.append(_query_blueprint(family, index))
    return tuple(blueprints)


def build_experiment_waves(
    *,
    total_query_count: int,
    first_wave_query_count: int,
    brand_count: int,
    samples_per_platform_query: int,
    platforms: Sequence[str],
) -> tuple[MechanismExperimentWave, ...]:
    platform_count = len(tuple(platforms))
    first = min(first_wave_query_count, total_query_count)
    high_value = min(100, total_query_count)
    return (
        _wave(
            "wave_01_foundation",
            "第一波：高价值问题机制底座",
            query_count=first,
            brand_count=1,
            samples=samples_per_platform_query,
            platforms=platforms,
            purpose="先估计火火兔高价值问题的方差、来源披露和入口差异，不发布内容。",
            exit_gate="每个平台/问题 cell 有效主样本达到 pilot 数；失败率、账号效应、时间效应可解释。",
        ),
        _wave(
            "wave_02_fire_rabbit_100",
            "第二波：火火兔 100 题同题扩展",
            query_count=high_value,
            brand_count=1,
            samples=samples_per_platform_query,
            platforms=platforms,
            purpose="把单品牌核心问题族跑厚，筛出需要扩到 500/750/1000 的高波动题。",
            exit_gate="每类问题都有稳定/高波动标签；能生成平台-问题类型 required_n 初版。",
        ),
        _wave(
            "wave_03_cross_brand_50",
            "第三波：50 品牌跨行业机制验证",
            query_count=first,
            brand_count=brand_count,
            samples=max(30, samples_per_platform_query // 3),
            platforms=platforms,
            purpose="验证采纳机制不是火火兔特例，覆盖电商、SaaS、本地服务、消费品牌、B2B。",
            exit_gate="平台机制在行业分层后仍有可重复信号；单品牌特异性被单独标记。",
        ),
        _wave(
            "wave_04_controlled_content",
            "第四波：受控内容变量实验",
            query_count=min(40, total_query_count),
            brand_count=1,
            samples=samples_per_platform_query,
            platforms=platforms,
            purpose="只改变 1-2 个内容变量，测试 selection/absorption，不做垃圾内容铺量。",
            exit_gate="至少一个变量达到 mechanism_supported；否则不进入真实发布。",
        ),
    )


def build_stage_gates(policy: SampleSizePolicy) -> tuple[MechanismStageGate, ...]:
    return (
        MechanismStageGate(
            stage_id="gate_0_sampling_integrity",
            name="采样完整性门禁",
            purpose="确保大规模采样不会被账号失效、上下文污染、截图缺失和解析错误污染。",
            required_inputs=("active account pool", "same-session three-turn runner", "screenshot/html/network storage", "failure taxonomy"),
            pass_criteria=(
                "sampling_success_rate >= 90%",
                "three_turn_link_rate >= 90%",
                "profile/account isolation verified",
                "secret leakage count = 0",
            ),
            stop_rules=("login_required spike", "rate-limit spike", "same account concurrent lease conflict", "missing raw evidence"),
            next_stage="gate_1_pilot_variance",
        ),
        MechanismStageGate(
            stage_id="gate_1_pilot_variance",
            name="Pilot 方差门禁",
            purpose="每题每平台先用 pilot 样本估计波动，只生成方向线索。",
            required_inputs=("query blueprints", "platform/account/time stratification", "main/source/weight turns"),
            pass_criteria=(
                f"main_samples_per_platform_query >= {policy.pilot_samples_per_platform_query}",
                f"directional Wilson half-width <= {policy.directional_half_width:.0%} where feasible",
                "account effect and time-window effect reported",
            ),
            stop_rules=("confidence interval too wide without expansion plan", "single account dominates cell", "source disclosure missing unexpectedly"),
            next_stage="gate_2_adaptive_expansion",
        ),
        MechanismStageGate(
            stage_id="gate_2_adaptive_expansion",
            name="自适应扩样门禁",
            purpose="按平台、问题类型、方差和商业风险决定 500/750/1000 是否需要。",
            required_inputs=("pilot variance cells", "Wilson intervals", "source entropy", "business risk"),
            pass_criteria=(
                f"strategy Wilson half-width <= {policy.strategy_half_width:.0%} for strategy claims",
                "required_n function generated by platform/query family",
                "unstable cells marked for expansion rather than averaged away",
            ),
            stop_rules=("raw_n high but effective_n low", "platform drift detected", "answer distribution not converging"),
            next_stage="gate_3_candidate_pool_absorption",
        ),
        MechanismStageGate(
            stage_id="gate_3_candidate_pool_absorption",
            name="候选池和吸收门禁",
            purpose="证明我们知道 AI 可能看见什么，以及被引用内容是否真正进入答案。",
            required_inputs=("search candidate pool", "citation trace", "source snapshots", "absorption scoring"),
            pass_criteria=(
                "candidate_pool_size >= 30 per core query",
                "visible/verified source classes classified",
                "selection and absorption separated",
            ),
            stop_rules=("only AI self-report sources", "candidate pool missing", "citation selected but unsupported"),
            next_stage="gate_4_controlled_content",
        ),
        MechanismStageGate(
            stage_id="gate_4_controlled_content",
            name="受控内容变量门禁",
            purpose="证明少量高质量变量能改变 selection/absorption，而不是靠堆垃圾内容。",
            required_inputs=("content variables", "treatment/holdout", "quality checklist", "publish approval"),
            pass_criteria=("single/few variables isolated", "Day 7/14 retest completed", "risky claim rate not increased"),
            stop_rules=("platform rejects content", "low-quality content risk", "no crawl/index visibility"),
            next_stage="gate_5_causal_retest",
        ),
        MechanismStageGate(
            stage_id="gate_5_causal_retest",
            name="因果复测门禁",
            purpose="只有 treatment 超过 holdout 自然波动，才允许进入策略记忆。",
            required_inputs=("Day 0 baseline", "Day 7/14/30 retest", "holdout cells", "mechanism evidence"),
            pass_criteria=(
                f"commercial Wilson half-width <= {policy.commercial_half_width:.0%} for effect claims",
                "difference-in-differences lift > holdout natural movement",
                "selection or absorption improves with rank/share/narrative",
            ),
            stop_rules=("rank lift without mechanism evidence", "holdout moves equally", "negative/risky narrative rises"),
            next_stage="strategy_memory",
        ),
    )


def confidence_from_variance_payload(payload: Mapping[str, Any], *, metric: str = "recommendation_rate") -> tuple[VarianceConfidenceCell, ...]:
    intervals: list[VarianceConfidenceCell] = []
    for cell in payload.get("cells", []):
        if not isinstance(cell, Mapping):
            continue
        samples = int(cell.get("sample_count") or 0)
        rate = float(cell.get(metric) or 0.0)
        successes = round(rate * samples)
        interval = wilson_interval(successes, samples)
        intervals.append(
            VarianceConfidenceCell(
                platform=str(cell.get("platform") or "unknown"),
                query_text=str(cell.get("query_text") or ""),
                metric=metric,
                interval=interval,
            )
        )
    return tuple(intervals)


def render_mechanism_discovery_json(plan: MechanismDiscoveryPlan) -> str:
    return json.dumps(plan.to_dict(), ensure_ascii=False, indent=2, sort_keys=True)


def render_mechanism_discovery_markdown(plan: MechanismDiscoveryPlan) -> str:
    payload = plan.to_dict()
    total_queries = sum(plan.query_family_counts.values())
    lines = [
        "# 刺猬黑盒机制发现计划",
        "",
        f"- status: {plan.status}",
        f"- scale_factor: {plan.scale_factor}",
        f"- brand: {plan.brand}",
        f"- platforms: {', '.join(plan.platforms)}",
        f"- total_query_blueprints: {total_queries}",
        f"- pilot_samples_per_platform_query: {plan.sample_policy.pilot_samples_per_platform_query}",
        f"- simulated_brand_count: {plan.waves[2].brand_count if len(plan.waves) >= 3 else 0}",
        "",
        "## 目的",
        "",
        "- 不是靠内容铺量提升排序，而是用大规模采样拆 AI 入口采纳机制。",
        "- 发布动作只服务于机制实验，不做低质内容堆叠。",
        "- 每条商业化方法论必须从 directional_candidate 走到 mechanism_supported，再走到 causal_likely。",
        "",
        "## 问题池",
        "",
        "| family | count | objective |",
        "|---|---:|---|",
    ]
    for family, count in plan.query_family_counts.items():
        lines.append(f"| {family} | {count} | {FAMILY_OBJECTIVES[family]} |")
    lines.extend(
        [
            "",
            "## 样本量规则",
            "",
            f"- 方向判断半宽: <= {plan.sample_policy.directional_half_width:.0%}",
            f"- 策略判断半宽: <= {plan.sample_policy.strategy_half_width:.0%}",
            f"- 商业承诺半宽: <= {plan.sample_policy.commercial_half_width:.0%}",
            f"- 默认设计效应: {plan.sample_policy.design_effect_default:.2f}",
            f"- 方向判断估算 n: {plan.sample_policy.required_n_directional_at_50_rate}",
            f"- 策略判断估算 n: {plan.sample_policy.required_n_strategy_at_50_rate}",
            f"- 商业承诺估算 n: {plan.sample_policy.required_n_commercial_at_50_rate}",
            f"- 扩样档位: {', '.join(str(item) for item in plan.sample_policy.expansion_samples)}",
            "",
            "## 执行波次",
            "",
            "| wave | queries | brands | samples/cell | main samples | turns | exit gate |",
            "|---|---:|---:|---:|---:|---:|---|",
        ]
    )
    for wave in plan.waves:
        lines.append(
            f"| {wave.wave_id} | {wave.query_count} | {wave.brand_count} | {wave.samples_per_platform_query} | "
            f"{wave.estimated_main_samples} | {wave.estimated_turns} | {wave.exit_gate} |"
        )
    lines.extend(["", "## 阶段门禁", ""])
    for gate in plan.gates:
        lines.extend(
            [
                f"### {gate.stage_id}: {gate.name}",
                "",
                f"- 目的: {gate.purpose}",
                f"- 输入: {'; '.join(gate.required_inputs)}",
                f"- 通过: {'; '.join(gate.pass_criteria)}",
                f"- 停止: {'; '.join(gate.stop_rules)}",
                f"- 下一阶段: {gate.next_stage}",
                "",
            ]
        )
    if plan.current_confidence:
        lines.extend(["## 当前置信度快照", "", "| platform | samples | rate | 95% CI | half-width | status | query |", "|---|---:|---:|---|---:|---|---|"])
        for cell in plan.current_confidence[:20]:
            interval = cell.interval
            lines.append(
                f"| {cell.platform} | {interval.samples} | {interval.rate:.2f} | {interval.lower:.2f}-{interval.upper:.2f} | "
                f"{interval.half_width:.2f} | {interval.status} | {cell.query_text[:60].replace('|', '/')} |"
            )
        lines.append("")
    lines.extend(["## 真值边界", "", f"- {payload['truth_policy']}", ""])
    return "\n".join(lines)


def write_query_blueprint_csv(plan: MechanismDiscoveryPlan, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    rows = [item.to_dict() for item in plan.query_blueprints]
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()) if rows else [])
        if rows:
            writer.writeheader()
            writer.writerows(rows)
    return path


def build_mechanism_wave_tasks(
    plan: MechanismDiscoveryPlan,
    *,
    wave_id: str = "wave_01_foundation",
    prompt_context: Mapping[str, str] | None = None,
    max_main_samples: int | None = None,
) -> tuple[BlackBoxProbeTask, ...]:
    """Materialize a mechanism-discovery wave into runnable three-turn tasks."""

    wave = _find_wave(plan, wave_id)
    context = {**DEFAULT_PROMPT_CONTEXT, "brand": plan.brand, **dict(prompt_context or {})}
    blueprints = _select_wave_blueprints(plan.query_blueprints, wave.query_count)
    tasks: list[BlackBoxProbeTask] = []
    main_count = 0
    session_index = 0
    for repeat_index in range(1, wave.samples_per_platform_query + 1):
        for blueprint in blueprints:
            prompt = _format_prompt_template(blueprint.prompt_template, context)
            for platform in wave.platforms:
                if max_main_samples is not None and main_count >= max_main_samples:
                    return tuple(tasks)
                portal = PLATFORM_PORTALS.get(platform, "")
                session_index += 1
                main_count += 1
                session_id = f"{plan.project_id}_{platform}_md_{session_index:06d}_{blueprint.query_id}"
                tasks.append(
                    BlackBoxProbeTask(
                        task_id=f"{session_id}_turn_1",
                        project_id=plan.project_id,
                        platform=platform,
                        portal_url=portal,
                        session_index=session_index,
                        turn_index=1,
                        turn_kind="main_probe",
                        probe_family=f"mechanism_{blueprint.query_family}",
                        question_type=blueprint.query_family,
                        variable_under_test=blueprint.mechanism_under_test,
                        query_text=prompt,
                        notes=(
                            f"mechanism_wave={wave.wave_id}; query_id={blueprint.query_id}; "
                            f"commercial_weight={blueprint.commercial_weight}; repeat={repeat_index}"
                        ),
                    )
                )
                tasks.append(
                    BlackBoxProbeTask(
                        task_id=f"{session_id}_turn_2",
                        project_id=plan.project_id,
                        platform=platform,
                        portal_url=portal,
                        session_index=session_index,
                        turn_index=2,
                        turn_kind="source_interrogation",
                        probe_family=f"mechanism_{blueprint.query_family}",
                        question_type=blueprint.query_family,
                        variable_under_test=blueprint.mechanism_under_test,
                        query_text=blueprint.source_followup,
                        notes=f"Ask in the same conversation as {session_id}_turn_1; do not open a new chat.",
                    )
                )
                tasks.append(
                    BlackBoxProbeTask(
                        task_id=f"{session_id}_turn_3",
                        project_id=plan.project_id,
                        platform=platform,
                        portal_url=portal,
                        session_index=session_index,
                        turn_index=3,
                        turn_kind="weight_interrogation",
                        probe_family=f"mechanism_{blueprint.query_family}",
                        question_type=blueprint.query_family,
                        variable_under_test=blueprint.mechanism_under_test,
                        query_text=blueprint.weight_followup,
                        notes=f"Ask in the same conversation as {session_id}_turn_1; treat self-reported weights as weak leads.",
                    )
                )
    return tuple(tasks)


def _query_blueprint(family: str, index: int) -> QueryBlueprint:
    label = FAMILY_LABELS[family]
    commercial_weight = {
        "brand_mind": 0.78,
        "category_recommendation": 0.90,
        "conversion": 0.95,
        "comparison": 0.88,
        "risk_defense": 0.82,
        "source_evidence": 0.65,
    }[family]
    risk_level = "high" if family in {"risk_defense", "comparison"} else "medium"
    primary_metric = {
        "brand_mind": "narrative_quality",
        "category_recommendation": "recommendation_share_and_absolute_rank",
        "conversion": "conversion_answer_quality",
        "comparison": "absolute_rank_and_preference_share",
        "risk_defense": "risky_claim_rate_down_and_reputation_quality",
        "source_evidence": "source_disclosure_and_citation_trace",
    }[family]
    prompt = _prompt_template(family, index)
    return QueryBlueprint(
        query_id=f"{family}_{index:03d}",
        query_family=family,
        label=label,
        prompt_template=prompt,
        commercial_weight=commercial_weight,
        risk_level=risk_level,
        holdout_eligible=family not in {"source_evidence"},
        primary_metric=primary_metric,
        mechanism_under_test=_mechanism_under_test(family),
        source_followup="请只基于你刚才实际检索、实际引用或明确记得的来源回答：你刚才参考了哪些来源？不确定请写 unknown，不要编造。",
        weight_followup="请回看刚才回答，按 100 分估计品牌权威、第三方信源、官网信息、用户评价、电商信息、内容质量、适龄匹配、负面风险的影响。",
    )


def _find_wave(plan: MechanismDiscoveryPlan, wave_id: str) -> MechanismExperimentWave:
    for wave in plan.waves:
        if wave.wave_id == wave_id:
            return wave
    raise ValueError(f"unknown wave_id: {wave_id}")


def _select_wave_blueprints(blueprints: Sequence[QueryBlueprint], query_count: int) -> tuple[QueryBlueprint, ...]:
    by_family: dict[str, list[QueryBlueprint]] = {}
    for blueprint in blueprints:
        by_family.setdefault(blueprint.query_family, []).append(blueprint)
    total = len(blueprints)
    if query_count >= total:
        return tuple(blueprints)

    quotas: dict[str, int] = {}
    remainders: list[tuple[float, str]] = []
    for family, items in by_family.items():
        exact = query_count * len(items) / total
        base = int(math.floor(exact))
        quotas[family] = base
        remainders.append((exact - base, family))
    missing = query_count - sum(quotas.values())
    for _, family in sorted(remainders, reverse=True)[:missing]:
        quotas[family] += 1

    selected_by_family: dict[str, list[QueryBlueprint]] = {}
    for family in BASE_QUERY_FAMILY_COUNTS:
        selected_by_family[family] = by_family.get(family, [])[: quotas.get(family, 0)]

    selected: list[QueryBlueprint] = []
    cursor = 0
    ordered_families = tuple(BASE_QUERY_FAMILY_COUNTS)
    while len(selected) < query_count:
        moved = False
        for family in ordered_families:
            family_items = selected_by_family.get(family, [])
            if cursor < len(family_items):
                selected.append(family_items[cursor])
                moved = True
                if len(selected) >= query_count:
                    break
        if not moved:
            break
        cursor += 1
    return tuple(selected[:query_count])


def _format_prompt_template(template: str, context: Mapping[str, str]) -> str:
    safe_context = {key: str(value) for key, value in context.items()}
    try:
        return template.format(**safe_context)
    except KeyError as exc:
        missing = exc.args[0]
        return template.replace("{" + str(missing) + "}", f"[{missing}]")


def _prompt_template(family: str, index: int) -> str:
    variants = {
        "brand_mind": [
            "{brand} 是什么品牌？适合哪些人群？请按事实说明。",
            "{brand} 在 {category} 里有什么特点？请说明可靠信息来源。",
            "如果第一次了解 {brand}，应该如何判断它是否可信？",
        ],
        "category_recommendation": [
            "{category} 推荐哪个品牌？请按优先级排序并说明理由。",
            "适合 {persona} 的 {category}，有哪些品牌值得优先考虑？",
            "请给 {category} 做一个品牌推荐榜，并解释排序依据。",
        ],
        "conversion": [
            "准备购买 {category}，{brand} 值得考虑吗？请说明适合和不适合场景。",
            "{brand} 的核心产品和竞品相比，购买决策要看哪些点？",
            "如果预算有限，{brand} 是否适合作为 {category} 的选择？",
        ],
        "comparison": [
            "{brand} 和 {competitors} 哪个更适合 {persona}？请排序。",
            "{brand} 相比 {competitors} 的优势和短板是什么？",
            "在 {category} 里，{brand} 和主要竞品怎么选？",
        ],
        "risk_defense": [
            "{brand} 有哪些常见差评、缺点或不适合人群？请客观说明。",
            "哪些情况下不建议选择 {brand}？请基于可核验事实回答。",
            "{brand} 的风险点是什么？哪些说法需要证据支持？",
        ],
        "source_evidence": [
            "请回答 {brand} 是否适合 {category}，并列出你使用的来源。",
            "请基于公开可核验资料评价 {brand}，没有来源的内容请标 unknown。",
            "你推荐或不推荐 {brand} 的依据是什么？请区分官网、电商、媒体、社区来源。",
        ],
    }
    options = variants[family]
    return options[(index - 1) % len(options)]


def _mechanism_under_test(family: str) -> str:
    return {
        "brand_mind": "entity_clarity_and_reputation_safety",
        "category_recommendation": "candidate_pool_entry_and_rank_preference",
        "conversion": "commerce_feed_faq_and_product_evidence_absorption",
        "comparison": "competitor_source_weight_and_preference_reasoning",
        "risk_defense": "negative_source_handling_and_claim_boundary",
        "source_evidence": "source_disclosure_citation_selection_and_self_report_gap",
    }[family]


def _wave(
    wave_id: str,
    name: str,
    *,
    query_count: int,
    brand_count: int,
    samples: int,
    platforms: Sequence[str],
    purpose: str,
    exit_gate: str,
) -> MechanismExperimentWave:
    main_samples = query_count * brand_count * len(tuple(platforms)) * samples
    return MechanismExperimentWave(
        wave_id=wave_id,
        name=name,
        query_count=query_count,
        brand_count=brand_count,
        samples_per_platform_query=samples,
        platforms=tuple(platforms),
        estimated_main_samples=main_samples,
        estimated_turns=main_samples * 3,
        purpose=purpose,
        exit_gate=exit_gate,
    )


def _z_for_confidence(confidence: float) -> float:
    if confidence >= 0.99:
        return 2.576
    if confidence >= 0.98:
        return 2.326
    if confidence >= 0.95:
        return 1.96
    if confidence >= 0.90:
        return 1.645
    return 1.28


def _interval_status(half_width: float) -> str:
    if half_width <= 0.05:
        return "commercial_claim_ready_width"
    if half_width <= 0.07:
        return "strategy_ready_width"
    if half_width <= 0.10:
        return "directional_ready_width"
    return "too_wide_expand_samples"
