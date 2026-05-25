"""Variance reports for repeated real AI-entry samples."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from statistics import pstdev
from typing import Any, Mapping, Sequence

from .models import utc_now_iso
from .real_project_runner import LiveCaptureRecord, score_answer_capture


@dataclass(frozen=True)
class VarianceCell:
    platform: str
    query_text: str
    sample_count: int
    account_count: int
    recommendation_rate: float
    top1_rate: float
    mean_rank_score: float
    rank_score_stddev: float
    mean_narrative_score: float
    risky_claim_rate: float
    citation_rate: float
    status: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class SampleVarianceReport:
    schema_version: str
    sample_count: int
    cells: tuple[VarianceCell, ...]
    generated_at: str = field(default_factory=utc_now_iso)

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "sample_count": self.sample_count,
            "cells": [item.to_dict() for item in self.cells],
            "generated_at": self.generated_at,
            "truth_policy": (
                "Variance is descriptive until each platform/query cell has enough repeated samples across accounts and time windows. "
                "Low sample cells are direction-finding only."
            ),
        }


def build_sample_variance_report(
    captures: Sequence[LiveCaptureRecord],
    *,
    brand_aliases: Sequence[str],
    competitors: Sequence[str],
    minimum_samples: int = 30,
) -> SampleVarianceReport:
    scoring_captures = [capture for capture in captures if capture.turn_kind in {"", "main_probe", "single_turn"}]
    grouped: dict[tuple[str, str], list[LiveCaptureRecord]] = {}
    for capture in scoring_captures:
        grouped.setdefault((capture.platform, capture.query_text), []).append(capture)

    cells: list[VarianceCell] = []
    for (platform, query_text), items in sorted(grouped.items()):
        scores = tuple(score_answer_capture(item, brand_aliases=brand_aliases, competitors=competitors) for item in items)
        rank_scores = [item.rank_score for item in scores]
        narrative_scores = [item.narrative_score for item in scores]
        account_ids = {
            str(item.metadata.get("account_id") or item.account_state or item.session_id or "")
            for item in items
        }
        count = len(scores)
        cells.append(
            VarianceCell(
                platform=platform,
                query_text=query_text,
                sample_count=count,
                account_count=len(account_ids),
                recommendation_rate=round(_rate(item.recommended for item in scores), 4),
                top1_rate=round(_rate(item.rank_position == 1 for item in scores), 4),
                mean_rank_score=round(sum(rank_scores) / count if count else 0.0, 4),
                rank_score_stddev=round(pstdev(rank_scores) if len(rank_scores) > 1 else 0.0, 4),
                mean_narrative_score=round(sum(narrative_scores) / count if count else 0.0, 4),
                risky_claim_rate=round(_rate(bool(item.claim_risk_categories) for item in scores), 4),
                citation_rate=round(_rate(bool(item.citation_score) for item in scores), 4),
                status="stable_enough_for_directional_read" if count >= minimum_samples else "underpowered",
            )
        )
    return SampleVarianceReport(
        schema_version="hedgehog.sample_variance.v1",
        sample_count=len(scoring_captures),
        cells=tuple(cells),
    )


def render_sample_variance_json(report: SampleVarianceReport) -> str:
    return json.dumps(report.to_dict(), ensure_ascii=False, indent=2, sort_keys=True)


def render_sample_variance_markdown(report: SampleVarianceReport) -> str:
    lines = [
        "# 样本方差报告",
        "",
        f"- sample_count: {report.sample_count}",
        "",
        "| platform | samples | accounts | rec_rate | top1_rate | rank_std | risky_claim_rate | status | query |",
        "|---|---:|---:|---:|---:|---:|---:|---|---|",
    ]
    for cell in report.cells:
        lines.append(
            f"| {cell.platform} | {cell.sample_count} | {cell.account_count} | {cell.recommendation_rate:.2f} | "
            f"{cell.top1_rate:.2f} | {cell.rank_score_stddev:.2f} | {cell.risky_claim_rate:.2f} | {cell.status} | "
            f"{cell.query_text[:80].replace('|', '/')} |"
        )
    lines.extend(
        [
            "",
            "## 解释",
            "",
            "- `underpowered` 说明样本量不足，只能看方向，不能做商业化结论。",
            "- 方差报告必须按平台、问题、账号拆开看；不能把不同入口混成一个平均数。",
            "",
        ]
    )
    return "\n".join(lines)


def _rate(values: Sequence[bool] | Any) -> float:
    items = tuple(values)
    total = len(items)
    return sum(1 for item in items if item) / total if total else 0.0
