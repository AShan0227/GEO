"""Hedgehog V3 product architecture, weights, dependencies, and references."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from typing import Any, Sequence

from .models import utc_now_iso


@dataclass(frozen=True)
class V3Reference:
    ref_id: str
    title: str
    url: str
    insight: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class V3Stage:
    stage_id: str
    name: str
    weight: float
    depends_on: tuple[str, ...]
    implemented_by: tuple[str, ...]
    inputs: tuple[str, ...]
    outputs: tuple[str, ...]
    success_gate: str
    reference_ids: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        for key in ("depends_on", "implemented_by", "inputs", "outputs", "reference_ids"):
            payload[key] = list(payload[key])
        return payload


@dataclass(frozen=True)
class HedgehogV3Plan:
    schema_version: str
    status: str
    north_star: tuple[str, ...]
    stages: tuple[V3Stage, ...]
    references: tuple[V3Reference, ...]
    generated_at: str = field(default_factory=utc_now_iso)

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "status": self.status,
            "north_star": list(self.north_star),
            "stage_count": len(self.stages),
            "weight_sum": round(sum(item.weight for item in self.stages), 4),
            "stages": [item.to_dict() for item in self.stages],
            "references": [item.to_dict() for item in self.references],
            "generated_at": self.generated_at,
            "execution_order": [item.stage_id for item in topological_stage_order(self.stages)],
            "v3_definition": (
                "Hedgehog V3 = AI entry probes + search candidate reconstruction + citation selection/absorption "
                "+ controlled content experiments + causal action attribution + strategy memory."
            ),
            "competitive_positioning": {
                "category": "AI search ranking growth managed system",
                "not_positioned_as": "low-price AI visibility monitoring dashboard",
                "market_layers_to_add": [
                    "Market/Competitor Intelligence Layer",
                    "Prompt Demand Layer",
                    "AI Traffic Attribution Layer",
                    "Commercial Packaging Layer",
                ],
                "core_gap_vs_global_enterprise_tools": [
                    "prompt volume data",
                    "GA4/GSC/server-log AI crawler attribution",
                    "customer-facing enterprise UI",
                    "large-scale data network",
                ],
                "core_advantage_to_build": [
                    "domestic AI entry sampling",
                    "citation absorption scoring",
                    "controlled content experiments",
                    "managed execution",
                    "treatment/holdout causal attribution",
                ],
            },
        }


REFERENCES: tuple[V3Reference, ...] = (
    V3Reference("geo_kdd", "GEO: Generative Engine Optimization", "https://arxiv.org/abs/2311.09735", "GEO is black-box visibility optimization for generative engines, not classic SEO."),
    V3Reference("citation_absorption", "From Citation Selection to Citation Absorption", "https://arxiv.org/abs/2604.25707", "Separate citation selection from answer absorption; citation count alone is insufficient."),
    V3Reference("geo_citation_lab", "geo-citation-lab", "https://github.com/yaojingang/geo-citation-lab", "Public dataset/pipeline pattern for selection and absorption features."),
    V3Reference("measure_once", "Don't Measure Once", "https://arxiv.org/abs/2604.07585", "AI visibility must be treated as a repeated-sample distribution."),
    V3Reference("uncertainty", "Quantifying Uncertainty in AI Visibility", "https://arxiv.org/abs/2603.08924", "Use confidence/uncertainty rather than one-off rank claims."),
    V3Reference("mageo", "MAGEO", "https://github.com/Wu-beining/MAGEO", "Reusable strategy learning and memory-driven optimization."),
    V3Reference("agentic_geo", "AgenticGEO", "https://github.com/AIcling/agentic_geo", "Self-evolving loop for GEO actions and feedback."),
    V3Reference("sageo", "SAGEO Arena", "https://arxiv.org/abs/2602.12187", "Search-augmented GEO depends on search, retrieval, reranking, and generation layers."),
    V3Reference("profound", "Profound", "https://www.tryprofound.com/", "Reference for real front-end sampling, prompt volumes, AI crawler/server-log analytics, and AI referral attribution."),
    V3Reference("scrunch", "Scrunch AI", "https://scrunch.com/", "Reference for AXP / AI-native surface and agent-readable website experience."),
    V3Reference("athena", "AthenaHQ", "https://athenahq.ai/", "Reference for citation intelligence, GA4/GSC integrations, enterprise workflow, and action operations."),
    V3Reference("llmsight", "LLMSight", "https://llmsight.ai/", "Reference for confidence intervals, repeated sampling, and adaptive sample sizing."),
    V3Reference("rankscale", "Rankscale", "https://rankscale.ai/", "Reference for query fan-out, source analysis, shopping AI, and multi-engine credit systems."),
    V3Reference("writesonic", "Writesonic GEO", "https://writesonic.com/geo", "Reference for Action Center and workflow packaging; Hedgehog adds causal attribution."),
    V3Reference("ahrefs_semrush", "Ahrefs Brand Radar / Semrush AI Visibility", "https://ahrefs.com/brand-radar", "Reference for search data, prompt demand data, and SEO-data-backed AI visibility."),
    V3Reference("otterly_peec", "OtterlyAI / Peec AI", "https://otterly.ai/", "Reference for self-serve AI visibility monitoring and prompt/model quota packaging."),
)


def build_hedgehog_v3_plan() -> HedgehogV3Plan:
    stages = (
        V3Stage(
            "query_and_guardrail_layer",
            "问题池、品效权重、事实红线",
            0.05,
            (),
            ("geo_core/query_strategy.py", "geo_core/real_validation_readiness.py", "geo_core/sensitive_data.py", "geo_core/customer_connectors.py"),
            ("brand facts", "competitors", "claim guardrails", "query families", "search demand seeds", "conversion value"),
            ("weighted query pool", "claim safety constraints", "prompt demand backlog"),
            "每个问题必须有 query_family、商业权重、风险等级、复测用途和 prompt demand 权重。",
            ("geo_kdd", "ahrefs_semrush", "profound", "rankscale"),
        ),
        V3Stage(
            "enterprise_signal_layer",
            "Prompt Demand、AI crawler 和商业信号层",
            0.08,
            ("query_and_guardrail_layer",),
            ("geo_core/customer_connectors.py", "geo_core/free_data_sources.py", "geo_core/site_adoption_audit.py", "geo_core/ai_native_surface.py"),
            ("GSC/Bing/GA4/server logs", "AI crawler logs", "search volume", "prompt volume", "shopping feed", "AI referral"),
            ("prompt demand score", "AI crawler visibility", "AI traffic attribution inputs", "shopping AI candidate signals"),
            "没有 prompt demand / 搜索需求 / AI crawler 或 GA4/GSC 证据时，问题权重只能标记为人工假设。",
            ("profound", "athena", "ahrefs_semrush", "rankscale", "scrunch"),
        ),
        V3Stage(
            "ai_entry_probe_lab",
            "大量真实 AI 入口采样",
            0.17,
            ("query_and_guardrail_layer", "enterprise_signal_layer"),
            ("geo_core/browser_account_pool.py", "geo_core/browser_ui_executor.py", "geo_core/sample_variance.py"),
            ("weighted query pool", "account pool", "platform profiles"),
            ("raw answers", "screenshots", "snapshots", "variance report", "confidence interval"),
            "同平台/同问题/多账号样本进入方差报告和置信区间，低样本只标记方向线索。",
            ("measure_once", "uncertainty", "llmsight", "profound", "otterly_peec"),
        ),
        V3Stage(
            "search_candidate_lab",
            "搜索候选池重建",
            0.14,
            ("query_and_guardrail_layer", "enterprise_signal_layer"),
            ("geo_core/search_candidate_lab.py", "geo_core/source_evidence_map.py"),
            ("query pool", "traditional search results", "AI visible URLs", "source snapshots", "shopping feed", "query fan-out"),
            ("candidate universe", "owner/channel/source gaps", "candidate source snapshots", "shopping AI source set"),
            "每个高价值问题必须有候选池；没有候选池不能解释 AI 为什么可能看不到品牌。",
            ("sageo", "rankscale", "ahrefs_semrush"),
        ),
        V3Stage(
            "citation_trace_absorption_lab",
            "引用选择 + 引用吸收",
            0.18,
            ("ai_entry_probe_lab", "search_candidate_lab"),
            ("geo_core/citation_lab.py", "geo_core/citation_absorption.py", "geo_core/platform_preference.py"),
            ("raw answers", "native citations", "candidate snapshots", "page text"),
            ("visible/self-reported/inferred/verified traces", "absorption scores", "platform citation profiles"),
            "平台权重只能由 visible/verified/absorbed 证据更新，自报来源只能做线索。",
            ("citation_absorption", "geo_citation_lab"),
        ),
        V3Stage(
            "controlled_content_lab",
            "受控内容实验站和内容质量函数",
            0.12,
            ("search_candidate_lab", "citation_trace_absorption_lab"),
            ("geo_core/controlled_content_lab.py", "geo_core/ai_native_surface.py", "geo_core/content_methodology.py"),
            ("candidate gaps", "absorption gaps", "claim guardrails"),
            ("controlled test cells", "content quality variables", "AI-native assets"),
            "先在受控变量里证明结构/证据/渠道有效，再扩大到客户大规模发布。",
            ("citation_absorption", "mageo", "scrunch"),
        ),
        V3Stage(
            "action_experiment_library",
            "Action Center、动作实验库和分批发布",
            0.10,
            ("controlled_content_lab", "citation_trace_absorption_lab"),
            ("geo_core/content_experiment.py", "geo_core/action_experiment_design.py", "geo_core/auto_execution_engine.py"),
            ("ranked actions", "controlled cells", "approval rules"),
            ("treatment batches", "holdout batches", "publish queue"),
            "每个动作必须绑定机制假设、目标指标、影响问题族和复测日。",
            ("agentic_geo", "mageo", "writesonic", "athena"),
        ),
        V3Stage(
            "causal_attribution_engine",
            "因果归因、AI traffic 和同题复测",
            0.08,
            ("action_experiment_library", "ai_entry_probe_lab", "enterprise_signal_layer"),
            ("geo_core/retest_runner.py", "geo_core/experiment_memory.py", "geo_core/customer_connectors.py"),
            ("baseline", "post-publish retest", "holdout metrics", "mechanism evidence", "AI referral", "GA4/GSC/server log"),
            ("adjusted lift", "attribution level", "strategy memory updates", "AI traffic attribution"),
            "没有 treatment/holdout/同题复测，不允许写成排序提升因果；没有 traffic/log 证据，不把成交转化说死。",
            ("measure_once", "uncertainty", "profound", "athena"),
        ),
        V3Stage(
            "strategy_memory_engine",
            "平台分层采纳函数和策略记忆",
            0.04,
            ("causal_attribution_engine", "citation_trace_absorption_lab"),
            ("geo_core/platform_preference.py", "geo_core/experiment_memory.py", "geo_core/action_weight_engine.py"),
            ("attribution reports", "absorption observations", "platform profiles"),
            ("platform adoption priors", "action p_effect updates", "content methodology"),
            "只有机制证据 + 复测归因支持，才能小步更新平台策略函数。",
            ("mageo", "agentic_geo"),
        ),
        V3Stage(
            "commercial_packaging_layer",
            "商业包装、客户工作台和效果付费边界",
            0.04,
            ("causal_attribution_engine", "strategy_memory_engine"),
            ("geo_core/saas_runtime.py", "geo_core/saas_models.py", "geo_core/saas_app.py", "geo_core/saas_production.py"),
            ("attribution levels", "action status", "customer deliverables", "billing model"),
            ("diagnostic plan", "managed growth plan", "enterprise experiment plan", "effect-eligible metrics"),
            "客户可见承诺只绑定已验证北极星和归因等级；效果付费只按可复测的占有率、排序、美誉度指标结算。",
            ("writesonic", "athena", "otterly_peec"),
        ),
    )
    status = "ready" if validate_v3_plan(stages) == [] else "invalid"
    return HedgehogV3Plan(
        schema_version="hedgehog.v3_product_plan.v1",
        status=status,
        north_star=("AI recommendation share lift", "absolute AI rank lift", "narrative accuracy and reputation quality"),
        stages=stages,
        references=REFERENCES,
    )


def validate_v3_plan(stages: Sequence[V3Stage]) -> list[str]:
    errors: list[str] = []
    stage_ids = {item.stage_id for item in stages}
    weight_sum = round(sum(item.weight for item in stages), 4)
    if weight_sum != 1.0:
        errors.append(f"stage weights must sum to 1.0, got {weight_sum}")
    for stage in stages:
        for dependency in stage.depends_on:
            if dependency not in stage_ids:
                errors.append(f"{stage.stage_id} depends on unknown stage {dependency}")
        if not stage.implemented_by:
            errors.append(f"{stage.stage_id} has no implementation mapping")
    try:
        topological_stage_order(stages)
    except ValueError as exc:
        errors.append(str(exc))
    return errors


def topological_stage_order(stages: Sequence[V3Stage]) -> tuple[V3Stage, ...]:
    by_id = {stage.stage_id: stage for stage in stages}
    visited: set[str] = set()
    visiting: set[str] = set()
    ordered: list[V3Stage] = []

    def visit(stage_id: str) -> None:
        if stage_id in visited:
            return
        if stage_id in visiting:
            raise ValueError(f"cycle detected at {stage_id}")
        visiting.add(stage_id)
        stage = by_id[stage_id]
        for dependency in stage.depends_on:
            visit(dependency)
        visiting.remove(stage_id)
        visited.add(stage_id)
        ordered.append(stage)

    for stage in stages:
        visit(stage.stage_id)
    return tuple(ordered)


def render_hedgehog_v3_json(plan: HedgehogV3Plan) -> str:
    return json.dumps(plan.to_dict(), ensure_ascii=False, indent=2, sort_keys=True)


def render_hedgehog_v3_markdown(plan: HedgehogV3Plan) -> str:
    lines = [
        "# 刺猬 V3 产品方案",
        "",
        "## 北极星",
        "",
        "- AI 推荐占有率提升",
        "- 绝对 AI 排序提升",
        "- 品牌描述准确度和美誉度提升",
        "",
        "## V3 定义",
        "",
        "刺猬 V3 = AI 入口采样 + 搜索候选池重建 + 引用选择/吸收 + 受控内容实验 + 因果动作归因 + 策略记忆。",
        "",
        "商业目标不是交付建议，而是真实推动客户的 AI 推荐占有率、绝对排序和品牌美誉度。所有付费承诺必须绑定可复测指标、归因等级和事实红线。",
        "",
        "## 阶段、权重和依赖",
        "",
        "| order | stage | weight | depends_on | implemented_by | success_gate |",
        "|---:|---|---:|---|---|---|",
    ]
    for index, stage in enumerate(topological_stage_order(plan.stages), start=1):
        lines.append(
            f"| {index} | {stage.name} | {stage.weight:.2f} | {', '.join(stage.depends_on) or '-'} | "
            f"{', '.join(stage.implemented_by)} | {stage.success_gate} |"
        )
    lines.extend(["", "## 参考如何融入", ""])
    for ref in plan.references:
        lines.append(f"- {ref.title}: {ref.insight} ({ref.url})")
    lines.extend(
        [
            "",
            "## 竞品定位补充",
            "",
            "全球竞品多集中在 AI visibility monitoring、citation tracking、page audit、content recommendation 和 enterprise reporting。刺猬不应定位成低价监控工具，而应定位为 AI 搜索排序增长托管系统：监控 + 诊断 + 黑盒实验 + 执行动作 + 复测归因 + 策略记忆。",
            "",
            "竞品能力已拆进功能层：Profound 对应真实前端采样、Prompt Demand、AI crawler/server log；Scrunch 对应 AI-native surface/AXP；Athena 对应 Citation Intelligence、GA4/GSC 和企业工作流；LLMSight 对应置信区间和自适应采样；Rankscale 对应 query fan-out 和 shopping AI；Writesonic 对应 Action Center，但刺猬额外要求因果归因；Ahrefs/Semrush 对应搜索数据和 prompt demand 数据。",
            "",
            "V3 额外补四层：Market/Competitor Intelligence、Prompt Demand、AI Traffic Attribution、Commercial Packaging。",
            "",
            "## 不可越过的 Truth Gates",
            "",
            "- 没有重复采样和方差报告，不判断稳定排序。",
            "- 没有候选池，不解释 AI 为什么可能看不到品牌。",
            "- 没有 absorption，不把 citation count 当影响力。",
            "- 没有 treatment/holdout/同题复测，不写因果提升。",
            "- 没有事实红线审核，不放大规模发布。",
            "",
        ]
    )
    return "\n".join(lines)
