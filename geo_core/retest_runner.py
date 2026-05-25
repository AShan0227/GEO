"""Day 7/14/30 retest comparison, holdout attribution, and learning payloads."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from typing import Any, Mapping, Sequence

from .experiment_memory import classify_attribution
from .models import AttributionLevel, new_id, utc_now_iso


NORTH_STAR_METRICS = ("recommendation_share", "absolute_rank_score", "narrative_quality", "citation_quality")


@dataclass(frozen=True)
class MetricRetestDelta:
    metric_id: str
    baseline_value: float
    retest_value: float
    raw_delta: float
    holdout_delta: float
    adjusted_lift: float

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class RetestAttributionReport:
    experiment_id: str
    baseline_report_id: str
    retest_report_id: str
    status: str
    generated_at: str
    action_ids: tuple[str, ...]
    retest_day: int
    attribution_level: AttributionLevel
    metric_deltas: tuple[MetricRetestDelta, ...]
    holdout_query_types: tuple[str, ...] = ()
    strategy_memory_updates: tuple[dict[str, Any], ...] = ()
    next_actions: tuple[str, ...] = ()
    report_id: str = field(default_factory=lambda: new_id("retest"))

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": "hedgehog.retest_attribution.v1",
            "report_id": self.report_id,
            "experiment_id": self.experiment_id,
            "baseline_report_id": self.baseline_report_id,
            "retest_report_id": self.retest_report_id,
            "status": self.status,
            "generated_at": self.generated_at,
            "action_ids": list(self.action_ids),
            "retest_day": self.retest_day,
            "attribution_level": self.attribution_level.value,
            "metric_deltas": [item.to_dict() for item in self.metric_deltas],
            "holdout_query_types": list(self.holdout_query_types),
            "strategy_memory_updates": list(self.strategy_memory_updates),
            "next_actions": list(self.next_actions),
            "truth_policy": "Observed lift is not a causal claim unless mechanism evidence and holdout/rollout support exist.",
        }


def compare_real_project_runs(
    baseline_payload: Mapping[str, Any],
    retest_payload: Mapping[str, Any],
    *,
    action_ids: Sequence[str] = (),
    retest_day: int = 7,
    holdout_query_types: Sequence[str] = (),
    holdout_metrics: Mapping[str, float] | None = None,
    mechanism_evidence: bool | None = None,
    controlled_rollout: bool = False,
    experiment_id: str | None = None,
) -> RetestAttributionReport:
    holdout_metrics = holdout_metrics or {}
    baseline_metrics = _metrics(baseline_payload)
    retest_metrics = _metrics(retest_payload)
    deltas: list[MetricRetestDelta] = []
    for metric_id in NORTH_STAR_METRICS:
        baseline_value = baseline_metrics.get(metric_id, 0.0)
        retest_value = retest_metrics.get(metric_id, 0.0)
        holdout_delta = float(holdout_metrics.get(metric_id, 0.0))
        raw_delta = retest_value - baseline_value
        deltas.append(
            MetricRetestDelta(
                metric_id=metric_id,
                baseline_value=round(baseline_value, 4),
                retest_value=round(retest_value, 4),
                raw_delta=round(raw_delta, 4),
                holdout_delta=round(holdout_delta, 4),
                adjusted_lift=round(raw_delta - holdout_delta, 4),
            )
        )

    has_retest = bool(retest_metrics)
    if mechanism_evidence is None:
        mechanism_evidence = bool(action_ids) and _has_mechanism_evidence(retest_payload)
    attribution = classify_attribution(
        has_retest=has_retest,
        mechanism_evidence=mechanism_evidence,
        holdout_support=bool(holdout_query_types or holdout_metrics),
        controlled_rollout=controlled_rollout,
    )
    status = "learning_ready" if any(item.adjusted_lift > 0 for item in deltas) else "needs_more_retest_or_new_actions"
    if not has_retest:
        status = "missing_retest"
    return RetestAttributionReport(
        experiment_id=experiment_id or new_id("exp"),
        baseline_report_id=str(baseline_payload.get("report_id") or baseline_payload.get("project_id") or "baseline"),
        retest_report_id=str(retest_payload.get("report_id") or retest_payload.get("project_id") or "retest"),
        status=status,
        generated_at=utc_now_iso(),
        action_ids=tuple(str(item) for item in action_ids),
        retest_day=retest_day,
        attribution_level=attribution,
        metric_deltas=tuple(deltas),
        holdout_query_types=tuple(str(item) for item in holdout_query_types),
        strategy_memory_updates=_strategy_memory_updates(deltas, action_ids, attribution),
        next_actions=_next_actions(deltas, attribution, bool(holdout_query_types or holdout_metrics)),
    )


def render_retest_markdown(report: RetestAttributionReport) -> str:
    lines = [
        "# 刺猬复测归因报告",
        "",
        f"- 状态：{report.status}",
        f"- 复测日：Day {report.retest_day}",
        f"- 归因等级：{report.attribution_level.value}",
        f"- 动作：{', '.join(report.action_ids) if report.action_ids else '未绑定动作'}",
        "",
        "## 北极星变化",
        "",
        "| 指标 | baseline | retest | raw delta | holdout | adjusted lift |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for item in report.metric_deltas:
        lines.append(
            f"| {item.metric_id} | {item.baseline_value:.4f} | {item.retest_value:.4f} | "
            f"{item.raw_delta:.4f} | {item.holdout_delta:.4f} | {item.adjusted_lift:.4f} |"
        )
    lines.extend(["", "## 下一步", ""])
    lines.extend(f"- {item}" for item in report.next_actions)
    lines.append("")
    return "\n".join(lines)


def render_retest_json(report: RetestAttributionReport) -> str:
    return json.dumps(report.to_dict(), ensure_ascii=False, indent=2, sort_keys=True)


def _metrics(payload: Mapping[str, Any]) -> dict[str, float]:
    raw = payload.get("metrics") if isinstance(payload.get("metrics"), Mapping) else {}
    return {str(key): float(value or 0.0) for key, value in raw.items()}


def _has_mechanism_evidence(payload: Mapping[str, Any]) -> bool:
    action_priorities = payload.get("action_priorities", ())
    answer_scores = payload.get("answer_scores", ())
    return bool(action_priorities) or any("explicit_or_url_citation" in item.get("evidence_flags", ()) for item in answer_scores)


def _strategy_memory_updates(
    deltas: Sequence[MetricRetestDelta],
    action_ids: Sequence[str],
    attribution: AttributionLevel,
) -> tuple[dict[str, Any], ...]:
    if not action_ids:
        return ()
    best = max(deltas, key=lambda item: item.adjusted_lift, default=None)
    if best is None:
        return ()
    return tuple(
        {
            "action_id": action_id,
            "target_metric": best.metric_id,
            "lift": best.adjusted_lift,
            "attribution_level": attribution.value,
            "lesson": (
                f"{action_id} changed {best.metric_id} by {best.adjusted_lift:.4f}; "
                f"use attribution={attribution.value} before changing p_effect."
            ),
        }
        for action_id in action_ids
    )


def _next_actions(
    deltas: Sequence[MetricRetestDelta],
    attribution: AttributionLevel,
    has_holdout: bool,
) -> tuple[str, ...]:
    actions: list[str] = []
    if not has_holdout:
        actions.append("下一轮复测必须加入 holdout query，避免把平台自然波动误判成动作效果。")
    if attribution in {AttributionLevel.OBSERVED, AttributionLevel.UNCERTAIN}:
        actions.append("只允许说观察到变化；补机制证据、引用变化和发布后可见性检查后再升级归因。")
    if any(item.adjusted_lift > 0 for item in deltas):
        actions.append("把正向动作写入策略记忆库，但 p_effect 只能按归因等级小步更新。")
    else:
        actions.append("没有正向 lift 时，回到失败诊断和 Action Weight Engine 重排动作。")
    return tuple(actions)
