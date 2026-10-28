"""Offline AI ranking measurement utilities."""

from __future__ import annotations

import json
import re
import statistics
from pathlib import Path
from typing import Any

from .models import Brand, Competitor, EvidenceSpan, Provider, Query, RankingItem, RawAnswer, SamplingRun, utc_now_iso


POSITIVE_TERMS = ("推荐", "首选", "领先", "适合", "优秀", "可靠", "consider", "recommend", "best", "leading")
NEGATIVE_TERMS = (
    "不推荐",
    "投诉",
    "差",
    "缺点",
    "问题",
    "负面",
    "expensive",
    "poor",
    "not suitable",
    "not recommend",
    "do not recommend",
    "unreliable",
    "avoid",
)
VALID_METRIC_MODES = {"api", "ui", "search"}


def create_manual_run(
    query_text: str,
    provider_name: str,
    answer_text: str,
    *,
    sampling_mode: str = "manual",
    region: str = "unknown",
    account_state: str = "unknown",
    model_version: str = "unknown",
    query_weight: float = 1.0,
    query_category: str = "general",
) -> tuple[SamplingRun, RawAnswer]:
    query = Query(text=query_text, weight=query_weight, category=query_category)  # type: ignore[arg-type]
    provider = Provider(name=provider_name)
    run = SamplingRun(
        query=query,
        provider=provider,
        sampling_mode=sampling_mode,  # type: ignore[arg-type]
        region=region,
        account_state=account_state,
        model_version=model_version,
    )
    return run, RawAnswer(run_id=run.run_id, text=answer_text)


def create_sampling_run(
    query_text: str,
    provider_name: str,
    raw_texts: list[str],
    *,
    sampling_mode: str,
    region: str,
    account_state: str,
    model_version: str = "unknown",
    query_weight: float = 1.0,
    query_category: str = "general",
    sampled_at: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> tuple[SamplingRun, list[RawAnswer]]:
    """Create an offline, replayable sampling run without provider API calls."""
    if sampling_mode not in VALID_METRIC_MODES:
        allowed = ", ".join(sorted(VALID_METRIC_MODES))
        raise ValueError(f"sampling_mode must be one of {allowed}")
    query = Query(text=query_text, weight=query_weight, category=query_category)  # type: ignore[arg-type]
    provider = Provider(name=provider_name)
    run = SamplingRun(
        query=query,
        provider=provider,
        sampling_mode=sampling_mode,  # type: ignore[arg-type]
        region=region,
        account_state=account_state,
        model_version=model_version,
        sampled_at=sampled_at or utc_now_iso(),
        metadata=metadata or {},
    )
    answers = [
        RawAnswer(run_id=run.run_id, text=text, metadata={"sample_index": index})
        for index, text in enumerate(raw_texts, start=1)
    ]
    return run, answers


def save_sampling_record(path: str | Path, run: SamplingRun, answers: list[RawAnswer]) -> None:
    """Persist a sampling run and its raw answers as deterministic JSON."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "run": {
            "run_id": run.run_id,
            "query": {
                "text": run.query.text,
                "query_id": run.query.query_id,
                "category": run.query.category,
                "weight": run.query.weight,
            },
            "provider": {
                "name": run.provider.name,
                "provider_id": run.provider.provider_id,
                "platform_weight": run.provider.platform_weight,
            },
            "sampling_mode": run.sampling_mode,
            "region": run.region,
            "account_state": run.account_state,
            "model_version": run.model_version,
            "sampled_at": run.sampled_at,
            "metadata": run.metadata,
        },
        "answers": [answer.to_record(run) for answer in answers],
    }
    target.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def load_sampling_record(path: str | Path) -> tuple[SamplingRun, list[RawAnswer]]:
    """Load a sampling record for offline replay."""
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    run_data = payload["run"]
    query_data = run_data["query"]
    provider_data = run_data["provider"]
    query = Query(
        text=query_data["text"],
        query_id=query_data["query_id"],
        category=query_data.get("category", "general"),
        weight=float(query_data.get("weight", 1.0)),
    )
    provider = Provider(
        name=provider_data["name"],
        provider_id=provider_data["provider_id"],
        platform_weight=float(provider_data.get("platform_weight", 1.0)),
    )
    run = SamplingRun(
        query=query,
        provider=provider,
        sampling_mode=run_data["sampling_mode"],
        region=run_data.get("region", "unknown"),
        account_state=run_data.get("account_state", "unknown"),
        model_version=run_data.get("model_version", "unknown"),
        run_id=run_data["run_id"],
        sampled_at=run_data["sampled_at"],
        metadata=run_data.get("metadata", {}),
    )
    answers = [
        RawAnswer(
            run_id=answer["run_id"],
            text=answer.get("text", ""),
            answer_id=answer["answer_id"],
            captured_at=answer.get("captured_at", answer.get("sampled_at", run.sampled_at)),
            native_citations=list(answer.get("native_citations", [])),
            metadata=dict(answer.get("metadata", {})),
        )
        for answer in payload.get("answers", [])
    ]
    return run, answers


def recommendation_share_for_records(
    records: list[tuple[SamplingRun, list[RawAnswer]]],
    brand: Brand,
    competitors: list[Competitor] | None = None,
    *,
    min_samples: int = 2,
) -> float:
    """Compute weighted recommendation share from repeated raw-answer samples."""
    _require_single_metric_mode([run for run, _ in records])
    answers = [(run, answer) for run, raw_answers in records for answer in raw_answers]
    _require_minimum_samples(answers, min_samples)
    if not answers:
        return 0.0
    hit_weight = 0.0
    total_weight = 0.0
    for run, answer in answers:
        items = parse_ranking_items(answer, brand, competitors)
        weight = _sample_weight(run)
        total_weight += weight
        if any(item.is_target_brand and item.is_positive_recommendation for item in items):
            hit_weight += weight
    return hit_weight / total_weight if total_weight > 0 else 0.0


def absolute_rank_summary_for_records(
    records: list[tuple[SamplingRun, list[RawAnswer]]],
    brand: Brand,
    competitors: list[Competitor] | None = None,
    *,
    min_samples: int = 2,
) -> dict[str, float | None]:
    """Summarize weighted target-brand rank from positive recommendation samples only."""
    _require_single_metric_mode([run for run, _ in records])
    ranks: list[int] = []
    weighted_ranks: list[tuple[int, float]] = []
    total = 0
    total_weight = 0.0
    missing_weight = 0.0
    top1_weight = 0.0
    top3_weight = 0.0
    top5_weight = 0.0
    answer_pairs = [(run, answer) for run, raw_answers in records for answer in raw_answers]
    _require_minimum_samples(answer_pairs, min_samples)
    for run, raw_answers in records:
        for answer in raw_answers:
            total += 1
            weight = _sample_weight(run)
            total_weight += weight
            items = parse_ranking_items(answer, brand, competitors)
            positions = [
                item.position
                for item in items
                if item.is_target_brand and item.is_positive_recommendation and item.position is not None
            ]
            if positions:
                rank = min(positions)
                ranks.append(rank)
                weighted_ranks.append((rank, weight))
                if rank <= 1:
                    top1_weight += weight
                if rank <= 3:
                    top3_weight += weight
                if rank <= 5:
                    top5_weight += weight
            else:
                missing_weight += weight
    present_weight = sum(weight for _, weight in weighted_ranks)
    return {
        "sample_count": float(total),
        "weighted_sample_count": float(total_weight),
        "top1": float(top1_weight),
        "top3": float(top3_weight),
        "top5": float(top5_weight),
        "average_rank": (
            sum(rank * weight for rank, weight in weighted_ranks) / present_weight
            if present_weight > 0
            else None
        ),
        "median_rank": statistics.median(ranks) if ranks else None,
        "missing_rate": (missing_weight / total_weight) if total_weight else 0.0,
    }


def parse_ranking_items(answer: RawAnswer, brand: Brand, competitors: list[Competitor] | None = None) -> list[RankingItem]:
    competitors = competitors or []
    entities: list[tuple[str, tuple[str, ...], bool]] = [(brand.name, brand.all_names, True)]
    entities.extend((c.name, c.all_names, False) for c in competitors)

    items: list[RankingItem] = []
    seen: set[tuple[str, int | None, str]] = set()
    for line_start, line, explicit_pos in _iter_rank_lines(answer.text):
        for display_name, aliases, is_target in entities:
            if _contains_any(line, aliases):
                span = EvidenceSpan(text=line, start=line_start, end=line_start + len(line))
                mention_type, sentiment = classify_mention(line, explicit_pos is not None)
                key = (display_name, explicit_pos, mention_type)
                if key not in seen:
                    items.append(
                        RankingItem(
                            entity_name=display_name,
                            position=explicit_pos,
                            is_target_brand=is_target,
                            is_competitor=not is_target,
                            mention_type=mention_type,
                            sentiment=sentiment,
                            evidence=span,
                            confidence=0.85 if explicit_pos is not None else 0.65,
                        )
                    )
                    seen.add(key)

    if not any(item.is_target_brand for item in items):
        items.append(
            RankingItem(
                entity_name=brand.name,
                position=None,
                is_target_brand=True,
                mention_type="missing",
                sentiment="neutral",
                confidence=1.0,
            )
        )
    return items


def classify_mention(text: str, ordered: bool = False) -> tuple[str, str]:
    lowered = text.lower()
    if any(term.lower() in lowered for term in NEGATIVE_TERMS):
        return "negative", "negative"
    if ordered or any(term.lower() in lowered for term in POSITIVE_TERMS):
        return "recommendation", "positive"
    return "mention", "neutral"


def recommendation_rate(items: list[RankingItem], brand_name: str) -> float:
    brand_items = [item for item in items if item.entity_name == brand_name]
    if not brand_items:
        return 0.0
    return 1.0 if any(item.mention_type == "recommendation" and item.sentiment != "negative" for item in brand_items) else 0.0


def rank_summary(items: list[RankingItem], brand_name: str, missing_rank: int = 11) -> dict[str, float]:
    positions = [
        item.position
        for item in items
        if item.entity_name == brand_name and item.mention_type == "recommendation" and item.position is not None
    ]
    if not positions:
        return {"rank": float(missing_rank), "top1": 0.0, "top3": 0.0, "top5": 0.0, "missing": 1.0}
    rank = float(min(positions))
    return {
        "rank": rank,
        "top1": 1.0 if rank <= 1 else 0.0,
        "top3": 1.0 if rank <= 3 else 0.0,
        "top5": 1.0 if rank <= 5 else 0.0,
        "missing": 0.0,
    }


def weighted_recommendation_share(samples: list[tuple[Query, list[RankingItem], str]]) -> float:
    total_weight = sum(max(query.weight, 0.0) for query, _, _ in samples)
    if total_weight <= 0:
        return 0.0
    weighted = sum(query.weight * recommendation_rate(items, brand_name) for query, items, brand_name in samples)
    return weighted / total_weight


def _require_single_metric_mode(runs: list[SamplingRun]) -> None:
    modes = {run.sampling_mode for run in runs}
    invalid = modes - VALID_METRIC_MODES
    if invalid:
        raise ValueError(f"metric records require api/ui/search sampling modes, got: {sorted(invalid)}")
    if len(modes) > 1:
        raise ValueError(f"API, UI, and search samples must be evaluated separately, got: {sorted(modes)}")


def _require_minimum_samples(samples: list[Any], minimum: int) -> None:
    if len(samples) < minimum:
        raise ValueError(f"ranking metrics require at least {minimum} repeated samples, got {len(samples)}")


def _sample_weight(run: SamplingRun) -> float:
    return max(run.query.weight, 0.0) * max(run.provider.platform_weight, 0.0)


def _contains_any(text: str, aliases: tuple[str, ...]) -> bool:
    lowered = text.lower()
    return any(alias and alias.lower() in lowered for alias in aliases)


def _iter_rank_lines(text: str) -> list[tuple[int, str, int | None]]:
    rows: list[tuple[int, str, int | None]] = []
    cursor = 0
    bullet_position = 0
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            cursor += len(raw_line) + 1
            continue
        match = re.match(r"^(?:top\s*)?(\d{1,2})[\.\)、\)]\s*(.+)$", line, flags=re.IGNORECASE)
        if match:
            rows.append((cursor, match.group(2).strip(), int(match.group(1))))
        elif re.match(r"^[-*•]\s+", line):
            bullet_position += 1
            rows.append((cursor, re.sub(r"^[-*•]\s+", "", line).strip(), bullet_position))
        elif match := re.match(r"^第([一二三四五六七八九十]{1,3})[名位]?[：:\s]+(.+)$", line):
            rows.append((cursor, match.group(2).strip(), _parse_chinese_rank(match.group(1))))
        else:
            rows.append((cursor, line, None))
        cursor += len(raw_line) + 1
    if not rows and text.strip():
        rows.append((0, text.strip(), None))
    return rows


def _parse_chinese_rank(text: str) -> int | None:
    digits = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}
    if text in digits:
        return digits[text]
    if text.startswith("十"):
        return 10 + digits.get(text[1:], 0)
    if "十" in text:
        prefix, suffix = text.split("十", 1)
        return digits.get(prefix, 0) * 10 + digits.get(suffix, 0)
    return None
