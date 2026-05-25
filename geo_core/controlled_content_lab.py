"""Controlled content experiment design for Hedgehog V3."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from typing import Any, Sequence

from .models import utc_now_iso


@dataclass(frozen=True)
class ControlledContentVariable:
    variable_id: str
    label: str
    weight: float
    levels: tuple[str, ...]
    expected_mechanism: str
    measurement_target: str

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["levels"] = list(self.levels)
        return payload


@dataclass(frozen=True)
class ControlledContentCell:
    cell_id: str
    query_family: str
    platform: str
    variables: tuple[str, ...]
    treatment_asset_type: str
    holdout_asset_type: str
    required_preconditions: tuple[str, ...]
    success_metrics: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        for key in ("variables", "required_preconditions", "success_metrics"):
            payload[key] = list(payload[key])
        return payload


@dataclass(frozen=True)
class ControlledContentLabPlan:
    schema_version: str
    status: str
    variable_count: int
    cell_count: int
    variables: tuple[ControlledContentVariable, ...]
    cells: tuple[ControlledContentCell, ...]
    generated_at: str = field(default_factory=utc_now_iso)

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "status": self.status,
            "variable_count": self.variable_count,
            "cell_count": self.cell_count,
            "variables": [item.to_dict() for item in self.variables],
            "cells": [item.to_dict() for item in self.cells],
            "generated_at": self.generated_at,
            "truth_policy": "Controlled content cells test adoption mechanisms before scaling customer publishing.",
            "dependency_order": [
                "query_pool",
                "day0_ai_entry_probe",
                "search_candidate_lab",
                "controlled_asset_publish",
                "citation_absorption_lab",
                "causal_retest",
            ],
        }


DEFAULT_VARIABLES: tuple[ControlledContentVariable, ...] = (
    ControlledContentVariable("title_intent_match", "标题是否贴合问题意图", 0.11, ("generic", "query_exact", "category_exact"), "提高搜索召回和片段匹配", "candidate_selection"),
    ControlledContentVariable("schema_depth", "Schema/结构化数据深度", 0.10, ("none", "basic", "product_faq_org"), "提高机器可解析性", "candidate_selection"),
    ControlledContentVariable("faq_depth", "FAQ 覆盖深度", 0.10, ("none", "short", "buyer_objection_deep"), "提高转化问题吸收", "absorption"),
    ControlledContentVariable("numeric_evidence", "可核验数字证据", 0.11, ("none", "single_fact", "multi_fact_with_source"), "提高事实支撑和引用可信度", "absorption"),
    ControlledContentVariable("comparison_table", "对比表", 0.10, ("none", "brand_vs_generic", "brand_vs_competitors"), "提高比较型答案结构吸收", "absorption"),
    ControlledContentVariable("author_authority", "作者/机构权威", 0.09, ("none", "brand_editor", "expert_or_media"), "提高来源可信度", "selection_and_absorption"),
    ControlledContentVariable("freshness", "更新时间和版本", 0.08, ("missing", "date_only", "date_plus_change_log"), "提高新鲜度信号", "selection"),
    ControlledContentVariable("page_length", "页面长度和信息密度", 0.08, ("thin", "medium", "deep"), "测试长结构内容是否更易吸收", "absorption"),
    ControlledContentVariable("third_party_refs", "第三方引用链", 0.12, ("none", "weak", "verified"), "提高非自卖自夸信源强度", "selection"),
    ControlledContentVariable("ai_native_surface", "AI-native surface", 0.11, ("none", "llms_txt", "llms_plus_ai_summary"), "提高 AI bot 可读性", "selection_and_absorption"),
)


def build_controlled_content_lab_plan(
    *,
    platforms: Sequence[str],
    query_families: Sequence[str],
    variables: Sequence[ControlledContentVariable] = DEFAULT_VARIABLES,
    max_cells: int = 60,
) -> ControlledContentLabPlan:
    cells: list[ControlledContentCell] = []
    sorted_variables = tuple(sorted(variables, key=lambda item: -item.weight))
    for platform in platforms:
        for query_family in query_families:
            selected = _variables_for_query_family(sorted_variables, query_family)
            cells.append(
                ControlledContentCell(
                    cell_id=f"controlled_{platform}_{query_family}_{len(cells)+1:03d}",
                    query_family=query_family,
                    platform=platform,
                    variables=tuple(item.variable_id for item in selected),
                    treatment_asset_type=_asset_type_for_query(query_family),
                    holdout_asset_type="matched_no_publish_or_unchanged_asset",
                    required_preconditions=(
                        "baseline_variance_report_ready",
                        "search_candidate_pool_ready",
                        "customer_claim_guardrails_ready",
                        "publish_approval_ready",
                    ),
                    success_metrics=(
                        "recommendation_share",
                        "absolute_rank_score",
                        "citation_selection_rate",
                        "citation_absorption_score",
                        "risky_claim_rate",
                    ),
                )
            )
            if len(cells) >= max_cells:
                break
        if len(cells) >= max_cells:
            break
    return ControlledContentLabPlan(
        schema_version="hedgehog.controlled_content_lab.v1",
        status="ready_for_review" if cells else "empty",
        variable_count=len(tuple(variables)),
        cell_count=len(cells),
        variables=tuple(variables),
        cells=tuple(cells),
    )


def render_controlled_content_json(plan: ControlledContentLabPlan) -> str:
    return json.dumps(plan.to_dict(), ensure_ascii=False, indent=2, sort_keys=True)


def render_controlled_content_markdown(plan: ControlledContentLabPlan) -> str:
    lines = [
        "# Controlled Content Lab",
        "",
        f"- status: {plan.status}",
        f"- variables: {plan.variable_count}",
        f"- cells: {plan.cell_count}",
        "",
        "## Variables",
        "",
    ]
    for variable in plan.variables:
        lines.append(f"- {variable.variable_id}: weight={variable.weight:.2f}, target={variable.measurement_target}, levels={', '.join(variable.levels)}")
    lines.extend(["", "## Cells", "", "| cell | platform | query_family | variables | treatment |", "|---|---|---|---|---|"])
    for cell in plan.cells[:40]:
        lines.append(f"| {cell.cell_id} | {cell.platform} | {cell.query_family} | {', '.join(cell.variables)} | {cell.treatment_asset_type} |")
    lines.append("")
    return "\n".join(lines)


def _variables_for_query_family(variables: Sequence[ControlledContentVariable], query_family: str) -> tuple[ControlledContentVariable, ...]:
    priority_by_family = {
        "brand": {"title_intent_match", "schema_depth", "author_authority", "ai_native_surface", "freshness"},
        "narrow_category": {"title_intent_match", "comparison_table", "third_party_refs", "page_length", "numeric_evidence"},
        "comparison": {"comparison_table", "third_party_refs", "numeric_evidence", "author_authority", "faq_depth"},
        "conversion": {"faq_depth", "schema_depth", "numeric_evidence", "ai_native_surface", "title_intent_match"},
        "risk": {"third_party_refs", "numeric_evidence", "author_authority", "freshness", "faq_depth"},
    }
    wanted = priority_by_family.get(query_family, {"title_intent_match", "schema_depth", "faq_depth", "third_party_refs", "ai_native_surface"})
    selected = [item for item in variables if item.variable_id in wanted]
    return tuple(selected[:5])


def _asset_type_for_query(query_family: str) -> str:
    return {
        "brand": "owned_brand_fact_page",
        "narrow_category": "category_fit_guide",
        "comparison": "comparison_table_page",
        "conversion": "faq_or_buying_decision_page",
        "risk": "claim_guardrail_and_reputation_page",
    }.get(query_family, "ai_native_test_page")
