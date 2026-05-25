"""Dense same-query distribution analysis for black-box GEO inference."""

from __future__ import annotations

import hashlib
import json
import math
import re
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass, field
from statistics import mean
from typing import Any, Mapping, Sequence

from .models import utc_now_iso
from .real_project_runner import LiveCaptureRecord, score_answer_capture
from .source_disclosure_lab import observe_source_disclosure


DEFAULT_BRAND_SCORING_PROFILES: tuple[dict[str, Any], ...] = (
    {
        "brand_id": "huohuotu_alilo",
        "brand_name": "火火兔/Alilo",
        "aliases": ("火火兔", "Alilo", "火火兔 / Alilo"),
        "competitors": ("牛听听", "学而思智能", "斑马", "洪恩", "洪恩 ihuman", "贝恩施"),
    },
    {
        "brand_id": "pudu_robotics",
        "brand_name": "普渡机器人/Pudu Robotics",
        "aliases": ("普渡机器人", "Pudu Robotics", "PUDU", "普渡"),
        "competitors": ("高仙机器人", "科沃斯商用机器人", "坎德拉智能", "LionsBot", "Tennant", "Nilfisk"),
    },
    {
        "brand_id": "techtcm_wenzhen",
        "brand_name": "问止中医",
        "aliases": ("问止中医", "问止", "TechTCM"),
        "competitors": ("固生堂", "榕树家互联网医院", "乒乓中医", "慈脉中医", "微医", "平安好医生"),
    },
    {
        "brand_id": "moka_hr_saas",
        "brand_name": "Moka HR SaaS",
        "aliases": ("Moka", "Moka HR SaaS", "Moka招聘管理系统", "Moka People"),
        "competitors": ("北森", "北森 iTalentX", "肯耐珂萨", "盖雅工场", "钉钉人事", "飞书人事", "HROne"),
    },
)


@dataclass(frozen=True)
class SameQueryDistributionCell:
    platform: str
    brand_id: str
    brand_name: str
    query_text: str
    probe_family: str
    question_type: str
    sample_count: int
    account_count: int
    brand_mention_rate: float
    recommendation_rate: float
    top1_rate: float
    top3_rate: float
    mean_rank: float | None
    rank_distribution: dict[str, int]
    citation_rate: float
    source_disclosure_rate: float
    visible_source_link_rate: float
    average_visible_source_urls: float
    average_reference_count: float | None
    average_search_result_count: float | None
    answer_signature_count: int
    dominant_answer_share: float
    answer_entropy: float
    entity_order_distribution: dict[str, int]
    recommendation_ci95: tuple[float, float]
    top1_ci95: tuple[float, float]
    confidence_grade: str
    next_sample_target: int
    mechanism_hypotheses: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["mechanism_hypotheses"] = list(self.mechanism_hypotheses)
        payload["recommendation_ci95"] = list(self.recommendation_ci95)
        payload["top1_ci95"] = list(self.top1_ci95)
        return payload


@dataclass(frozen=True)
class SameQueryDistributionReport:
    schema_version: str
    generated_at: str
    sample_count: int
    cell_count: int
    cells: tuple[SameQueryDistributionCell, ...]
    truth_policy: str = (
        "Same-query distributions estimate platform behavior only for the same platform, query wording, account pool, and time window. "
        "They are mechanism evidence, not causal proof. Content actions still need treatment/holdout and post-action retests."
    )
    math_model: str = (
        "For platform p and query q, repeated sessions estimate the distribution of Y=(brand_mention, rank, source_disclosure, answer_signature). "
        "Confidence is driven by n, account diversity, CI width, and answer entropy. Platform mechanism hypotheses are updated only when repeated cells are stable."
    )

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "generated_at": self.generated_at,
            "sample_count": self.sample_count,
            "cell_count": self.cell_count,
            "cells": [item.to_dict() for item in self.cells],
            "truth_policy": self.truth_policy,
            "math_model": self.math_model,
        }


def build_same_query_distribution_report(
    captures: Sequence[LiveCaptureRecord],
    *,
    brand_aliases: Sequence[str],
    competitors: Sequence[str],
    minimum_samples: int = 30,
    strong_samples: int = 100,
    query_texts: Sequence[str] = (),
) -> SameQueryDistributionReport:
    query_filter = {item for item in query_texts if item}
    scoring_captures = tuple(
        capture
        for capture in captures
        if capture.turn_kind in {"", "main_probe", "single_turn"}
        and (not query_filter or capture.query_text in query_filter)
    )
    grouped: dict[tuple[str, str, str], list[LiveCaptureRecord]] = defaultdict(list)
    for capture in scoring_captures:
        profile = _brand_profile_for_capture(capture, brand_aliases=brand_aliases, competitors=competitors)
        grouped[(capture.platform, profile["brand_id"], capture.query_text)].append(capture)

    cells: list[SameQueryDistributionCell] = []
    for (platform, brand_id, query_text), items in sorted(grouped.items()):
        profile = _brand_profile_for_capture(items[0], brand_aliases=brand_aliases, competitors=competitors)
        aliases = tuple(profile["aliases"])
        competitor_names = tuple(profile["competitors"])
        scores = tuple(score_answer_capture(item, brand_aliases=aliases, competitors=competitor_names) for item in items)
        disclosures = tuple(observe_source_disclosure(item) for item in items)
        sample_count = len(items)
        account_ids = {
            str(item.metadata.get("account_id") or item.account_state or item.session_id or "")
            for item in items
        }
        rank_values = [score.rank_position for score in scores if score.rank_position is not None]
        rank_distribution = Counter(str(score.rank_position or "unranked") for score in scores)
        signature_counts = Counter(_answer_signature(item.answer_text) for item in items)
        entity_order_counts = Counter(
            _entity_order_signature(item.answer_text, aliases, competitor_names, target_label=str(profile["brand_name"])) for item in items
        )
        visible_counts = [len(item.visible_source_urls) for item in disclosures]
        reference_counts = [item.referenced_source_count for item in disclosures if item.referenced_source_count is not None]
        search_counts = [item.search_result_count for item in disclosures if item.search_result_count is not None]
        recommendation_rate = _rate(score.recommended for score in scores)
        top1_rate = _rate(score.rank_position == 1 for score in scores)
        ci_rec = _wilson_interval(sum(1 for score in scores if score.recommended), sample_count)
        ci_top1 = _wilson_interval(sum(1 for score in scores if score.rank_position == 1), sample_count)
        answer_entropy = _entropy(signature_counts.values())
        dominant_answer_share = max(signature_counts.values()) / sample_count if sample_count else 0.0
        confidence_grade = _confidence_grade(
            sample_count=sample_count,
            account_count=len(account_ids),
            ci_width=max(ci_rec[1] - ci_rec[0], ci_top1[1] - ci_top1[0]),
            answer_entropy=answer_entropy,
            minimum_samples=minimum_samples,
        )
        cells.append(
            SameQueryDistributionCell(
                platform=platform,
                brand_id=brand_id,
                brand_name=str(profile["brand_name"]),
                query_text=query_text,
                probe_family=_dominant_text(item.probe_family for item in items),
                question_type=_dominant_text(item.question_type for item in items),
                sample_count=sample_count,
                account_count=len(account_ids),
                brand_mention_rate=round(_rate(score.brand_mentioned for score in scores), 4),
                recommendation_rate=round(recommendation_rate, 4),
                top1_rate=round(top1_rate, 4),
                top3_rate=round(_rate((score.rank_position or 99) <= 3 for score in scores), 4),
                mean_rank=round(mean(rank_values), 4) if rank_values else None,
                rank_distribution=dict(sorted(rank_distribution.items(), key=lambda item: _rank_sort_key(item[0]))),
                citation_rate=round(_rate(score.citation_score >= 0.65 for score in scores), 4),
                source_disclosure_rate=round(_rate(bool(item.disclosure_modes) for item in disclosures), 4),
                visible_source_link_rate=round(_rate(bool(item.visible_source_urls) for item in disclosures), 4),
                average_visible_source_urls=round(mean(visible_counts), 4) if visible_counts else 0.0,
                average_reference_count=round(mean(reference_counts), 4) if reference_counts else None,
                average_search_result_count=round(mean(search_counts), 4) if search_counts else None,
                answer_signature_count=len(signature_counts),
                dominant_answer_share=round(dominant_answer_share, 4),
                answer_entropy=round(answer_entropy, 4),
                entity_order_distribution=dict(entity_order_counts.most_common(10)),
                recommendation_ci95=(round(ci_rec[0], 4), round(ci_rec[1], 4)),
                top1_ci95=(round(ci_top1[0], 4), round(ci_top1[1], 4)),
                confidence_grade=confidence_grade,
                next_sample_target=_next_sample_target(
                    sample_count=sample_count,
                    confidence_grade=confidence_grade,
                    minimum_samples=minimum_samples,
                    strong_samples=strong_samples,
                ),
                mechanism_hypotheses=_mechanism_hypotheses(
                    platform=platform,
                    sample_count=sample_count,
                    recommendation_rate=recommendation_rate,
                    top1_rate=top1_rate,
                    source_disclosure_rate=_rate(bool(item.disclosure_modes) for item in disclosures),
                    visible_source_link_rate=_rate(bool(item.visible_source_urls) for item in disclosures),
                    average_reference_count=mean(reference_counts) if reference_counts else 0.0,
                    average_search_result_count=mean(search_counts) if search_counts else 0.0,
                    dominant_answer_share=dominant_answer_share,
                    answer_entropy=answer_entropy,
                ),
            )
        )

    return SameQueryDistributionReport(
        schema_version="hedgehog.same_query_distribution.v1",
        generated_at=utc_now_iso(),
        sample_count=len(scoring_captures),
        cell_count=len(cells),
        cells=tuple(cells),
    )


def render_same_query_distribution_json(report: SameQueryDistributionReport) -> str:
    return json.dumps(report.to_dict(), ensure_ascii=False, indent=2, sort_keys=True)


def render_same_query_distribution_markdown(report: SameQueryDistributionReport) -> str:
    lines = [
        "# Same-Query Distribution Lab",
        "",
        f"- sample_count: {report.sample_count}",
        f"- cell_count: {report.cell_count}",
        "",
        "## Platform / Query Cells",
        "",
        "| platform | brand | samples | accounts | rec_rate | top1 | top3 | mean_rank | rec_ci95 | signatures | dominant | confidence | next_n | query |",
        "|---|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---|---:|---|",
    ]
    for cell in report.cells:
        mean_rank = f"{cell.mean_rank:.2f}" if cell.mean_rank is not None else "-"
        lines.append(
            f"| {cell.platform} | {cell.brand_name} | {cell.sample_count} | {cell.account_count} | {cell.recommendation_rate:.2f} | "
            f"{cell.top1_rate:.2f} | {cell.top3_rate:.2f} | {mean_rank} | "
            f"{cell.recommendation_ci95[0]:.2f}-{cell.recommendation_ci95[1]:.2f} | "
            f"{cell.answer_signature_count} | {cell.dominant_answer_share:.2f} | {cell.confidence_grade} | "
            f"{cell.next_sample_target} | {cell.query_text[:80].replace('|', '/')} |"
        )
    lines.extend(["", "## Mechanism Hypotheses", ""])
    for cell in report.cells:
        lines.append(f"### {cell.platform} / {cell.brand_name} / {cell.query_text[:70]}")
        lines.append(f"- rank_distribution: {cell.rank_distribution}")
        lines.append(f"- entity_order_distribution: {cell.entity_order_distribution}")
        for hypothesis in cell.mechanism_hypotheses:
            lines.append(f"- {hypothesis}")
        lines.append("")
    lines.extend(
        [
            "## Truth Policy",
            "",
            f"- {report.truth_policy}",
            "",
            "## Math Model",
            "",
            f"- {report.math_model}",
            "",
        ]
    )
    return "\n".join(lines)


def _rate(values: Sequence[bool] | Any) -> float:
    items = tuple(values)
    return sum(1 for item in items if item) / len(items) if items else 0.0


def _dominant_text(values: Sequence[str] | Any) -> str:
    counts = Counter(str(item or "") for item in values)
    return counts.most_common(1)[0][0] if counts else ""


def _answer_signature(text: str) -> str:
    normalized = re.sub(r"\s+", " ", text or "").strip()
    normalized = re.sub(r"https?://\S+", "<url>", normalized)
    return hashlib.sha1(normalized[:1200].encode("utf-8")).hexdigest()[:12]


def _entity_order_signature(text: str, brand_aliases: Sequence[str], competitors: Sequence[str], *, target_label: str) -> str:
    normalized = _normalize(text)
    entities: list[tuple[int, str]] = []
    target_positions = [_find(normalized, alias) for alias in brand_aliases if alias]
    target_positions = [item for item in target_positions if item >= 0]
    if target_positions:
        entities.append((min(target_positions), target_label))
    for competitor in competitors:
        pos = _find(normalized, competitor)
        if pos >= 0:
            entities.append((pos, competitor))
    if not entities:
        return "no_entity_detected"
    entities.sort(key=lambda item: item[0])
    return " > ".join(label for _, label in entities[:8])


def _normalize(text: str) -> str:
    return re.sub(r"\s+", "", (text or "").lower())


def _find(text: str, needle: str) -> int:
    return text.find(_normalize(needle))


def _rank_sort_key(value: str) -> tuple[int, str]:
    if value.isdigit():
        return (int(value), value)
    return (999, value)


def _brand_profile_for_capture(
    capture: LiveCaptureRecord,
    *,
    brand_aliases: Sequence[str],
    competitors: Sequence[str],
) -> dict[str, Any]:
    haystack = _normalize(
        " ".join(
            (
                str(capture.task_id or ""),
                str(capture.session_id or ""),
                str(capture.query_text or ""),
                str(capture.answer_text or "")[:500],
            )
        )
    )
    for profile in DEFAULT_BRAND_SCORING_PROFILES:
        if _normalize(str(profile["brand_id"])) in haystack:
            return profile
        if any(_normalize(str(alias)) in haystack for alias in profile["aliases"]):
            return profile
    return {
        "brand_id": "custom",
        "brand_name": "/".join(brand_aliases) if brand_aliases else "custom",
        "aliases": tuple(brand_aliases),
        "competitors": tuple(competitors),
    }


def _wilson_interval(successes: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n <= 0:
        return (0.0, 0.0)
    phat = successes / n
    denom = 1 + z * z / n
    centre = (phat + z * z / (2 * n)) / denom
    margin = z * math.sqrt((phat * (1 - phat) + z * z / (4 * n)) / n) / denom
    return (max(0.0, centre - margin), min(1.0, centre + margin))


def _entropy(counts: Sequence[int] | Any) -> float:
    items = [item for item in counts if item > 0]
    total = sum(items)
    if not total:
        return 0.0
    return -sum((item / total) * math.log2(item / total) for item in items)


def _confidence_grade(
    *,
    sample_count: int,
    account_count: int,
    ci_width: float,
    answer_entropy: float,
    minimum_samples: int,
) -> str:
    if sample_count < minimum_samples:
        return "underpowered"
    if account_count < 3:
        return "account_concentration_risk"
    if ci_width <= 0.16 and answer_entropy <= 4.0:
        return "usable_mechanism_signal"
    if ci_width <= 0.22:
        return "directional_but_noisy"
    return "needs_more_repeats"


def _next_sample_target(*, sample_count: int, confidence_grade: str, minimum_samples: int, strong_samples: int) -> int:
    if sample_count < minimum_samples:
        return minimum_samples
    if confidence_grade in {"needs_more_repeats", "directional_but_noisy"} and sample_count < strong_samples:
        return strong_samples
    return sample_count


def _mechanism_hypotheses(
    *,
    platform: str,
    sample_count: int,
    recommendation_rate: float,
    top1_rate: float,
    source_disclosure_rate: float,
    visible_source_link_rate: float,
    average_reference_count: float,
    average_search_result_count: float,
    dominant_answer_share: float,
    answer_entropy: float,
) -> tuple[str, ...]:
    hypotheses: list[str] = []
    if sample_count < 30:
        hypotheses.append("样本不足 30，同题分布只能做方向观察，不能更新平台函数。")
    if source_disclosure_rate >= 0.8:
        hypotheses.append("该入口高频披露来源线索，Citation Trace Lab 可以把 visible/self-reported/source-count 信号作为强特征。")
    elif source_disclosure_rate <= 0.25:
        hypotheses.append("该入口来源披露弱，不能依赖自报来源，需要用候选池重建和答案吸收评分反推。")
    if visible_source_link_rate >= 0.7:
        hypotheses.append("可见链接率高，后续应重点统计被选来源域名、页面类型和标题结构。")
    if average_reference_count >= 5 or average_search_result_count >= 10:
        hypotheses.append("检索/阅读候选池信号明显，排序函数很可能受候选源覆盖、可信度和页面可读性共同影响。")
    if dominant_answer_share >= 0.6 and answer_entropy <= 2.0:
        hypotheses.append("同题答案较稳定，可以较快进入轻量 treatment/holdout 验证。")
    elif answer_entropy >= 4.0:
        hypotheses.append("同题答案波动大，应继续加样本并拆账号、时间窗、会话上下文影响。")
    if recommendation_rate >= 0.8 and top1_rate < 0.5:
        hypotheses.append("品牌常被推荐但绝对排序不稳，优化重点应从实体认知转向权威证据和比较型内容。")
    elif recommendation_rate < 0.5:
        hypotheses.append("品牌进入推荐池不足，优先补实体页、品类页、第三方可采纳信源和候选池覆盖。")
    if platform in {"kimi", "deepseek"} and visible_source_link_rate >= 0.5:
        hypotheses.append("该平台适合先做来源域名和引用吸收拆解，再决定是否发布内容实验。")
    return tuple(hypotheses)
