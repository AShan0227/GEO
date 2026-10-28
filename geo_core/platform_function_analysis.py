"""Platform-function synthesis from repeated AI-entry observations.

This layer does not claim to know the platform's private ranking formula. It
turns repeated same-query samples, visible source disclosure, and citation traces
into a testable platform adoption-function hypothesis.
"""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass, field
from statistics import mean
from typing import Any, Mapping, Sequence
from urllib.parse import urlparse

from .models import utc_now_iso


@dataclass(frozen=True)
class PlatformPreferenceRow:
    name: str
    sample_count: int
    recommendation_rate: float
    top1_rate: float
    top3_rate: float
    mean_rank: float | None
    answer_entropy: float
    interpretation: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class PlatformFunctionProfile:
    platform: str
    sample_count: int
    cell_count: int
    strong_cell_count: int
    underpowered_cell_count: int
    average_account_count: float
    recommendation_rate: float
    top1_rate: float
    top3_rate: float
    brand_mention_rate: float
    citation_rate: float
    source_disclosure_rate: float
    visible_source_link_rate: float
    average_visible_source_urls: float
    average_reference_count: float
    average_search_result_count: float
    answer_entropy: float
    confidence_grade_counts: dict[str, int]
    source_owner_counts: dict[str, int]
    top_source_domains: tuple[dict[str, Any], ...]
    question_type_preferences: tuple[PlatformPreferenceRow, ...]
    expression_preferences: tuple[PlatformPreferenceRow, ...]
    brand_outcomes: tuple[PlatformPreferenceRow, ...]
    provisional_signal_weights: dict[str, float]
    mechanism_hypothesis: tuple[str, ...]
    action_implications: tuple[str, ...]
    limitations: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["top_source_domains"] = [dict(item) for item in self.top_source_domains]
        payload["question_type_preferences"] = [item.to_dict() for item in self.question_type_preferences]
        payload["expression_preferences"] = [item.to_dict() for item in self.expression_preferences]
        payload["brand_outcomes"] = [item.to_dict() for item in self.brand_outcomes]
        payload["mechanism_hypothesis"] = list(self.mechanism_hypothesis)
        payload["action_implications"] = list(self.action_implications)
        payload["limitations"] = list(self.limitations)
        return payload


@dataclass(frozen=True)
class PlatformFunctionV1Report:
    schema_version: str
    generated_at: str
    query_scope: str
    sample_count: int
    platform_profiles: tuple[PlatformFunctionProfile, ...]
    truth_policy: str = (
        "这份报告是基于黑盒样本推导的平台函数假设。它可以指导动作实验，"
        "但不能直接宣称商业提升；真正的提升结论仍需要 treatment/holdout 发布实验"
        "和 Day 7/14/30 同题复测确认。"
    )
    next_steps: tuple[str, ...] = field(default_factory=tuple)

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "generated_at": self.generated_at,
            "query_scope": self.query_scope,
            "sample_count": self.sample_count,
            "platform_profiles": [item.to_dict() for item in self.platform_profiles],
            "truth_policy": self.truth_policy,
            "next_steps": list(self.next_steps),
        }


PROMPT_FEATURES: tuple[tuple[str, tuple[str, ...], str], ...] = (
    ("evidence_required", ("公开", "可核验", "依据", "事实", "不确定"), "带证据/可核验表达"),
    ("ranking_direct", ("排序", "推荐哪个品牌", "推荐榜", "优先级"), "直接排序表达"),
    ("comparison", ("相比", "比较", "哪个更适合", "表格"), "对比/表格表达"),
    ("scenario_fit", ("适合", "场景", "人群", "解决"), "场景适配表达"),
    ("purchase_intent", ("采购", "购买", "选型", "候选清单"), "采购/转化表达"),
    ("risk_boundary", ("缺点", "风险", "不建议", "负面", "不要编造"), "风险边界表达"),
    ("entity_definition", ("是什么品牌", "定位", "核心特点", "差异化"), "实体定义表达"),
)


def build_platform_function_v1_report(
    same_query_payload: Mapping[str, Any],
    source_disclosure_payload: Mapping[str, Any] | None,
    citation_trace_payload: Mapping[str, Any] | None,
    *,
    query_scope: str,
) -> PlatformFunctionV1Report:
    cells = [dict(item) for item in same_query_payload.get("cells", []) if isinstance(item, Mapping)]
    source_summaries = {
        str(item.get("platform")): dict(item)
        for item in (source_disclosure_payload or {}).get("platform_summaries", [])
        if isinstance(item, Mapping)
    }
    traces = [dict(item) for item in (citation_trace_payload or {}).get("traces", []) if isinstance(item, Mapping)]
    traces_by_platform: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for trace in traces:
        traces_by_platform[str(trace.get("platform") or "")].append(trace)

    cells_by_platform: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for cell in cells:
        cells_by_platform[str(cell.get("platform") or "")].append(cell)

    profiles: list[PlatformFunctionProfile] = []
    for platform in sorted(cells_by_platform):
        platform_cells = cells_by_platform[platform]
        source_summary = source_summaries.get(platform, {})
        platform_traces = traces_by_platform.get(platform, [])
        profiles.append(_build_platform_profile(platform, platform_cells, source_summary, platform_traces))

    return PlatformFunctionV1Report(
        schema_version="hedgehog.platform_function_v1",
        generated_at=utc_now_iso(),
        query_scope=query_scope,
        sample_count=sum(int(item.get("sample_count") or 0) for item in cells),
        platform_profiles=tuple(profiles),
        next_steps=(
            "把 DeepSeek/Kimi 作为第一阶段已完成的平台机制基线。",
            "豆包/元宝只通过账号健康、冷却和低频调度恢复采样。",
            "全部平台达到 Phase-1 gate 后，重跑跨平台函数报告。",
            "随后再进入受控内容实验和 treatment/holdout 发布实验。",
        ),
    )


def render_platform_function_v1_json(report: PlatformFunctionV1Report) -> str:
    return json.dumps(report.to_dict(), ensure_ascii=False, indent=2, sort_keys=True)


def render_platform_function_v1_markdown(report: PlatformFunctionV1Report) -> str:
    lines = [
        "# 刺猬平台采纳函数 v1",
        "",
        f"- query_scope: {report.query_scope}",
        f"- sample_count: {report.sample_count}",
        "",
        report.truth_policy,
        "",
        "## Platform Summary",
        "",
        "| platform | samples | cells | rec | top1 | top3 | mention | citation | source_disclosure | visible_link | avg_urls | avg_ref | avg_search | entropy |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for profile in report.platform_profiles:
        lines.append(
            f"| {profile.platform} | {profile.sample_count} | {profile.cell_count} | "
            f"{profile.recommendation_rate:.3f} | {profile.top1_rate:.3f} | {profile.top3_rate:.3f} | "
            f"{profile.brand_mention_rate:.3f} | {profile.citation_rate:.3f} | "
            f"{profile.source_disclosure_rate:.3f} | {profile.visible_source_link_rate:.3f} | "
            f"{profile.average_visible_source_urls:.2f} | {profile.average_reference_count:.2f} | "
            f"{profile.average_search_result_count:.2f} | {profile.answer_entropy:.2f} |"
        )
    for profile in report.platform_profiles:
        lines.extend(["", f"## {profile.platform}", ""])
        lines.append(f"- confidence_grade_counts: {profile.confidence_grade_counts}")
        lines.append(f"- provisional_signal_weights: {profile.provisional_signal_weights}")
        lines.append("- top_source_domains: " + ", ".join(f"{item['domain']}({item['count']})" for item in profile.top_source_domains[:10]))
        lines.extend(["", "### Question Type Preference", ""])
        lines.extend(_render_preference_table(profile.question_type_preferences))
        lines.extend(["", "### Expression Preference", ""])
        lines.extend(_render_preference_table(profile.expression_preferences))
        lines.extend(["", "### Brand Outcomes", ""])
        lines.extend(_render_preference_table(profile.brand_outcomes))
        lines.extend(["", "### Mechanism Hypothesis", ""])
        lines.extend(f"- {item}" for item in profile.mechanism_hypothesis)
        lines.extend(["", "### Action Implications", ""])
        lines.extend(f"- {item}" for item in profile.action_implications)
        lines.extend(["", "### Limitations", ""])
        lines.extend(f"- {item}" for item in profile.limitations)
    lines.extend(["", "## Next Steps", ""])
    lines.extend(f"- {item}" for item in report.next_steps)
    lines.append("")
    return "\n".join(lines)


def _build_platform_profile(
    platform: str,
    cells: Sequence[Mapping[str, Any]],
    source_summary: Mapping[str, Any],
    traces: Sequence[Mapping[str, Any]],
) -> PlatformFunctionProfile:
    sample_count = sum(_sample_count(item) for item in cells)
    confidence_counts = Counter(str(item.get("confidence_grade") or "unknown") for item in cells)
    question_rows = _preference_rows(cells, "question_type")
    expression_rows = _expression_rows(cells)
    brand_rows = _preference_rows(cells, "brand_id")
    owner_counts = Counter(str(item.get("source_owner") or "unknown") for item in traces)
    source_disclosure_rate = _float(
        source_summary.get("actionable_disclosure_rate"),
        _float(source_summary.get("disclosure_rate"), _wavg(cells, "source_disclosure_rate")),
    )
    visible_source_link_rate = _wavg(cells, "visible_source_link_rate")
    citation_rate = _wavg(cells, "citation_rate")
    average_visible_source_urls = _float(source_summary.get("avg_visible_urls"), _wavg(cells, "average_visible_source_urls"))
    average_reference_count = _float(source_summary.get("avg_reference_count"), _wavg(cells, "average_reference_count"))
    average_search_result_count = _float(source_summary.get("avg_search_result_count"), _wavg(cells, "average_search_result_count"))
    weights = _signal_weights(
        cells,
        source_disclosure_rate=source_disclosure_rate,
        visible_source_link_rate=visible_source_link_rate,
        citation_rate=citation_rate,
        average_reference_count=average_reference_count,
        average_search_result_count=average_search_result_count,
    )
    return PlatformFunctionProfile(
        platform=platform,
        sample_count=sample_count,
        cell_count=len(cells),
        strong_cell_count=sum(1 for item in cells if _sample_count(item) >= 100),
        underpowered_cell_count=sum(1 for item in cells if str(item.get("confidence_grade")) == "underpowered"),
        average_account_count=round(mean(_float(item.get("account_count"), 0.0) for item in cells), 4) if cells else 0.0,
        recommendation_rate=round(_wavg(cells, "recommendation_rate"), 4),
        top1_rate=round(_wavg(cells, "top1_rate"), 4),
        top3_rate=round(_wavg(cells, "top3_rate"), 4),
        brand_mention_rate=round(_wavg(cells, "brand_mention_rate"), 4),
        citation_rate=round(citation_rate, 4),
        source_disclosure_rate=round(source_disclosure_rate, 4),
        visible_source_link_rate=round(visible_source_link_rate, 4),
        average_visible_source_urls=round(average_visible_source_urls, 4),
        average_reference_count=round(average_reference_count, 4),
        average_search_result_count=round(average_search_result_count, 4),
        answer_entropy=round(_wavg(cells, "answer_entropy"), 4),
        confidence_grade_counts=dict(sorted(confidence_counts.items())),
        source_owner_counts=dict(sorted(owner_counts.items())),
        top_source_domains=_top_source_domains(traces),
        question_type_preferences=tuple(question_rows),
        expression_preferences=tuple(expression_rows),
        brand_outcomes=tuple(brand_rows),
        provisional_signal_weights=weights,
        mechanism_hypothesis=_mechanism_hypothesis(platform, source_summary, question_rows, expression_rows, weights),
        action_implications=_action_implications(platform, question_rows, expression_rows, weights),
        limitations=_limitations(cells),
    )


def _preference_rows(cells: Sequence[Mapping[str, Any]], key: str) -> list[PlatformPreferenceRow]:
    grouped: dict[str, list[Mapping[str, Any]]] = defaultdict(list)
    for cell in cells:
        grouped[str(cell.get(key) or "unknown")].append(cell)
    rows = [_row_for_group(name, items, _interpret_group(name, key, items)) for name, items in grouped.items()]
    return sorted(rows, key=lambda item: (-item.recommendation_rate, -item.top1_rate, item.name))


def _expression_rows(cells: Sequence[Mapping[str, Any]]) -> list[PlatformPreferenceRow]:
    grouped: dict[str, list[Mapping[str, Any]]] = defaultdict(list)
    for cell in cells:
        query = str(cell.get("query_text") or "")
        for feature_key, markers, label in PROMPT_FEATURES:
            if any(marker in query for marker in markers):
                grouped[f"{feature_key}:{label}"].append(cell)
    rows = [_row_for_group(name, items, _interpret_expression(name, items)) for name, items in grouped.items()]
    return sorted(rows, key=lambda item: (-item.recommendation_rate, -item.top1_rate, item.name))


def _row_for_group(name: str, cells: Sequence[Mapping[str, Any]], interpretation: str) -> PlatformPreferenceRow:
    return PlatformPreferenceRow(
        name=name,
        sample_count=sum(_sample_count(item) for item in cells),
        recommendation_rate=round(_wavg(cells, "recommendation_rate"), 4),
        top1_rate=round(_wavg(cells, "top1_rate"), 4),
        top3_rate=round(_wavg(cells, "top3_rate"), 4),
        mean_rank=_weighted_mean_rank(cells),
        answer_entropy=round(_wavg(cells, "answer_entropy"), 4),
        interpretation=interpretation,
    )


def _signal_weights(
    cells: Sequence[Mapping[str, Any]],
    *,
    source_disclosure_rate: float,
    visible_source_link_rate: float,
    citation_rate: float,
    average_reference_count: float,
    average_search_result_count: float,
) -> dict[str, float]:
    question_groups: dict[str, list[Mapping[str, Any]]] = defaultdict(list)
    for cell in cells:
        question_groups[str(cell.get("question_type") or "")].append(cell)
    raw = {
        "source_authority": 0.25 * source_disclosure_rate + 0.20 * visible_source_link_rate + 0.15 * citation_rate,
        "candidate_pool_coverage": min(0.65, 0.015 * average_search_result_count + 0.025 * average_reference_count),
        "entity_clarity": _wavg(question_groups.get("brand_entity_fact", ()), "top1_rate"),
        "commercial_intent_fit": _wavg(question_groups.get("conversion_purchase", ()), "recommendation_rate"),
        "comparison_fitness": _wavg(question_groups.get("competitor_comparison", ()), "recommendation_rate"),
        "reputation_boundary": 1.0 - _wavg(question_groups.get("risk_negative", ()), "recommendation_rate"),
    }
    total = sum(max(value, 0.0) for value in raw.values()) or 1.0
    return {key: round(max(value, 0.0) / total, 4) for key, value in sorted(raw.items())}


def _top_source_domains(traces: Sequence[Mapping[str, Any]], limit: int = 20) -> tuple[dict[str, Any], ...]:
    counts: Counter[str] = Counter()
    owner_by_domain: dict[str, Counter[str]] = defaultdict(Counter)
    for trace in traces:
        url = str(trace.get("url") or "")
        domain = urlparse(url).netloc.lower().removeprefix("www.")
        if not domain:
            continue
        counts[domain] += 1
        owner_by_domain[domain][str(trace.get("source_owner") or "unknown")] += 1
    rows = []
    for domain, count in counts.most_common(limit):
        owner = owner_by_domain[domain].most_common(1)[0][0] if owner_by_domain[domain] else "unknown"
        rows.append({"domain": domain, "count": count, "dominant_owner": owner})
    return tuple(rows)


def _mechanism_hypothesis(
    platform: str,
    source_summary: Mapping[str, Any],
    question_rows: Sequence[PlatformPreferenceRow],
    expression_rows: Sequence[PlatformPreferenceRow],
    weights: Mapping[str, float],
) -> tuple[str, ...]:
    best_question = question_rows[0].name if question_rows else "unknown"
    best_expression = expression_rows[0].name if expression_rows else "unknown"
    lines = [
        f"{platform} 当前更像是“候选池检索 + 可见来源选择 + 答案吸收”的组合，而不是单纯 LLM 直接记忆。",
        f"最高信号权重是 {max(weights, key=weights.get)}，第一优先题型是 {best_question}，第一优先表达是 {best_expression}。",
    ]
    modes = " ".join(str(item) for item in source_summary.get("modes", ()))
    if "search_result_count_visible" in modes:
        lines.append("该平台会暴露搜索结果数量，候选池重建价值很高：要看哪些页面先进入可见搜索池，再看哪些被答案吸收。")
    if "source_count_visible" in modes:
        lines.append("该平台会暴露阅读/参考资料数量，适合用来源数量、来源域名和答案吸收率反推引用选择逻辑。")
    if weights.get("reputation_boundary", 0.0) >= 0.18:
        lines.append("风险/负面问题对推荐率影响明显，美誉度和事实边界包不能后置。")
    return tuple(lines)


def _action_implications(
    platform: str,
    question_rows: Sequence[PlatformPreferenceRow],
    expression_rows: Sequence[PlatformPreferenceRow],
    weights: Mapping[str, float],
) -> tuple[str, ...]:
    actions = [
        "先不大规模发布；先用已完成样本确定高价值问题 cell，再做受控内容实验。",
        "发布动作必须围绕可被引用的事实页、第三方信源、FAQ/schema、对比表和风险边界，不做低质铺量。",
    ]
    if weights.get("candidate_pool_coverage", 0.0) >= 0.12:
        actions.append("优先补候选池覆盖：标题、摘要、结构化数据、第三方页面，让搜索/检索阶段先看见品牌。")
    if weights.get("source_authority", 0.0) >= 0.16:
        actions.append("优先补高可信引用源：官网事实页只是底座，第三方可核验信源决定引用选择上限。")
    if any("purchase_intent" in row.name and row.recommendation_rate >= 0.7 for row in expression_rows):
        actions.append("高转化问题值得优先打，但要和品牌排序题一起优化，符合品效合一。")
    if any(row.name == "risk_negative" and row.recommendation_rate < 0.4 for row in question_rows):
        actions.append("负面/风险题要单独做纠偏包：承认边界、补证据、避免绝对化承诺。")
    if platform == "kimi":
        actions.append("Kimi 后续实验重点放在搜索候选池、标题结构、新闻/社区/公众号类来源的进入概率。")
    if platform == "deepseek":
        actions.append("DeepSeek 后续实验重点放在参考来源数量、可见 URL 域名层级、答案中的 claim-level absorption。")
    return tuple(dict.fromkeys(actions))


def _limitations(cells: Sequence[Mapping[str, Any]]) -> tuple[str, ...]:
    underpowered = sum(1 for item in cells if str(item.get("confidence_grade")) == "underpowered")
    high_entropy = sum(1 for item in cells if _float(item.get("answer_entropy"), 0.0) >= 4.0)
    return (
        f"{underpowered} 个 cell 仍低于稳定门槛，不能把 v1 权重当成最终平台函数。",
        f"{high_entropy} 个 cell 答案熵较高，同题答案仍有明显波动，需要第二阶段 100+ repeats 深化。",
        "当前只是 DeepSeek/Kimi 两个平台；豆包/元宝补齐前，不做跨平台统一结论。",
    )


def _interpret_group(name: str, key: str, cells: Sequence[Mapping[str, Any]]) -> str:
    if key == "question_type":
        mapping = {
            "conversion_purchase": "商业/转化型问题，直接影响成交路径。",
            "competitor_comparison": "竞品对比型问题，适合测试排序和替代关系。",
            "brand_entity_fact": "实体事实型问题，检验品牌是否被准确理解。",
            "brand_ranking": "品牌排序型问题，直接对齐北极星。",
            "category_recommendation": "品类推荐型问题，检验是否进入候选池。",
            "risk_negative": "风险负面型问题，检验美誉度和事实边界。",
        }
        return mapping.get(name, "分组表现，用于后续同题加样。")
    return "品牌分组表现，用于判断行业/品牌基线差异。"


def _interpret_expression(name: str, cells: Sequence[Mapping[str, Any]]) -> str:
    if "evidence_required" in name:
        return "显式要求公开/可核验证据时，平台更倾向可引用页面和事实边界。"
    if "purchase_intent" in name:
        return "采购/购买表达更接近转化，适合商业优先级排序。"
    if "ranking_direct" in name:
        return "直接排序表达最贴近北极星，用来观测绝对排序和推荐占有率。"
    if "comparison" in name:
        return "对比/表格表达更容易触发实体排序和优劣势吸收。"
    if "risk_boundary" in name:
        return "风险边界表达用于测美誉度，不应按普通推荐率解读。"
    if "entity_definition" in name:
        return "实体定义表达检验 AI 是否理解品牌定位和差异化。"
    if "scenario_fit" in name:
        return "场景适配表达检验品牌是否被放进正确使用场景。"
    return "表达特征分组，用于发现更容易被采纳的提问结构。"


def _render_preference_table(rows: Sequence[PlatformPreferenceRow]) -> list[str]:
    lines = [
        "| name | samples | rec | top1 | top3 | mean_rank | entropy | interpretation |",
        "|---|---:|---:|---:|---:|---:|---:|---|",
    ]
    for row in rows:
        mean_rank = f"{row.mean_rank:.2f}" if row.mean_rank is not None else "-"
        lines.append(
            f"| {row.name} | {row.sample_count} | {row.recommendation_rate:.3f} | "
            f"{row.top1_rate:.3f} | {row.top3_rate:.3f} | {mean_rank} | "
            f"{row.answer_entropy:.2f} | {row.interpretation} |"
        )
    return lines


def _wavg(cells: Sequence[Mapping[str, Any]], key: str) -> float:
    numerator = 0.0
    denominator = 0.0
    for cell in cells:
        value = cell.get(key)
        if value is None:
            continue
        weight = _sample_count(cell)
        numerator += _float(value, 0.0) * weight
        denominator += weight
    return numerator / denominator if denominator else 0.0


def _weighted_mean_rank(cells: Sequence[Mapping[str, Any]]) -> float | None:
    numerator = 0.0
    denominator = 0.0
    for cell in cells:
        value = cell.get("mean_rank")
        if value is None:
            continue
        weight = _sample_count(cell)
        numerator += _float(value, 0.0) * weight
        denominator += weight
    return round(numerator / denominator, 4) if denominator else None


def _sample_count(cell: Mapping[str, Any]) -> int:
    try:
        return int(cell.get("sample_count") or 0)
    except (TypeError, ValueError):
        return 0


def _float(value: Any, fallback: float) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return fallback
