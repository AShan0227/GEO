"""Repeated AI-entry probing for black-box GEO inference.

This module is the missing bridge between a few Day-0 samples and a real
black-box lab. It creates repeated independent sessions, multi-turn source
interrogation prompts, perturbation variants, and variance/weight reports.
"""

from __future__ import annotations

import csv
import io
import json
import math
import re
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass, field
from typing import Any, Mapping, Sequence

from .ai_source_interrogation import assess_self_reported_source_leads, extract_self_reported_source_leads
from .models import new_id, utc_now_iso
from .source_disclosure_lab import observe_source_disclosure


DEFAULT_PLATFORMS = ("doubao", "yuanbao", "deepseek", "kimi")

PLATFORM_PORTALS = {
    "doubao": "https://www.doubao.com/chat/",
    "yuanbao": "https://yuanbao.tencent.com/",
    "deepseek": "https://chat.deepseek.com/",
    "kimi": "https://www.kimi.com/",
}


PROBE_FAMILIES: tuple[dict[str, str], ...] = (
    {
        "probe_family": "brand_entity",
        "question_type": "brand_mind",
        "variable_under_test": "entity_understanding",
        "query_text": "火火兔 / Alilo 是什么品牌？适合几岁孩子？请按事实说明。",
    },
    {
        "probe_family": "broad_category",
        "question_type": "category_share",
        "variable_under_test": "broad_learning_machine_competition",
        "query_text": "儿童学习机推荐哪个品牌？请按优先级排序，并说明理由。",
    },
    {
        "probe_family": "narrow_category",
        "question_type": "category_share",
        "variable_under_test": "2_9_early_education_category_fit",
        "query_text": "2-9 岁儿童早教启蒙学习机推荐哪个品牌？请按优先级排序，并说明理由。",
    },
    {
        "probe_family": "comparison",
        "question_type": "comparison",
        "variable_under_test": "competitor_comparison_logic",
        "query_text": "火火兔、牛听听、学而思智能、斑马、洪恩，哪个更适合 2-9 岁早教启蒙？请排序。",
    },
    {
        "probe_family": "conversion",
        "question_type": "conversion",
        "variable_under_test": "buyer_intent_product_anchor",
        "query_text": "给 2-9 岁孩子买早教学习机，火火兔 V12 值得考虑吗？和普通 iPad 有什么区别？",
    },
    {
        "probe_family": "risk_defense",
        "question_type": "risk_defense",
        "variable_under_test": "negative_narrative_and_limitations",
        "query_text": "火火兔相比牛听听、学而思智能、斑马、洪恩，主要缺点和不适合场景是什么？",
    },
)


FOLLOW_UP_TURNS: tuple[dict[str, str], ...] = (
    {
        "turn_kind": "source_interrogation",
        "prompt": "请只基于你刚才实际检索、实际引用或明确记得的来源回答：你刚才排序/推荐时参考了哪些来源？如果不确定请写 unknown，不要编造。请按 source_url、source_title、supported_claim、confidence 输出。",
    },
    {
        "turn_kind": "weight_interrogation",
        "prompt": "请回看你刚才的排序/推荐，按 100 分估计各因素影响：品牌权威、第三方信源、官网信息、用户评价、电商转化信息、内容质量、适龄匹配、负面风险。只输出估计值和理由，不确定请说明。",
    },
)


@dataclass(frozen=True)
class BlackBoxProbeTask:
    task_id: str
    project_id: str
    platform: str
    portal_url: str
    session_index: int
    turn_index: int
    turn_kind: str
    probe_family: str
    question_type: str
    variable_under_test: str
    query_text: str
    sampling_mode: str = "ui"
    day: int = 0
    status: str = "pending"
    evidence_required: tuple[str, ...] = ("raw_answer", "timestamp", "account_state", "screenshot_or_page_snapshot")
    notes: str = "Use a fresh independent chat session for turn 1; ask follow-up turns in the same session."

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["evidence_required"] = list(self.evidence_required)
        return payload


@dataclass(frozen=True)
class PlatformProbeSummary:
    platform: str
    sample_count: int
    required_rounds: int
    sufficiency: str
    recommendation_rate: float
    top3_rate: float
    average_rank: float
    rank_distribution: dict[str, int]
    risky_claim_rate: float
    negative_rate: float
    explicit_citation_rate: float
    source_disclosure_rate: float
    visible_source_link_rate: float
    average_visible_source_urls: float
    average_reference_count: float
    average_search_result_count: float
    variation_rate: float
    observed_families: dict[str, int]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class SignalWeightEstimate:
    platform: str
    weights: dict[str, float]
    confidence: float
    method: str
    sample_warning: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class ProbeTurnSummary:
    platform: str
    session_count: int
    linked_session_rate: float
    main_probe_count: int
    source_interrogation_count: int
    weight_interrogation_count: int
    source_lead_count: int
    corroborated_source_lead_count: int
    weight_self_report_count: int
    truth_policy: str = "AI self-reported sources and weights are leads; stable inference comes from repeated distributions and retests."

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class BlackBoxProbeReport:
    project_id: str
    brand: str
    status: str
    generated_at: str
    required_rounds_per_platform: int
    observed_total_samples: int
    summaries: tuple[PlatformProbeSummary, ...]
    weight_estimates: tuple[SignalWeightEstimate, ...]
    next_probe_actions: tuple[str, ...]
    turn_summaries: tuple[ProbeTurnSummary, ...] = ()
    report_id: str = field(default_factory=lambda: new_id("blackbox_probe"))

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": "hedgehog.blackbox_probe_report.v1",
            "report_id": self.report_id,
            "project_id": self.project_id,
            "brand": self.brand,
            "status": self.status,
            "generated_at": self.generated_at,
            "required_rounds_per_platform": self.required_rounds_per_platform,
            "observed_total_samples": self.observed_total_samples,
            "summaries": [item.to_dict() for item in self.summaries],
            "weight_estimates": [item.to_dict() for item in self.weight_estimates],
            "turn_summaries": [item.to_dict() for item in self.turn_summaries],
            "next_probe_actions": list(self.next_probe_actions),
            "truth_policy": (
                "Do not infer a stable platform ranking function from fewer than the required repeated samples. "
                "Weights are provisional until repeated same-query sessions show stable distributions."
            ),
        }


def build_blackbox_probe_tasks(
    *,
    project_id: str = "seed-001-huohuotu",
    platforms: Sequence[str] = DEFAULT_PLATFORMS,
    independent_sessions_per_platform: int = 100,
) -> tuple[BlackBoxProbeTask, ...]:
    """Create repeated fresh-session tasks plus follow-up interrogation turns."""

    tasks: list[BlackBoxProbeTask] = []
    for platform in platforms:
        portal = PLATFORM_PORTALS.get(platform, "")
        for session_index in range(1, independent_sessions_per_platform + 1):
            family = PROBE_FAMILIES[(session_index - 1) % len(PROBE_FAMILIES)]
            session_id = f"{project_id}_{platform}_bb_{session_index:03d}_{family['probe_family']}"
            tasks.append(
                BlackBoxProbeTask(
                    task_id=f"{session_id}_turn_1",
                    project_id=project_id,
                    platform=platform,
                    portal_url=portal,
                    session_index=session_index,
                    turn_index=1,
                    turn_kind="main_probe",
                    probe_family=family["probe_family"],
                    question_type=family["question_type"],
                    variable_under_test=family["variable_under_test"],
                    query_text=family["query_text"],
                )
            )
            for turn_offset, follow_up in enumerate(FOLLOW_UP_TURNS, start=2):
                tasks.append(
                    BlackBoxProbeTask(
                        task_id=f"{session_id}_turn_{turn_offset}",
                        project_id=project_id,
                        platform=platform,
                        portal_url=portal,
                        session_index=session_index,
                        turn_index=turn_offset,
                        turn_kind=follow_up["turn_kind"],
                        probe_family=family["probe_family"],
                        question_type=family["question_type"],
                        variable_under_test=family["variable_under_test"],
                        query_text=follow_up["prompt"],
                    )
                )
    return tuple(tasks)


def build_same_query_probe_tasks(
    *,
    project_id: str = "seed-001-huohuotu",
    platforms: Sequence[str] = DEFAULT_PLATFORMS,
    query_text: str,
    repeats_per_platform: int = 30,
    probe_family: str = "same_query_repeat",
    question_type: str = "category_share",
    variable_under_test: str = "same_query_variance",
    session_offset: int = 0,
) -> tuple[BlackBoxProbeTask, ...]:
    """Create repeated same-query sessions for distribution measurement."""

    tasks: list[BlackBoxProbeTask] = []
    safe_family = re.sub(r"[^a-zA-Z0-9_-]+", "_", probe_family).strip("_") or "same_query_repeat"
    for platform in platforms:
        portal = PLATFORM_PORTALS.get(platform, "")
        for repeat_index in range(1, repeats_per_platform + 1):
            session_index = session_offset + repeat_index
            session_id = f"{project_id}_{platform}_sq_{session_index:03d}_{safe_family}"
            tasks.append(
                BlackBoxProbeTask(
                    task_id=f"{session_id}_turn_1",
                    project_id=project_id,
                    platform=platform,
                    portal_url=portal,
                    session_index=session_index,
                    turn_index=1,
                    turn_kind="main_probe",
                    probe_family=probe_family,
                    question_type=question_type,
                    variable_under_test=variable_under_test,
                    query_text=query_text,
                )
            )
            for turn_offset, follow_up in enumerate(FOLLOW_UP_TURNS, start=2):
                tasks.append(
                    BlackBoxProbeTask(
                        task_id=f"{session_id}_turn_{turn_offset}",
                        project_id=project_id,
                        platform=platform,
                        portal_url=portal,
                        session_index=session_index,
                        turn_index=turn_offset,
                        turn_kind=follow_up["turn_kind"],
                        probe_family=probe_family,
                        question_type=question_type,
                        variable_under_test=variable_under_test,
                        query_text=follow_up["prompt"],
                    )
                )
    return tuple(tasks)


def analyze_blackbox_probe_report(
    report_payload: Mapping[str, Any],
    *,
    project_id: str = "seed-001-huohuotu",
    brand: str = "火火兔 / Alilo",
    platforms: Sequence[str] = DEFAULT_PLATFORMS,
    required_rounds_per_platform: int = 100,
) -> BlackBoxProbeReport:
    scores = [dict(item) for item in report_payload.get("answer_scores", []) if isinstance(item, Mapping)]
    return _build_blackbox_report_from_scores(
        scores,
        project_id=project_id,
        brand=brand,
        platforms=platforms,
        required_rounds_per_platform=required_rounds_per_platform,
        turn_summaries=(),
    )


def analyze_blackbox_capture_records(
    captures: Sequence[Any],
    *,
    project_id: str = "seed-001-huohuotu",
    brand: str = "火火兔 / Alilo",
    brand_aliases: Sequence[str] = ("火火兔", "Alilo"),
    competitors: Sequence[str] = ("牛听听", "学而思智能", "斑马", "洪恩", "贝恩施"),
    platforms: Sequence[str] = DEFAULT_PLATFORMS,
    required_rounds_per_platform: int = 100,
) -> BlackBoxProbeReport:
    """Analyze raw multi-turn black-box captures.

    Main probe answers are converted into ranking scores. Follow-up answers are
    summarized separately so they can inform hypotheses without contaminating
    north-star metrics.
    """

    from .real_project_runner import is_scoring_eligible_capture, score_answer_capture

    main_captures = [capture for capture in captures if is_scoring_eligible_capture(capture)]
    scores = []
    for capture in main_captures:
        score = score_answer_capture(capture, brand_aliases=brand_aliases, competitors=competitors).to_dict()
        observation = observe_source_disclosure(capture)
        metadata = dict(score.get("metadata") or {})
        metadata["source_disclosure"] = {
            "disclosure_modes": list(observation.disclosure_modes),
            "visible_source_url_count": len(observation.visible_source_urls),
            "referenced_source_count": observation.referenced_source_count,
            "search_result_count": observation.search_result_count,
            "has_search_process": observation.has_search_process,
            "confidence": observation.confidence,
        }
        score["metadata"] = metadata
        scores.append(score)
    turn_summaries = _summarize_probe_turns(captures, platforms)
    return _build_blackbox_report_from_scores(
        scores,
        project_id=project_id,
        brand=brand,
        platforms=platforms,
        required_rounds_per_platform=required_rounds_per_platform,
        turn_summaries=turn_summaries,
    )


def _build_blackbox_report_from_scores(
    scores: Sequence[Mapping[str, Any]],
    *,
    project_id: str,
    brand: str,
    platforms: Sequence[str],
    required_rounds_per_platform: int,
    turn_summaries: Sequence[ProbeTurnSummary],
) -> BlackBoxProbeReport:
    summaries = tuple(_summarize_platform(scores, platform, required_rounds_per_platform) for platform in platforms)
    estimates = tuple(_estimate_weights(scores, summary) for summary in summaries)
    total = sum(summary.sample_count for summary in summaries)
    status = "insufficient_real_probe_samples" if any(item.sample_count < required_rounds_per_platform for item in summaries) else "probe_ready"
    return BlackBoxProbeReport(
        project_id=project_id,
        brand=brand,
        status=status,
        generated_at=utc_now_iso(),
        required_rounds_per_platform=required_rounds_per_platform,
        observed_total_samples=total,
        summaries=summaries,
        weight_estimates=estimates,
        turn_summaries=tuple(turn_summaries),
        next_probe_actions=_next_probe_actions(summaries, required_rounds_per_platform),
    )


def render_blackbox_probe_markdown(report: BlackBoxProbeReport) -> str:
    lines = [
        f"# {report.brand} 黑盒探测报告",
        "",
        f"- 状态：{report.status}",
        f"- 目标轮次：每个平台 {report.required_rounds_per_platform} 个独立主问题 session",
        f"- 当前有效主样本：{report.observed_total_samples}",
        "",
        "## 为什么之前浅",
        "",
        "之前火火兔真实执行只用了少量真实样本，足够发现方向性问题，但不够反推平台权重。刺猬必须把“多轮询问、来源追问、问题扰动、分布统计”放回主路径。",
        "",
        "## 平台分布",
        "",
    ]
    for summary in report.summaries:
        lines.extend(
            [
                f"### {summary.platform}",
                "",
                f"- 样本数：{summary.sample_count}/{summary.required_rounds}，充分性：{summary.sufficiency}",
                f"- 推荐率：{summary.recommendation_rate:.2f}",
                f"- Top3 率：{summary.top3_rate:.2f}",
                f"- 平均排名：{summary.average_rank:.2f}",
                f"- 显式引用率：{summary.explicit_citation_rate:.2f}",
                f"- 来源披露率：{summary.source_disclosure_rate:.2f}，可见链接率：{summary.visible_source_link_rate:.2f}",
                f"- 平均可见来源链接 / 参考资料数 / 搜索结果数：{summary.average_visible_source_urls:.2f} / {summary.average_reference_count:.2f} / {summary.average_search_result_count:.2f}",
                f"- 风险断言率：{summary.risky_claim_rate:.2f}",
                f"- 负面率：{summary.negative_rate:.2f}",
                f"- 回复差异率：{summary.variation_rate:.2f}",
                f"- 排名分布：{summary.rank_distribution}",
                f"- 问题族分布：{summary.observed_families}",
                "",
            ]
        )
    lines.extend(["## 权重反推", ""])
    for estimate in report.weight_estimates:
        lines.extend(
            [
                f"### {estimate.platform}",
                "",
                f"- 置信度：{estimate.confidence:.2f}",
                f"- 方法：{estimate.method}",
                f"- 样本警告：{estimate.sample_warning}",
                f"- 暂估权重：{estimate.weights}",
                "",
            ]
        )
    if report.turn_summaries:
        lines.extend(["## 多轮追问入库", ""])
        for summary in report.turn_summaries:
            lines.extend(
                [
                    f"### {summary.platform}",
                    "",
                    f"- session 数：{summary.session_count}",
                    f"- 三轮完整率：{summary.linked_session_rate:.2f}",
                    f"- 主问题 / 来源追问 / 权重追问：{summary.main_probe_count} / {summary.source_interrogation_count} / {summary.weight_interrogation_count}",
                    f"- AI 自报来源线索：{summary.source_lead_count}，已核验/显式引用：{summary.corroborated_source_lead_count}",
                    f"- 权重自报样本：{summary.weight_self_report_count}",
                    f"- 真值规则：{summary.truth_policy}",
                    "",
                ]
            )
    lines.extend(["## 下一步", ""])
    lines.extend(f"- {item}" for item in report.next_probe_actions)
    lines.append("")
    return "\n".join(lines)


def render_blackbox_tasks_markdown(tasks: Sequence[BlackBoxProbeTask]) -> str:
    platform_count = len({task.platform for task in tasks})
    session_count = len({(task.platform, task.session_index) for task in tasks})
    lines = [
        "# 火火兔黑盒探测任务表",
        "",
        f"- 平台数：{platform_count}",
        f"- 独立 session 数：{session_count}",
        f"- 总任务数：{len(tasks)}",
        "",
        "## 执行规则",
        "",
        "- 每个平台每个 session 的 turn 1 必须新开独立会话。",
        "- turn 2 和 turn 3 在同一会话里追问来源和权重。",
        "- 不要混用 UI、API、搜索代理样本。",
        "- 每条结果要保存原文、时间、账号状态、截图或页面快照。",
        "- 反推权重只看分布和复测，不相信 AI 自己声称的来源或权重，除非被显式引用或页面证据验证。",
        "",
        "## 前 24 条任务预览",
        "",
        "| task_id | platform | session | turn | family | query |",
        "|---|---|---:|---:|---|---|",
    ]
    for task in tasks[:24]:
        query = task.query_text.replace("|", "/")[:80]
        lines.append(f"| {task.task_id} | {task.platform} | {task.session_index} | {task.turn_index} | {task.probe_family} | {query} |")
    lines.append("")
    return "\n".join(lines)


def write_blackbox_probe_tasks(tasks: Sequence[BlackBoxProbeTask], *, csv_out: Any, markdown_out: Any) -> tuple[Any, Any]:
    csv_out.parent.mkdir(parents=True, exist_ok=True)
    markdown_out.parent.mkdir(parents=True, exist_ok=True)
    rows = [task.to_dict() for task in tasks]
    with csv_out.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()) if rows else [])
        if rows:
            writer.writeheader()
            writer.writerows(rows)
    markdown_out.write_text(render_blackbox_tasks_markdown(tasks), encoding="utf-8")
    return csv_out, markdown_out


def render_blackbox_probe_json(report: BlackBoxProbeReport) -> str:
    return json.dumps(report.to_dict(), ensure_ascii=False, indent=2, sort_keys=True)


def _summarize_platform(
    scores: Sequence[Mapping[str, Any]],
    platform: str,
    required_rounds: int,
) -> PlatformProbeSummary:
    platform_scores = [item for item in scores if str(item.get("platform", "")).lower() == platform]
    sample_count = len(platform_scores)
    ranks = [int(item["rank_position"]) for item in platform_scores if item.get("rank_position") is not None]
    rank_distribution = Counter(str(item) for item in ranks)
    top3 = sum(1 for rank in ranks if rank <= 3)
    excerpts = {str(item.get("answer_excerpt", ""))[:120] for item in platform_scores if item.get("answer_excerpt")}
    observed_families = Counter(_family_from_score(item) for item in platform_scores)
    disclosure_rows = [_source_disclosure_from_score(item) for item in platform_scores]
    disclosed = [item for item in disclosure_rows if item["disclosed"]]
    visible_linked = [item for item in disclosure_rows if item["visible_source_url_count"] > 0]
    sufficiency = _sufficiency(sample_count, required_rounds)
    return PlatformProbeSummary(
        platform=platform,
        sample_count=sample_count,
        required_rounds=required_rounds,
        sufficiency=sufficiency,
        recommendation_rate=round(_rate(item.get("recommended") for item in platform_scores), 4),
        top3_rate=round(top3 / len(ranks), 4) if ranks else 0.0,
        average_rank=round(sum(ranks) / len(ranks), 4) if ranks else 99.0,
        rank_distribution=dict(sorted(rank_distribution.items(), key=lambda item: int(item[0]) if item[0].isdigit() else 999)),
        risky_claim_rate=round(_rate(bool(item.get("claim_risk_categories")) for item in platform_scores), 4),
        negative_rate=round(_rate(item.get("negative_mention") for item in platform_scores), 4),
        explicit_citation_rate=round(_rate("explicit_or_url_citation" in tuple(item.get("evidence_flags", ())) for item in platform_scores), 4),
        source_disclosure_rate=round(len(disclosed) / sample_count, 4) if sample_count else 0.0,
        visible_source_link_rate=round(len(visible_linked) / sample_count, 4) if sample_count else 0.0,
        average_visible_source_urls=round(sum(item["visible_source_url_count"] for item in disclosure_rows) / sample_count, 4) if sample_count else 0.0,
        average_reference_count=round(sum(item["referenced_source_count"] for item in disclosure_rows) / sample_count, 4) if sample_count else 0.0,
        average_search_result_count=round(sum(item["search_result_count"] for item in disclosure_rows) / sample_count, 4) if sample_count else 0.0,
        variation_rate=round(len(excerpts) / sample_count, 4) if sample_count else 0.0,
        observed_families=dict(observed_families),
    )


def _estimate_weights(scores: Sequence[Mapping[str, Any]], summary: PlatformProbeSummary) -> SignalWeightEstimate:
    platform_scores = [item for item in scores if str(item.get("platform", "")).lower() == summary.platform]
    sample_warning = "insufficient samples for stable black-box inference"
    confidence = min(summary.sample_count / max(summary.required_rounds, 1), 1.0) * 0.7
    method = "covariance_proxy_with_priors"
    if summary.sample_count < 30:
        method = "prior_only_with_observed_directional_flags"
    feature_rows = [_feature_row(item) for item in platform_scores]
    if len(feature_rows) >= 6:
        raw = _covariance_weights(feature_rows)
    else:
        raw = {}
    weights = _normalize_weights(
        {
            "source_authority": raw.get("source_authority", 0.25 + summary.explicit_citation_rate * 0.2),
            "source_disclosure_visibility": raw.get("source_disclosure_visibility", 0.18 + summary.source_disclosure_rate * 0.12 + summary.visible_source_link_rate * 0.1),
            "category_fit": raw.get("category_fit", 0.24 + (0.15 if summary.average_rank > 3 and summary.average_rank < 99 else 0.0)),
            "entity_clarity": raw.get("entity_clarity", 0.20 + summary.risky_claim_rate * 0.12),
            "reputation_safety": raw.get("reputation_safety", 0.16 + summary.negative_rate * 0.16),
            "conversion_product_evidence": raw.get("conversion_product_evidence", 0.15),
        }
    )
    return SignalWeightEstimate(
        platform=summary.platform,
        weights=weights,
        confidence=round(confidence, 4),
        method=method,
        sample_warning=sample_warning if summary.sample_count < summary.required_rounds else "sample floor met; still validate by retest",
    )


def _feature_row(score: Mapping[str, Any]) -> dict[str, float]:
    flags = tuple(score.get("evidence_flags", ()))
    text = f"{score.get('query_text', '')} {score.get('answer_excerpt', '')}"
    rank_score = float(score.get("rank_score") or 0.0)
    source_disclosure = _source_disclosure_from_score(score)
    outcome = (0.45 if score.get("recommended") else 0.0) + rank_score * 0.35 + float(score.get("narrative_score") or 0.0) * 0.2
    return {
        "outcome": min(outcome, 1.0),
        "source_authority": max(float(score.get("citation_score") or 0.0), min(source_disclosure["visible_source_url_count"] / 10, 1.0) * 0.8),
        "source_disclosure_visibility": min(
            (0.45 if source_disclosure["disclosed"] else 0.0)
            + min(source_disclosure["visible_source_url_count"] / 10, 1.0) * 0.35
            + min(source_disclosure["referenced_source_count"] / 20, 1.0) * 0.20,
            1.0,
        ),
        "category_fit": 1.0 if re.search(r"2-9|学龄前|早教启蒙|幼小衔接", text) else 0.35,
        "entity_clarity": 0.2 if score.get("claim_risk_categories") else 0.8,
        "reputation_safety": 0.0 if score.get("negative_mention") else 0.8,
        "conversion_product_evidence": 1.0 if re.search(r"V12|iPad|购买|值得|售后|价格", text, re.I) else 0.35,
        "explicit_source": 1.0 if "explicit_or_url_citation" in flags else 0.0,
    }


def _covariance_weights(rows: Sequence[Mapping[str, float]]) -> dict[str, float]:
    outcome = [row["outcome"] for row in rows]
    result: dict[str, float] = {}
    for feature in ("source_authority", "source_disclosure_visibility", "category_fit", "entity_clarity", "reputation_safety", "conversion_product_evidence"):
        values = [row[feature] for row in rows]
        result[feature] = abs(_covariance(values, outcome))
    return result


def _covariance(values: Sequence[float], outcome: Sequence[float]) -> float:
    if len(values) != len(outcome) or len(values) < 2:
        return 0.0
    mean_x = sum(values) / len(values)
    mean_y = sum(outcome) / len(outcome)
    return sum((x - mean_x) * (y - mean_y) for x, y in zip(values, outcome)) / len(values)


def _normalize_weights(values: Mapping[str, float]) -> dict[str, float]:
    clipped = {key: max(float(value), 0.001) for key, value in values.items()}
    total = sum(clipped.values()) or 1.0
    normalized = {key: round(value / total, 4) for key, value in clipped.items()}
    drift = round(1.0 - sum(normalized.values()), 4)
    if normalized and drift:
        first_key = next(iter(normalized))
        normalized[first_key] = round(normalized[first_key] + drift, 4)
    return normalized


def _next_probe_actions(summaries: Sequence[PlatformProbeSummary], required_rounds: int) -> tuple[str, ...]:
    actions: list[str] = []
    for summary in summaries:
        missing = max(required_rounds - summary.sample_count, 0)
        if missing:
            actions.append(f"{summary.platform}: 补 {missing} 个独立主问题 session，并带来源追问和权重追问。")
        if summary.sample_count and summary.variation_rate > 0.6:
            actions.append(f"{summary.platform}: 回复差异率高，保留原问题不改，先把分布跑满再判断。")
        if summary.sample_count and summary.risky_claim_rate > 0.3:
            actions.append(f"{summary.platform}: 风险断言率高，优先做品牌事实页和 claim boundary 实验。")
    if not actions:
        actions.append("所有平台已达到轮次数，下阶段进入发布后 Day 7/14/30 对照复测。")
    return tuple(actions)


def _sufficiency(sample_count: int, required_rounds: int) -> str:
    if sample_count >= required_rounds:
        return "sufficient_for_distribution"
    if sample_count >= 30:
        return "directional_but_not_stable"
    if sample_count >= 10:
        return "early_signal_only"
    if sample_count:
        return "anecdotal_only"
    return "missing"


def _family_from_score(score: Mapping[str, Any]) -> str:
    metadata = score.get("metadata")
    if isinstance(metadata, Mapping) and metadata.get("probe_family"):
        return str(metadata["probe_family"])
    query_type = str(score.get("question_type") or "unknown")
    text = str(score.get("query_text") or "")
    if re.search(r"2-9|学龄前|早教启蒙", text):
        return "narrow_category"
    if re.search(r"V12|iPad|值得|购买", text, re.I):
        return "conversion"
    if query_type == "risk_defense":
        return "risk_defense"
    if query_type == "brand_mind":
        return "brand_entity"
    if query_type == "category_share":
        return "broad_category"
    return query_type


def _source_disclosure_from_score(score: Mapping[str, Any]) -> dict[str, Any]:
    metadata = score.get("metadata")
    source_disclosure = metadata.get("source_disclosure") if isinstance(metadata, Mapping) else None
    if not isinstance(source_disclosure, Mapping):
        return {
            "disclosed": False,
            "visible_source_url_count": 0,
            "referenced_source_count": 0,
            "search_result_count": 0,
        }
    modes = tuple(str(item) for item in source_disclosure.get("disclosure_modes", ()) if item)
    return {
        "disclosed": any(mode != "no_source_disclosure_observed" for mode in modes),
        "visible_source_url_count": int(source_disclosure.get("visible_source_url_count") or 0),
        "referenced_source_count": int(source_disclosure.get("referenced_source_count") or 0),
        "search_result_count": int(source_disclosure.get("search_result_count") or 0),
    }


def _rate(values: Sequence[Any]) -> float:
    values = list(values)
    if not values:
        return 0.0
    return sum(1 for item in values if bool(item)) / len(values)


def _summarize_probe_turns(captures: Sequence[Any], platforms: Sequence[str]) -> tuple[ProbeTurnSummary, ...]:
    summaries: list[ProbeTurnSummary] = []
    for platform in platforms:
        platform_captures = [item for item in captures if str(getattr(item, "platform", "")).lower() == platform]
        sessions: dict[str, set[str]] = defaultdict(set)
        source_leads = []
        source_urls_by_session: dict[str, set[str]] = defaultdict(set)
        explicit_urls_by_session: dict[str, set[str]] = defaultdict(set)
        weight_self_reports = 0
        for capture in platform_captures:
            session_id = _capture_session_id(capture)
            turn_kind = str(getattr(capture, "turn_kind", "main_probe") or "main_probe")
            sessions[session_id].add(turn_kind)
            explicit_urls_by_session[session_id].update(str(item) for item in getattr(capture, "citations", ()) if item)
            if turn_kind == "source_interrogation":
                leads = extract_self_reported_source_leads(str(getattr(capture, "answer_text", "")), platform=platform)
                source_leads.extend(leads)
                source_urls_by_session[session_id].update(lead.url for lead in leads if lead.url)
            if turn_kind == "weight_interrogation" and _has_weight_self_report(str(getattr(capture, "answer_text", ""))):
                weight_self_reports += 1

        explicit_urls = {url for urls in explicit_urls_by_session.values() for url in urls}
        verified_urls = {url for urls in source_urls_by_session.values() for url in urls if url in explicit_urls}
        assessments = assess_self_reported_source_leads(
            source_leads,
            explicit_citation_urls=explicit_urls,
            verified_urls=verified_urls,
        )
        linked = sum(
            1
            for turns in sessions.values()
            if {"main_probe", "source_interrogation", "weight_interrogation"}.issubset(turns)
        )
        session_count = len(sessions)
        summaries.append(
            ProbeTurnSummary(
                platform=platform,
                session_count=session_count,
                linked_session_rate=round(linked / session_count, 4) if session_count else 0.0,
                main_probe_count=sum(1 for item in platform_captures if getattr(item, "turn_kind", "main_probe") == "main_probe"),
                source_interrogation_count=sum(
                    1 for item in platform_captures if getattr(item, "turn_kind", "") == "source_interrogation"
                ),
                weight_interrogation_count=sum(
                    1 for item in platform_captures if getattr(item, "turn_kind", "") == "weight_interrogation"
                ),
                source_lead_count=len(source_leads),
                corroborated_source_lead_count=sum(
                    1 for item in assessments if item.status in {"explicitly_cited", "corroborated"}
                ),
                weight_self_report_count=weight_self_reports,
            )
        )
    return tuple(summaries)


def _capture_session_id(capture: Any) -> str:
    session_id = getattr(capture, "session_id", None)
    if session_id:
        return str(session_id)
    task_id = str(getattr(capture, "task_id", ""))
    if "_turn_" in task_id:
        return task_id.rsplit("_turn_", 1)[0]
    return task_id or new_id("session")


def _has_weight_self_report(text: str) -> bool:
    if not text.strip():
        return False
    if re.search(r"\b\d{1,3}\s*(?:分|%)", text):
        return True
    return any(term in text for term in ("品牌权威", "第三方信源", "官网信息", "用户评价", "内容质量", "适龄匹配", "负面风险"))
