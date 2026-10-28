"""Staged publishing experiment design for GEO action libraries."""

from __future__ import annotations

import csv
import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Mapping, Sequence

from .models import utc_now_iso


@dataclass(frozen=True)
class PublishExperimentBatch:
    batch_id: str
    day: int
    action_ids: tuple[str, ...]
    assets: tuple[str, ...]
    treatment_query_families: tuple[str, ...]
    holdout_query_families: tuple[str, ...]
    success_metrics: tuple[str, ...]
    attribution_rule: str

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        for key in ("action_ids", "assets", "treatment_query_families", "holdout_query_families", "success_metrics"):
            payload[key] = list(payload[key])
        return payload


@dataclass(frozen=True)
class PublishExperimentDesign:
    schema_version: str
    status: str
    action_count: int
    batch_count: int
    batches: tuple[PublishExperimentBatch, ...]
    generated_at: str = field(default_factory=utc_now_iso)

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "status": self.status,
            "action_count": self.action_count,
            "batch_count": self.batch_count,
            "batches": [item.to_dict() for item in self.batches],
            "generated_at": self.generated_at,
            "truth_policy": (
                "Publishing is an action experiment, not proof of lift. "
                "Lift requires same-platform/same-query retests and holdout comparison."
            ),
            "effect_formula": "Lift(action) = [Post(target)-Pre(target)] - [Post(holdout)-Pre(holdout)]",
        }


def load_publish_queue_csv(path: Path) -> tuple[dict[str, str], ...]:
    with path.open("r", encoding="utf-8", newline="") as handle:
        return tuple(dict(row) for row in csv.DictReader(handle))


def build_publish_experiment_design(
    publish_rows: Sequence[Mapping[str, Any]],
    *,
    batch_size: int = 2,
    start_day: int = 0,
) -> PublishExperimentDesign:
    actionable = tuple(row for row in publish_rows if str(row.get("asset") or row.get("action_id") or "").strip())
    batches: list[PublishExperimentBatch] = []
    for index in range(0, len(actionable), max(1, batch_size)):
        rows = actionable[index : index + max(1, batch_size)]
        batch_number = len(batches) + 1
        assets = tuple(str(row.get("asset") or "") for row in rows)
        action_ids = tuple(_action_id(row, batch_number, item_index) for item_index, row in enumerate(rows, start=1))
        treatment, holdout = _query_family_split(assets)
        batches.append(
            PublishExperimentBatch(
                batch_id=f"publish_batch_{batch_number:02d}",
                day=start_day + (batch_number - 1) * 3,
                action_ids=action_ids,
                assets=assets,
                treatment_query_families=treatment,
                holdout_query_families=holdout,
                success_metrics=("recommendation_share", "absolute_rank", "citation_adoption", "narrative_quality", "risky_claim_rate"),
                attribution_rule="difference_in_differences_with_same_platform_same_query_retest",
            )
        )
    return PublishExperimentDesign(
        schema_version="hedgehog.publish_experiment_design.v1",
        status="ready_for_review" if batches else "empty",
        action_count=len(actionable),
        batch_count=len(batches),
        batches=tuple(batches),
    )


def render_publish_experiment_json(design: PublishExperimentDesign) -> str:
    return json.dumps(design.to_dict(), ensure_ascii=False, indent=2, sort_keys=True)


def render_publish_experiment_markdown(design: PublishExperimentDesign) -> str:
    lines = [
        "# 分批发布实验设计",
        "",
        f"- status: {design.status}",
        f"- actions: {design.action_count}",
        f"- batches: {design.batch_count}",
        "",
        "| batch | day | assets | treatment | holdout | attribution |",
        "|---|---:|---|---|---|---|",
    ]
    for batch in design.batches:
        lines.append(
            f"| {batch.batch_id} | {batch.day} | {'; '.join(batch.assets)} | "
            f"{', '.join(batch.treatment_query_families)} | {', '.join(batch.holdout_query_families)} | {batch.attribution_rule} |"
        )
    lines.extend(
        [
            "",
            "## Stop Rules",
            "",
            "- 每批发布后至少做同平台、同问题、同账号状态复测。",
            "- 如果目标问题提升小于 holdout 自然波动，不进入正向策略记忆库。",
            "- 如果 risky claim rate 上升，即使排序提升也不能算高质量成功。",
            "",
        ]
    )
    return "\n".join(lines)


def _action_id(row: Mapping[str, Any], batch_number: int, item_index: int) -> str:
    raw = str(row.get("action_id") or row.get("asset") or f"batch_{batch_number}_{item_index}")
    return "".join(ch if ch.isalnum() or ch in {"_", "-"} else "_" for ch in raw)[:120]


def _query_family_split(assets: Sequence[str]) -> tuple[tuple[str, ...], tuple[str, ...]]:
    text = " ".join(assets).lower()
    treatment: list[str] = []
    if "brand" in text or "facts" in text or "alilo" in text:
        treatment.append("brand")
    if "category" in text or "guide" in text or "early-education" in text:
        treatment.append("narrow_category")
    if "faq" in text or "v12" in text:
        treatment.append("conversion")
    if "third" in text or "media" in text or "community" in text:
        treatment.append("citation")
    if not treatment:
        treatment = ["brand", "narrow_category"]
    all_families = ("brand", "broad_category", "narrow_category", "comparison", "conversion", "risk")
    holdout = tuple(item for item in all_families if item not in set(treatment))
    return tuple(dict.fromkeys(treatment)), holdout

