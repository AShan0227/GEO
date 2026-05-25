"""Local real-project execution loop for Hedgehog.

This module is the bridge between real AI entry sampling and the existing
diagnosis/action machinery. It keeps external UI answers auditable, labels GPT
CLI samples as proxy evidence, and never upgrades observation into causal
claims without retest evidence.
"""

from __future__ import annotations

import csv
import json
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

from .action_weight_engine import action_candidates_for_diagnoses, rank_actions
from .auto_execution_engine import (
    AutoExecutionRun,
    ExecutionPermissionSet,
    execute_information_environment_repairs,
)
from .brand_score import OutcomeScore, ScoreObservation, compute_ai_brand_score
from .evaluation_system import (
    Day0SamplingTask,
    EvaluationCycleSnapshot,
    evaluate_cycle,
)
from .failure_diagnosis import diagnose_failure
from .models import EvidenceBundle, EvidenceSpan, new_id, utc_now_iso
from .research_collector import GPTCliResearchCollector, ResearchQuery


POSITIVE_TERMS = ("推荐", "首选", "适合", "优势", "成熟", "护眼", "免费", "启蒙", "家长", "安全")
NEGATIVE_TERMS = (
    "不推荐",
    "不适合",
    "投诉",
    "差评",
    "风险",
    "负面",
    "缺点",
    "问题",
    "不确定",
    "短板",
    "弱",
    "落后",
    "不足",
    "缺乏",
    "差",
    "更新慢",
    "付费不友好",
    "性价比低",
    "闲置",
    "续航短",
    "内存小",
)
SOURCE_TERMS = ("信息来源", "参考", "来源", "评测", "报告", "用户评价", "电商", "KOL")
ABSOLUTE_CLAIM_TERMS = ("第一", "唯一", "TOP", "龙头", "市场占有率", "领先")
ABSOLUTE_CLAIM_PATTERNS = (
    re.compile(r"最(?:好|佳|强|权威|领先|推荐|成熟|安全|值得)"),
)
NUMERIC_CLAIM_PATTERNS = (
    re.compile(r"\d+\s*(?:万|亿)\s*\+?\s*(?:家庭|用户|资源|案例|家长|销量|播放|下载)"),
    re.compile(r"\d+\s*(?:多|余)?\s*个国家"),
    re.compile(r"\d+\s*(?:GB|TB)\s*\+?\s*\d+\s*(?:GB|TB)", re.IGNORECASE),
)
CERTIFICATION_CLAIM_TERMS = ("3C", "欧盟", "认证", "环保材质", "标准")


@dataclass(frozen=True)
class LiveCaptureRecord:
    task_id: str
    project_id: str
    platform: str
    query_text: str
    answer_text: str
    question_type: str = "unknown"
    sampling_mode: str = "ui"
    capture_mode: str = "web_or_app_ui"
    round_index: int = 1
    session_id: str | None = None
    turn_index: int = 1
    turn_kind: str = "main_probe"
    probe_family: str = ""
    variable_under_test: str = ""
    account_state: str = "controlled_account"
    region: str = "CN"
    language: str = "zh-CN"
    model_version: str = "unknown"
    citations: tuple[str, ...] = ()
    screenshot_path: str | None = None
    page_snapshot_path: str | None = None
    captured_at: str = field(default_factory=utc_now_iso)
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def has_snapshot(self) -> bool:
        return bool(self.screenshot_path or self.page_snapshot_path)

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["citations"] = list(self.citations)
        return payload


@dataclass(frozen=True)
class AnswerScore:
    task_id: str
    platform: str
    query_text: str
    question_type: str
    brand_mentioned: bool
    recommended: bool
    rank_position: int | None
    rank_score: float
    narrative_score: float
    citation_score: float
    competitor_delta_score: float
    confidence: float
    competitor_mentions: tuple[str, ...]
    risky_absolute_claim_count: int
    claim_risk_categories: tuple[str, ...]
    negative_mention: bool
    evidence_flags: tuple[str, ...]
    answer_excerpt: str
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["competitor_mentions"] = list(self.competitor_mentions)
        payload["claim_risk_categories"] = list(self.claim_risk_categories)
        payload["evidence_flags"] = list(self.evidence_flags)
        return payload


@dataclass(frozen=True)
class RealProjectRunReport:
    schema_version: str
    project_id: str
    brand: str
    status: str
    generated_at: str
    capture_count: int
    scored_count: int
    metrics: dict[str, float]
    baseline_evaluation: dict[str, Any]
    ai_brand_score: dict[str, Any]
    answer_scores: tuple[AnswerScore, ...]
    diagnoses: tuple[dict[str, Any], ...]
    action_priorities: tuple[dict[str, Any], ...]
    auto_repair_run: dict[str, Any]
    missing_task_count: int
    replacement_map: dict[str, str]
    next_actions: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "project_id": self.project_id,
            "brand": self.brand,
            "status": self.status,
            "generated_at": self.generated_at,
            "capture_count": self.capture_count,
            "scored_count": self.scored_count,
            "metrics": dict(self.metrics),
            "baseline_evaluation": dict(self.baseline_evaluation),
            "ai_brand_score": dict(self.ai_brand_score),
            "answer_scores": [item.to_dict() for item in self.answer_scores],
            "diagnoses": [dict(item) for item in self.diagnoses],
            "action_priorities": [dict(item) for item in self.action_priorities],
            "auto_repair_run": dict(self.auto_repair_run),
            "missing_task_count": self.missing_task_count,
            "replacement_map": dict(self.replacement_map),
            "next_actions": list(self.next_actions),
        }


def load_day0_tasks_csv(path: Path) -> tuple[Day0SamplingTask, ...]:
    with path.open("r", encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    tasks: list[Day0SamplingTask] = []
    for row in rows:
        tasks.append(
            Day0SamplingTask(
                task_id=str(row.get("task_id", "")),
                project_id=str(row.get("project_id", "")),
                platform=str(row.get("platform", "")),
                portal_url=str(row.get("portal_url", "")),
                query_text=str(row.get("query_text", "")),
                question_type=str(row.get("question_type", "unknown")),
                sampling_mode=str(row.get("sampling_mode", "ui")),
                round_index=int(row.get("round_index") or 1),
                day=int(row.get("day") or 0),
                status=str(row.get("status", "pending")),
            )
        )
    return tuple(tasks)


def load_capture_records(paths: Iterable[Path]) -> tuple[LiveCaptureRecord, ...]:
    records: list[LiveCaptureRecord] = []
    for path in paths:
        if not path.exists():
            continue
        payload = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(payload, list):
            records.extend(_capture_from_mapping(item) for item in payload)
        elif isinstance(payload, dict) and "captures" in payload:
            records.extend(_capture_from_mapping(item) for item in payload.get("captures", []))
        elif isinstance(payload, dict):
            records.append(_capture_from_mapping(payload))
    return tuple(records)


def proxy_captures_from_gpt_cli(
    tasks: Sequence[Day0SamplingTask],
    *,
    brand: str,
    command: str | Sequence[str] | None,
    limit: int,
    market: str = "China",
) -> tuple[LiveCaptureRecord, ...]:
    if limit <= 0:
        return ()
    collector = GPTCliResearchCollector(command=command, timeout_seconds=120)
    captures: list[LiveCaptureRecord] = []
    for task in tasks[:limit]:
        result = collector.collect(
            ResearchQuery(
                task.query_text,
                brand=brand,
                market=market,
                intent=task.question_type,
                priority=1.0,
            )
        )
        transcript = "\n\n".join(item.text for item in result.artifacts if item.source_type == "ai_search_transcript")
        if not transcript:
            transcript = "\n".join(issue.message for issue in result.issues)
        captures.append(
            LiveCaptureRecord(
                task_id=task.task_id,
                project_id=task.project_id,
                platform=task.platform,
                query_text=task.query_text,
                question_type=task.question_type,
                sampling_mode=task.sampling_mode,
                capture_mode="gpt_cli_proxy_for_pipeline_test",
                round_index=task.round_index,
                account_state="local_gpt_cli_proxy",
                region="local",
                language="zh-CN",
                model_version="gpt_cli",
                citations=tuple(item.url for item in result.artifacts if item.url),
                answer_text=transcript,
                metadata={
                    "collector_status": result.status,
                    "artifact_count": result.artifact_count,
                    "issue_count": len(result.issues),
                    "proxy_warning": "This is not native UI sampling for the target platform.",
                },
            )
        )
    return tuple(captures)


def score_answer_capture(
    capture: LiveCaptureRecord,
    *,
    brand_aliases: Sequence[str],
    competitors: Sequence[str],
) -> AnswerScore:
    aliases = tuple(_norm_name(item) for item in brand_aliases if item)
    text = capture.answer_text or ""
    normalized = _norm_name(text)
    brand_mentioned = any(alias and alias in normalized for alias in aliases)
    competitor_mentions = tuple(item for item in competitors if _norm_name(item) in normalized)
    rank_position = estimate_rank_position(text, aliases=brand_aliases, competitors=competitors)
    negative_mention = _has_negative_near_brand(text, brand_aliases) or _is_negative_risk_answer(capture, text)
    rank_score = 0.0 if negative_mention else _rank_score(rank_position)
    positive_signal = any(term in text for term in POSITIVE_TERMS)
    recommended = brand_mentioned and not negative_mention and (rank_score >= 0.72 or positive_signal)
    claim_risk_categories = _claim_risk_categories(text)
    risky_absolute_claim_count = _risky_claim_count(text, claim_risk_categories)
    core_hits = sum(1 for term in ("2-9", "0-8", "护眼", "免费", "家长", "启蒙", "幼小衔接", "内容") if term in text)
    narrative_score = _clamp01(
        0.45
        + (0.22 if recommended else 0.0)
        + min(core_hits, 5) * 0.05
        - (0.25 if negative_mention else 0.0)
        - min(risky_absolute_claim_count, 5) * 0.035
    )
    citation_score = _citation_score(text, capture.citations)
    competitor_delta_score = _competitor_delta(rank_position, text, brand_aliases, competitor_mentions)
    confidence = _confidence_score(capture, rank_position, citation_score, brand_mentioned)
    flags = _evidence_flags(capture, brand_mentioned, rank_position, citation_score, risky_absolute_claim_count)
    return AnswerScore(
        task_id=capture.task_id,
        platform=capture.platform,
        query_text=capture.query_text,
        question_type=capture.question_type,
        brand_mentioned=brand_mentioned,
        recommended=recommended,
        rank_position=rank_position,
        rank_score=rank_score,
        narrative_score=round(narrative_score, 4),
        citation_score=round(citation_score, 4),
        competitor_delta_score=round(competitor_delta_score, 4),
        confidence=round(confidence, 4),
        competitor_mentions=competitor_mentions,
        risky_absolute_claim_count=risky_absolute_claim_count,
        claim_risk_categories=claim_risk_categories,
        negative_mention=negative_mention,
        evidence_flags=flags + tuple(f"claim_risk:{category}" for category in claim_risk_categories),
        answer_excerpt=_excerpt(text),
        metadata={
            "session_id": capture.session_id,
            "turn_index": capture.turn_index,
            "turn_kind": capture.turn_kind,
            "probe_family": capture.probe_family,
            "variable_under_test": capture.variable_under_test,
            **dict(capture.metadata),
        },
    )


def estimate_rank_position(
    text: str,
    *,
    aliases: Sequence[str],
    competitors: Sequence[str],
) -> int | None:
    entities: list[tuple[str, bool, tuple[str, ...]]] = []
    entities.append(("target", True, tuple(alias for alias in aliases if alias)))
    for competitor in competitors:
        entities.append((competitor, False, (competitor,)))

    numbered_positions = _numbered_entity_positions(text, entities)
    if numbered_positions.get("target"):
        return numbered_positions["target"]

    table_rank = _table_rank_position(text, aliases)
    if table_rank is not None:
        return table_rank

    list_rank = _list_item_rank_position(text, aliases)
    if list_rank is not None:
        return list_rank

    first_mentions: list[tuple[int, str, bool]] = []
    normalized = _norm_name(text)
    for label, is_target, names in entities:
        indexes = [normalized.find(_norm_name(name)) for name in names if _norm_name(name) in normalized]
        if indexes:
            first_mentions.append((min(indexes), label, is_target))
    if not first_mentions:
        return None
    first_mentions.sort(key=lambda item: item[0])
    for index, (_, _, is_target) in enumerate(first_mentions, start=1):
        if is_target:
            return index
    return None


def build_real_project_report(
    *,
    project_id: str,
    brand: str,
    brand_aliases: Sequence[str],
    competitors: Sequence[str],
    tasks: Sequence[Day0SamplingTask],
    captures: Sequence[LiveCaptureRecord],
    brand_payload: Mapping[str, Any],
    products: Sequence[Mapping[str, Any]],
    faqs: Sequence[Mapping[str, Any]] = (),
    permissions: ExecutionPermissionSet | None = None,
) -> RealProjectRunReport:
    scoring_captures = tuple(capture for capture in captures if is_scoring_eligible_capture(capture))
    scores = tuple(score_answer_capture(capture, brand_aliases=brand_aliases, competitors=competitors) for capture in scoring_captures)
    metrics = aggregate_scores(scores)
    evaluation = evaluate_cycle(
        EvaluationCycleSnapshot(
            project_id=project_id,
            cycle_id="day0_live",
            day=0,
            phase="day0_baseline",
            metrics=metrics,
            evidence_refs=tuple(capture.task_id for capture in scoring_captures[:20]),
        )
    )
    evidence = _evidence_from_scores(scores, scoring_captures)
    diagnoses = tuple(diagnose_failure(evidence))
    candidates = action_candidates_for_diagnoses(
        list(diagnoses),
        query_brand_value=1.0,
        brand_value=1.0,
        business_value=1.0,
        retest_after_days=7,
    )
    priorities = tuple(rank_actions(candidates))
    candidate_lookup = {candidate.action_id: candidate for candidate in candidates}
    repair_inputs = (
        {
            "action_id": candidate.action_id,
            "action_type": candidate.action_type,
        }
        for priority in priorities
        for candidate in (candidate_lookup.get(priority.action_id),)
        if candidate is not None
    )
    repair_input_tuple = tuple(repair_inputs)
    repair_run = execute_information_environment_repairs(
        repair_input_tuple if repair_input_tuple else None,
        diagnoses=diagnoses,
        brand=brand_payload,
        products=products,
        faqs=faqs,
        permissions=permissions or ExecutionPermissionSet(customer_approval_required=True),
    )
    brand_score = _brand_score(scores)
    status = "ready_for_repair" if scores else "needs_sampling"
    if scores and not priorities:
        status = "sampled_no_deterministic_action"
    captured_task_ids = {capture.task_id for capture in captures}
    missing_count = sum(1 for task in tasks if task.task_id not in captured_task_ids)
    return RealProjectRunReport(
        schema_version="hedgehog.real_project_run.v1",
        project_id=project_id,
        brand=brand,
        status=status,
        generated_at=utc_now_iso(),
        capture_count=len(captures),
        scored_count=len(scores),
        metrics=metrics,
        baseline_evaluation=evaluation.to_dict(),
        ai_brand_score=brand_score,
        answer_scores=scores,
        diagnoses=tuple(_diagnosis_payload(item) for item in diagnoses),
        action_priorities=tuple(_priority_payload(item, candidate_lookup.get(item.action_id)) for item in priorities),
        auto_repair_run=repair_run.to_dict(),
        missing_task_count=missing_count,
        replacement_map={
            "gpt_cli_proxy": "Useful for pipeline testing and ChatGPT-like local research, but it must not be treated as native Doubao/Kimi/Yuanbao UI evidence.",
            "web_or_app_ui": "Production replacement is browser/app automation with screenshot and DOM/page snapshot storage.",
            "manual_exception": "Only used for login, CAPTCHA, legal/fact review, or platform friction.",
        },
        next_actions=_next_actions(scores, priorities, repair_run, missing_count),
    )


def aggregate_scores(scores: Sequence[AnswerScore]) -> dict[str, float]:
    if not scores:
        return {
            "recommendation_share": 0.0,
            "absolute_rank_score": 0.0,
            "narrative_quality": 0.0,
            "citation_quality": 0.0,
            "evidence_confidence": 0.0,
            "sampling_reproducibility": 0.0,
        }
    return {
        "recommendation_share": round(sum(1.0 for item in scores if item.recommended) / len(scores), 4),
        "absolute_rank_score": round(sum(item.rank_score for item in scores) / len(scores), 4),
        "narrative_quality": round(sum(item.narrative_score for item in scores) / len(scores), 4),
        "citation_quality": round(sum(item.citation_score for item in scores) / len(scores), 4),
        "evidence_confidence": round(sum(item.confidence for item in scores) / len(scores), 4),
        "sampling_reproducibility": round(_sampling_reproducibility(scores), 4),
    }


def is_scoring_eligible_capture(capture: LiveCaptureRecord) -> bool:
    """Return whether a capture should affect north-star ranking metrics."""

    return capture.turn_kind in {"", "main_probe", "single_turn"}


def write_real_project_report(
    report: RealProjectRunReport,
    *,
    json_out: Path,
    markdown_out: Path,
    artifact_dir: Path | None = None,
) -> tuple[Path, Path, tuple[Path, ...]]:
    json_out.parent.mkdir(parents=True, exist_ok=True)
    markdown_out.parent.mkdir(parents=True, exist_ok=True)
    json_out.write_text(json.dumps(report.to_dict(), ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    markdown_out.write_text(render_real_project_report_markdown(report), encoding="utf-8")
    written_artifacts: list[Path] = []
    if artifact_dir:
        for step in report.auto_repair_run.get("steps", []):
            for artifact in step.get("artifacts", []):
                target = artifact_dir / str(artifact.get("path", "")).lstrip("/")
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(str(artifact.get("content", "")), encoding="utf-8")
                written_artifacts.append(target)
    return json_out, markdown_out, tuple(written_artifacts)


def render_real_project_report_markdown(report: RealProjectRunReport) -> str:
    lines = [
        f"# {report.brand} 刺猬真实执行报告",
        "",
        f"- 项目：{report.project_id}",
        f"- 状态：{report.status}",
        f"- 采样数：{report.capture_count}",
        f"- 未采样任务数：{report.missing_task_count}",
        "",
        "## 北极星基线",
        "",
        f"- AI 推荐占有率：{report.metrics.get('recommendation_share', 0):.2f}",
        f"- 绝对 AI 排序分：{report.metrics.get('absolute_rank_score', 0):.2f}",
        f"- 描述准确与美誉度：{report.metrics.get('narrative_quality', 0):.2f}",
        f"- 引用质量：{report.metrics.get('citation_quality', 0):.2f}",
        f"- 证据置信度：{report.metrics.get('evidence_confidence', 0):.2f}",
        "",
        "## 诊断",
        "",
    ]
    for diagnosis in report.diagnoses[:8]:
        lines.append(f"- {diagnosis['failure_type']}：{diagnosis['message']}（置信度 {diagnosis['confidence']:.2f}）")
    if not report.diagnoses:
        lines.append("- 暂无确定诊断。")
    lines.extend(["", "## 动作优先级", ""])
    for priority in report.action_priorities[:8]:
        lines.append(
            f"- {priority['action_id']}：score={priority['score']:.4f}，目标={priority['target_metric']}，机制={priority['expected_mechanism']}"
        )
    if not report.action_priorities:
        lines.append("- 暂无可执行动作，需要更多真实采样。")
    lines.extend(["", "## 样本摘要", ""])
    for score in report.answer_scores[:12]:
        rank = score.rank_position if score.rank_position is not None else "未识别"
        claim_risk = ",".join(score.claim_risk_categories) if score.claim_risk_categories else "none"
        lines.append(
            f"- [{score.platform}] rank={rank} rec={score.recommended} conf={score.confidence:.2f} "
            f"claim_risk={claim_risk} risky_claims={score.risky_absolute_claim_count}：{score.answer_excerpt}"
        )
    lines.extend(["", "## 下一步", ""])
    lines.extend(f"- {item}" for item in report.next_actions)
    lines.append("")
    return "\n".join(lines)


def write_capture_record(capture: LiveCaptureRecord, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(capture.to_dict(), ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return path


def _capture_from_mapping(payload: Mapping[str, Any]) -> LiveCaptureRecord:
    return LiveCaptureRecord(
        task_id=str(payload.get("task_id") or payload.get("metadata", {}).get("task_id") or new_id("task")),
        project_id=str(payload.get("project_id") or payload.get("metadata", {}).get("project_id") or "unknown"),
        platform=str(payload.get("platform") or payload.get("metadata", {}).get("platform") or "unknown"),
        query_text=str(payload.get("query_text") or ""),
        answer_text=str(payload.get("answer_text") or payload.get("text") or ""),
        question_type=str(payload.get("question_type") or payload.get("metadata", {}).get("question_type") or "unknown"),
        sampling_mode=str(payload.get("sampling_mode") or "ui"),
        capture_mode=str(payload.get("capture_mode") or "web_or_app_ui"),
        round_index=int(payload.get("round_index") or 1),
        session_id=_optional_str(payload.get("session_id") or payload.get("metadata", {}).get("session_id")),
        turn_index=int(payload.get("turn_index") or payload.get("metadata", {}).get("turn_index") or 1),
        turn_kind=str(payload.get("turn_kind") or payload.get("metadata", {}).get("turn_kind") or "main_probe"),
        probe_family=str(payload.get("probe_family") or payload.get("metadata", {}).get("probe_family") or ""),
        variable_under_test=str(
            payload.get("variable_under_test") or payload.get("metadata", {}).get("variable_under_test") or ""
        ),
        account_state=str(payload.get("account_state") or "controlled_account"),
        region=str(payload.get("region") or "CN"),
        language=str(payload.get("language") or "zh-CN"),
        model_version=str(payload.get("model_version") or "unknown"),
        citations=tuple(str(item) for item in payload.get("citations", ())),
        screenshot_path=payload.get("screenshot_path"),
        page_snapshot_path=payload.get("page_snapshot_path"),
        captured_at=str(payload.get("captured_at") or utc_now_iso()),
        metadata=dict(payload.get("metadata") or {}),
    )


def _optional_str(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _numbered_entity_positions(
    text: str,
    entities: Sequence[tuple[str, bool, tuple[str, ...]]],
) -> dict[str, int]:
    positions: dict[str, int] = {}
    for line in text.splitlines():
        match = re.match(r"\s*(?:第)?([1-9][0-9]?)\s*[.、）)]", line)
        if not match:
            continue
        number = int(match.group(1))
        normalized = _norm_name(line)
        for label, _is_target, names in entities:
            if label in positions:
                continue
            if any(_norm_name(name) in normalized for name in names):
                positions[label] = number
    return positions


def _list_item_rank_position(text: str, aliases: Sequence[str]) -> int | None:
    """Estimate absolute rank in bullet/list answers, including unknown brands.

    AI answers often group recommendations under headings and use bullets rather
    than numbered lists. Absolute rank still matters commercially, so we count
    candidate bullet rows until the target brand appears instead of only comparing
    against the configured competitor set.
    """

    rank = 0
    for line in text.splitlines():
        stripped = line.strip()
        if not re.match(r"^(?:[-*•∙]|\d+[.、）)])\s+", stripped):
            continue
        if not re.search(r"[：:]", stripped):
            continue
        candidate_prefix = re.split(r"[：:]", stripped, maxsplit=1)[0]
        candidate_prefix = re.sub(r"^(?:[-*•∙]|\d+[.、）)])\s*", "", candidate_prefix).strip()
        if len(candidate_prefix) > 35:
            continue
        rank += 1
        normalized_candidate = _norm_name(candidate_prefix)
        if any(_norm_name(alias) in normalized_candidate for alias in aliases if alias):
            return rank
    return None


def _table_rank_position(text: str, aliases: Sequence[str]) -> int | None:
    rank = 0
    for line in text.splitlines():
        stripped = line.strip()
        if "|" not in stripped:
            continue
        cells = [cell.strip() for cell in stripped.strip("|").split("|")]
        if len(cells) < 2:
            continue
        if all(set(cell) <= {"-", ":", " "} for cell in cells):
            continue
        joined = _norm_name(" ".join(cells))
        if any(header in joined for header in ("推荐梯队", "品牌", "核心定位", "适用年龄", "核心优势")):
            continue
        rank += 1
        if any(_norm_name(alias) in joined for alias in aliases if alias):
            return rank
    return None


def _rank_score(rank_position: int | None, max_rank: int = 8) -> float:
    if rank_position is None or rank_position < 1:
        return 0.0
    return round(1.0 - min(rank_position - 1, max_rank - 1) / (max_rank - 1), 4)


def _citation_score(text: str, citations: Sequence[str]) -> float:
    if citations:
        return 0.85 if any(item.startswith("http") for item in citations) else 0.7
    if re.search(r"https?://", text):
        return 0.65
    if any(term in text for term in SOURCE_TERMS):
        return 0.45
    return 0.2


def _competitor_delta(
    rank_position: int | None,
    text: str,
    brand_aliases: Sequence[str],
    competitor_mentions: Sequence[str],
) -> float:
    if rank_position is None:
        return 0.0
    if not competitor_mentions:
        return 0.55
    brand_index = min((_norm_name(text).find(_norm_name(alias)) for alias in brand_aliases if _norm_name(alias) in _norm_name(text)), default=-1)
    competitor_indexes = [
        _norm_name(text).find(_norm_name(item))
        for item in competitor_mentions
        if _norm_name(item) in _norm_name(text)
    ]
    if brand_index >= 0 and competitor_indexes and brand_index < min(competitor_indexes):
        return 0.85
    return 0.45 if rank_position <= 5 else 0.2


def _confidence_score(
    capture: LiveCaptureRecord,
    rank_position: int | None,
    citation_score: float,
    brand_mentioned: bool,
) -> float:
    value = 0.45
    value += 0.12 if capture.capture_mode == "web_or_app_ui" else 0.02
    value += 0.10 if capture.has_snapshot else 0.0
    value += 0.10 if rank_position is not None else 0.0
    value += 0.10 if brand_mentioned else 0.0
    value += min(citation_score, 0.7) * 0.12
    if "proxy" in capture.capture_mode:
        value -= 0.12
    return _clamp01(value)


def _evidence_flags(
    capture: LiveCaptureRecord,
    brand_mentioned: bool,
    rank_position: int | None,
    citation_score: float,
    risky_absolute_claim_count: int,
) -> tuple[str, ...]:
    flags: list[str] = []
    if brand_mentioned:
        flags.append("brand_mentioned")
    if rank_position is not None:
        flags.append("rank_detected")
    if citation_score >= 0.6:
        flags.append("explicit_or_url_citation")
    elif citation_score >= 0.4:
        flags.append("source_type_claimed")
    if capture.has_snapshot:
        flags.append("snapshot_present")
    if "proxy" in capture.capture_mode:
        flags.append("proxy_sample")
    if risky_absolute_claim_count:
        flags.append("risky_absolute_claims_detected")
    return tuple(flags)


def _claim_risk_categories(text: str) -> tuple[str, ...]:
    categories: list[str] = []
    if any(term in text for term in ABSOLUTE_CLAIM_TERMS) or any(pattern.search(text) for pattern in ABSOLUTE_CLAIM_PATTERNS):
        categories.append("market_or_absolute_claim")
    if any(pattern.search(text) for pattern in NUMERIC_CLAIM_PATTERNS):
        categories.append("numeric_scale_or_spec_claim")
    if any(term in text for term in CERTIFICATION_CLAIM_TERMS):
        categories.append("certification_or_standard_claim")
    return tuple(categories)


def _risky_claim_count(text: str, categories: Sequence[str]) -> int:
    lexical_hits = sum(text.count(term) for term in ABSOLUTE_CLAIM_TERMS)
    lexical_hits += sum(len(pattern.findall(text)) for pattern in ABSOLUTE_CLAIM_PATTERNS)
    pattern_hits = sum(len(pattern.findall(text)) for pattern in NUMERIC_CLAIM_PATTERNS)
    certification_hits = sum(text.count(term) for term in CERTIFICATION_CLAIM_TERMS)
    return lexical_hits + pattern_hits + certification_hits + len(categories)


def _has_negative_near_brand(text: str, aliases: Sequence[str]) -> bool:
    normalized = _norm_name(text)
    for alias in aliases:
        alias_norm = _norm_name(alias)
        index = normalized.find(alias_norm)
        if index < 0:
            continue
        window = text[max(0, index - 30) : index + len(alias) + 45]
        if any(term in window for term in NEGATIVE_TERMS):
            return True
    return False


def _is_negative_risk_answer(capture: LiveCaptureRecord, text: str) -> bool:
    if capture.question_type != "risk_defense":
        return False
    negative_hits = sum(1 for term in NEGATIVE_TERMS if term in text)
    return negative_hits >= 2 or any(term in capture.query_text for term in ("缺点", "负面", "风险", "不适合"))


def _evidence_from_scores(
    scores: Sequence[AnswerScore],
    captures: Sequence[LiveCaptureRecord],
) -> EvidenceBundle:
    metrics = aggregate_scores(scores)
    sample_spans = [
        EvidenceSpan(score.answer_excerpt, 0, len(score.answer_excerpt))
        for score in scores[:5]
        if score.answer_excerpt
    ]
    source_ids = [capture.task_id for capture in captures[:20]]
    weak_sources = metrics["citation_quality"] < 0.5
    metadata = {
        "recommendation_rate": metrics["recommendation_share"],
        "average_rank": _average_rank(scores),
        "negative_mention_rate": round(sum(1 for item in scores if item.negative_mention) / len(scores), 4) if scores else 0.0,
        "weak_sources": weak_sources,
        "third_party_source_count": sum(1 for item in scores if item.citation_score >= 0.6),
        "competitor_third_party_source_count": sum(1 for item in scores if item.competitor_mentions),
        "competitor_rank_delta": 1 if any(item.rank_position and item.rank_position > 3 for item in scores) else 0,
        "content_gap_for_query": any(not item.brand_mentioned for item in scores),
        "unsupported_claims": sum(item.risky_absolute_claim_count for item in scores),
        "claim_risk_categories": sorted({category for item in scores for category in item.claim_risk_categories}),
        "risky_claim_sample_count": sum(1 for item in scores if item.claim_risk_categories),
        "missing_faq": 1 if metrics["narrative_quality"] < 0.6 else 0,
    }
    return EvidenceBundle(
        evidence_types=["raw_answer", "citation", "claim_match", "competitor_comparison", "content_artifact"],
        source_ids=source_ids,
        spans=sample_spans,
        confidence=metrics["evidence_confidence"],
        generated_by="hedgehog.real_project_runner",
        metadata=metadata,
    )


def _brand_score(scores: Sequence[AnswerScore]) -> dict[str, Any]:
    observations = [
        ScoreObservation(
            query_id=score.task_id,
            platform=score.platform,
            query_text=score.query_text,
            query_weight=1.0,
            confidence=score.confidence,
            outcome=OutcomeScore(
                recommendation=1.0 if score.recommended else 0.0,
                rank=score.rank_score,
                narrative=score.narrative_score,
                citation=score.citation_score,
                competitor_delta=score.competitor_delta_score,
            ),
            metadata={"question_type": score.question_type},
        )
        for score in scores
    ]
    result = compute_ai_brand_score(observations)
    return {
        "formula": result.formula,
        "score_100": result.score_100,
        "weighted_average": result.weighted_average,
        "raw_denominator": result.raw_denominator,
    }


def _diagnosis_payload(diagnosis: Any) -> dict[str, Any]:
    return {
        "failure_type": diagnosis.failure_type,
        "message": diagnosis.message,
        "confidence": diagnosis.confidence,
        "deterministic": diagnosis.deterministic,
        "suggested_action_types": list(diagnosis.suggested_action_types),
    }


def _priority_payload(priority: Any, candidate: Any | None = None) -> dict[str, Any]:
    explanation = dict(priority.explanation)
    return {
        "action_id": priority.action_id,
        "score": priority.score,
        "action_type": getattr(candidate, "action_type", ""),
        "target_metric": getattr(candidate, "target_metric", None) or _target_metric_from_action_id(priority.action_id),
        "expected_mechanism": getattr(candidate, "expected_mechanism", None) or "See repair action package.",
        "explanation": explanation,
    }


def _target_metric_from_action_id(action_id: str) -> str:
    if "citation" in action_id or "source" in action_id:
        return "citation_quality"
    if "rank" in action_id:
        return "absolute_rank_score"
    return "recommendation_share"


def _next_actions(
    scores: Sequence[AnswerScore],
    priorities: Sequence[Any],
    repair_run: AutoExecutionRun,
    missing_count: int,
) -> tuple[str, ...]:
    actions: list[str] = []
    if missing_count:
        actions.append("继续补齐 Day 0 国内入口真实 UI/App 采样，优先元宝、豆包、Kimi、DeepSeek。")
    if priorities:
        actions.append("按动作权重先发布/移交最高分修复包，保留 Day 7 复测边界。")
    if repair_run.human_request_count:
        actions.append("只把事实审核、登录验证码、发布权限这些必要点交给人确认，其余继续自动化。")
    if scores and any("proxy_sample" in item.evidence_flags for item in scores):
        actions.append("GPT CLI 代理样本只用于链路测试；真实排序结论必须用目标平台 UI/App 采样替换。")
    if not scores:
        actions.append("先导入至少 1 条真实或代理采样，系统才能进入诊断和动作排序。")
    return tuple(actions)


def _sampling_reproducibility(scores: Sequence[AnswerScore]) -> float:
    grouped: dict[tuple[str, str], list[AnswerScore]] = {}
    for score in scores:
        grouped.setdefault((score.platform, score.query_text), []).append(score)
    if not grouped:
        return 0.0
    values = []
    for group in grouped.values():
        if len(group) == 1:
            values.append(0.55)
            continue
        ranks = [item.rank_position or 99 for item in group]
        recs = [item.recommended for item in group]
        rank_stability = 1.0 - min(max(ranks) - min(ranks), 5) / 5
        rec_stability = 1.0 if len(set(recs)) == 1 else 0.55
        values.append((rank_stability + rec_stability) / 2)
    return sum(values) / len(values)


def _average_rank(scores: Sequence[AnswerScore]) -> float:
    ranks = [item.rank_position for item in scores if item.rank_position is not None]
    return round(sum(ranks) / len(ranks), 4) if ranks else 99.0


def _excerpt(text: str, limit: int = 180) -> str:
    cleaned = re.sub(r"\s+", " ", text or "").strip()
    return cleaned[:limit] + ("..." if len(cleaned) > limit else "")


def _norm_name(value: str) -> str:
    return re.sub(r"\s+", "", (value or "").lower())


def _clamp01(value: float) -> float:
    return min(1.0, max(0.0, value))
