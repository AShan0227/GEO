"""Project-level offline workflow for GEO measurement and evidence storage."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass, field
from typing import Any

from .action_weight_engine import action_candidates_for_diagnoses
from .citation_lab import analyze_citations
from .content_task_system import create_content_task
from .experiment_memory import classify_attribution
from .failure_diagnosis import diagnose_failure
from .models import (
    AttributionLevel,
    BaselineSnapshot,
    Brand,
    Competitor,
    EvidenceBundle,
    ExperimentRecord,
    Provider,
    Query,
    RawAnswer,
    RetestResult,
    SamplingRun,
    new_id,
    utc_now_iso,
)
from .ranking_lab import (
    absolute_rank_summary_for_records,
    parse_ranking_items,
    recommendation_share_for_records,
)
from .source_evidence_map import build_source_evidence_map
from .storage import (
    atomic,
    load_actions,
    load_claim_source_matches,
    load_claims,
    load_citations,
    load_content_tasks,
    load_diagnoses,
    load_evidence_bundles,
    load_experiment_rows,
    load_project,
    load_project_metrics,
    load_queries,
    load_rankings,
    load_raw_answers,
    load_sampling_runs,
    load_source_snapshots,
    load_surface_assets,
    save_action_candidate,
    save_claim,
    save_claim_source_match,
    save_citation,
    save_content_task,
    save_diagnosis,
    save_evidence_bundle,
    save_experiment_record,
    save_project,
    save_project_metric,
    save_query,
    save_ranking_item,
    save_raw_answer,
    save_sampling_run,
    save_source_snapshot,
)


@dataclass(frozen=True)
class Project:
    project_id: str
    name: str
    brand: Brand
    created_at: str
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class OfflineAnswerInput:
    query_text: str
    provider_name: str
    answer_text: str
    sampling_mode: str = "api"
    region: str = "unknown"
    account_state: str = "unknown"
    model_version: str = "unknown"
    query_category: str = "general"
    query_weight: float = 1.0
    sampled_at: str | None = None
    native_citations: tuple[str, ...] = ()
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ComputedMetric:
    metric_id: str
    sampling_mode: str
    value: Any
    source_run_ids: tuple[str, ...]


@dataclass(frozen=True)
class IngestResult:
    project_id: str
    run_ids: tuple[str, ...]
    answer_ids: tuple[str, ...]
    ranking_ids: tuple[str, ...]
    citation_ids: tuple[str, ...]
    evidence_id: str
    diagnosis_ids: tuple[str, ...]
    action_ids: tuple[str, ...]
    content_task_ids: tuple[str, ...]
    metric_rows: tuple[str, ...]
    metrics: tuple[ComputedMetric, ...]


def create_project(
    conn: sqlite3.Connection,
    *,
    brand_name: str,
    project_name: str | None = None,
    aliases: tuple[str, ...] = (),
    queries: tuple[str | Query, ...] = (),
    metadata: dict[str, Any] | None = None,
) -> Project:
    """Create a project with a brand and optional starting query set."""

    brand = Brand(name=brand_name, aliases=aliases)
    project = Project(
        project_id=new_id("project"),
        name=project_name or f"{brand_name} GEO Project",
        brand=brand,
        created_at=utc_now_iso(),
        metadata=metadata or {},
    )
    save_project(
        conn,
        project_id=project.project_id,
        name=project.name,
        brand=brand,
        metadata=project.metadata,
        created_at=project.created_at,
    )
    for item in queries:
        query = item if isinstance(item, Query) else Query(text=item)
        save_query(conn, query, project_id=project.project_id)
    return project


def ingest_offline_answers(
    conn: sqlite3.Connection,
    *,
    project_id: str,
    answers: tuple[OfflineAnswerInput, ...],
    competitors: tuple[str | Competitor, ...] = (),
    brand_domains: set[str] | None = None,
    competitor_domains: set[str] | None = None,
    query_brand_value: float = 1.0,
) -> IngestResult:
    """Replay offline answers, compute metrics, and persist all evidence."""

    if not answers:
        raise ValueError("at least one offline answer is required")

    with atomic(conn):
        return _ingest_offline_answers_tx(
            conn,
            project_id=project_id,
            answers=answers,
            competitors=competitors,
            brand_domains=brand_domains,
            competitor_domains=competitor_domains,
            query_brand_value=query_brand_value,
        )


def _ingest_offline_answers_tx(
    conn: sqlite3.Connection,
    *,
    project_id: str,
    answers: tuple[OfflineAnswerInput, ...],
    competitors: tuple[str | Competitor, ...],
    brand_domains: set[str] | None,
    competitor_domains: set[str] | None,
    query_brand_value: float,
) -> IngestResult:
    project_data = load_project(conn, project_id)
    brand: Brand = project_data["brand"]
    competitor_models = [_competitor(item) for item in competitors]
    existing_queries = {query.text: query for query in load_queries(conn, project_id)}

    run_ids: list[str] = []
    answer_ids: list[str] = []
    ranking_ids: list[str] = []
    citation_ids: list[str] = []
    records_by_mode: dict[str, list[tuple[SamplingRun, list[RawAnswer]]]] = {}
    citation_scores_by_mode: dict[str, list[float]] = {}
    citation_models = []
    claim_matches = []

    for sample in answers:
        query = existing_queries.get(sample.query_text) or Query(
            text=sample.query_text,
            category=sample.query_category,  # type: ignore[arg-type]
            weight=sample.query_weight,
        )
        existing_queries[query.text] = query
        provider = Provider(name=sample.provider_name)
        run = SamplingRun(
            query=query,
            provider=provider,
            sampling_mode=sample.sampling_mode,  # type: ignore[arg-type]
            region=sample.region,
            account_state=sample.account_state,
            model_version=sample.model_version,
            sampled_at=sample.sampled_at or utc_now_iso(),
            metadata=dict(sample.metadata),
        )
        answer = RawAnswer(
            run_id=run.run_id,
            text=sample.answer_text,
            native_citations=list(sample.native_citations),
            metadata=dict(sample.metadata),
        )

        save_sampling_run(conn, run, project_id=project_id)
        save_raw_answer(conn, answer)
        run_ids.append(run.run_id)
        answer_ids.append(answer.answer_id)
        records_by_mode.setdefault(run.sampling_mode, []).append((run, [answer]))

        for item in parse_ranking_items(answer, brand, competitor_models):
            ranking_ids.append(
                save_ranking_item(
                    conn,
                    item,
                    answer_id=answer.answer_id,
                    run_id=run.run_id,
                    project_id=project_id,
                )
            )

        citation_analysis = analyze_citations(
            answer,
            brand_domains=brand_domains,
            competitor_domains=competitor_domains,
        )
        citation_scores_by_mode.setdefault(run.sampling_mode, []).append(citation_analysis.citation_score)
        citation_models.extend(citation_analysis.citations)
        claim_matches.extend(citation_analysis.claim_source_matches)
        for claim in citation_analysis.claims:
            save_claim(
                conn,
                claim,
                answer_id=answer.answer_id,
                run_id=run.run_id,
                project_id=project_id,
                metadata={"workflow": "offline_ingest"},
            )
        for match in citation_analysis.claim_source_matches:
            save_claim_source_match(
                conn,
                match,
                answer_id=answer.answer_id,
                run_id=run.run_id,
                project_id=project_id,
                metadata={"workflow": "offline_ingest"},
            )
        for citation in citation_analysis.citations:
            if citation.source_snapshot:
                save_source_snapshot(
                    conn,
                    citation.source_snapshot,
                    answer_id=answer.answer_id,
                    run_id=run.run_id,
                    project_id=project_id,
                    metadata={"workflow": "offline_ingest", "citation_id": citation.citation_id},
                )
            citation_ids.append(
                save_citation(
                    conn,
                    citation,
                    answer_id=answer.answer_id,
                    run_id=run.run_id,
                    project_id=project_id,
                    metadata={"citation_score": citation_analysis.citation_score},
                )
            )

    metrics = _compute_metrics(records_by_mode, brand, competitor_models)
    metrics.extend(_citation_metrics(citation_scores_by_mode, records_by_mode))
    source_map = build_source_evidence_map(
        citation_models,
        claim_matches,
        owned_domains=list(brand_domains or []),
        competitor_domains=list(competitor_domains or []),
    )
    evidence = _project_evidence(
        source_ids=[*run_ids, *answer_ids, *citation_ids],
        metrics=metrics,
        has_citations=bool(citation_ids),
    )
    evidence.metadata["source_map"] = {
        "owned_sources": list(source_map.owned_sources),
        "third_party_sources": list(source_map.third_party_sources),
        "competitor_sources": list(source_map.competitor_sources),
        "claim_support_count": source_map.claim_support_count,
        "causal_claim_allowed": source_map.causal_claim_allowed,
    }
    evidence_id = save_evidence_bundle(conn, evidence, project_id=project_id)

    metric_rows = [
        save_project_metric(
            conn,
            project_id=project_id,
            metric_id=metric.metric_id,
            sampling_mode=metric.sampling_mode,
            value=metric.value,
            source_run_ids=list(metric.source_run_ids),
            evidence_id=evidence_id,
        )
        for metric in metrics
    ]

    diagnoses = diagnose_failure(evidence)
    diagnosis_ids = [
        save_diagnosis(conn, diagnosis, project_id=project_id, metadata={"workflow": "offline_ingest"})
        for diagnosis in diagnoses
    ]
    actions = action_candidates_for_diagnoses(
        diagnoses,
        query_brand_value=query_brand_value,
    )
    action_ids = [
        save_action_candidate(conn, action, project_id=project_id, metadata={"workflow": "offline_ingest"})
        for action in actions
    ]
    content_tasks = _content_tasks_from_evidence(
        brand=brand,
        answers=answers,
        source_map=evidence.metadata["source_map"],
        citation_ids=citation_ids,
    )
    content_task_ids = [
        save_content_task(conn, task, project_id=project_id, metadata={"workflow": "offline_ingest"})
        for task in content_tasks
    ]

    return IngestResult(
        project_id=project_id,
        run_ids=tuple(run_ids),
        answer_ids=tuple(answer_ids),
        ranking_ids=tuple(ranking_ids),
        citation_ids=tuple(citation_ids),
        evidence_id=evidence_id,
        diagnosis_ids=tuple(diagnosis_ids),
        action_ids=tuple(action_ids),
        content_task_ids=tuple(content_task_ids),
        metric_rows=tuple(metric_rows),
        metrics=tuple(metrics),
    )


def project_snapshot(conn: sqlite3.Connection, *, project_id: str) -> dict[str, Any]:
    """Load the persisted workflow state for project-level inspection."""

    project = load_project(conn, project_id)
    return {
        "project": project,
        "queries": load_queries(conn, project_id),
        "sampling_runs": load_sampling_runs(conn, project_id),
        "raw_answers": [
            answer
            for run in load_sampling_runs(conn, project_id)
            for answer in load_raw_answers(conn, run.run_id)
        ],
        "rankings": load_rankings(conn, project_id=project_id),
        "citations": load_citations(conn, project_id=project_id),
        "claims": load_claims(conn, project_id=project_id),
        "claim_source_matches": load_claim_source_matches(conn, project_id=project_id),
        "source_snapshots": load_source_snapshots(conn, project_id=project_id),
        "evidence_bundles": load_evidence_bundles(conn, project_id=project_id),
        "metrics": load_project_metrics(conn, project_id=project_id),
        "diagnoses": load_diagnoses(conn, project_id=project_id),
        "actions": load_actions(conn, project_id=project_id),
        "experiments": load_experiment_rows(conn, project_id=project_id),
        "content_tasks": load_content_tasks(conn, project_id=project_id),
        "surface_assets": load_surface_assets(conn, project_id=project_id),
    }


def record_retest_result(
    conn: sqlite3.Connection,
    *,
    project_id: str,
    metric_id: str,
    retest_value: float,
    baseline_metric_row_id: str | None = None,
    holdout_delta: float = 0.0,
    action_ids: tuple[str, ...] = (),
    evidence_source_ids: tuple[str, ...] = (),
) -> str:
    """Persist a baseline-vs-retest experiment and derived lift metric."""

    with atomic(conn):
        baseline_row = _select_baseline_metric(
            load_project_metrics(conn, project_id=project_id),
            metric_id=metric_id,
            metric_row_id=baseline_metric_row_id,
        )
        baseline_value = _metric_numeric_value(baseline_row["value"], metric_id)
        actions = _select_actions(load_actions(conn, project_id=project_id), action_ids, metric_id)
        if not actions:
            raise ValueError("retest experiment requires at least one persisted action candidate")

        baseline = BaselineSnapshot(
            metric_id=metric_id,
            metric_value=baseline_value,
            sampling_run_id=(baseline_row.get("source_run_ids") or ["unknown"])[0],
            captured_at=baseline_row["computed_at"],
        )
        source_ids = [
            *baseline_row.get("source_run_ids", []),
            *evidence_source_ids,
            f"retest:{metric_id}:{utc_now_iso()}",
        ]
        retest_evidence = EvidenceBundle(
            evidence_types=["retest_result"],  # type: ignore[arg-type]
            source_ids=source_ids,
            confidence=0.75,
            generated_by="project_workflow.record_retest_result",
            attribution_level=AttributionLevel.OBSERVED,
            metadata={
                "metric_id": metric_id,
                "baseline_value": baseline_value,
                "retest_value": retest_value,
                "holdout_delta": holdout_delta,
            },
        )
        experiment_evidence = EvidenceBundle(
            evidence_types=["sampling_run", "retest_result"],  # type: ignore[arg-type]
            source_ids=source_ids,
            confidence=0.8,
            generated_by="project_workflow.record_retest_result",
            attribution_level=classify_attribution(
                has_retest=True,
                mechanism_evidence=bool(actions),
                holdout_support=abs(holdout_delta) > 0,
                controlled_rollout=False,
            ),
            metadata={"baseline_metric_row_id": baseline_row["metric_row_id"]},
        )
        retest = RetestResult(
            metric_id=metric_id,
            baseline_value=baseline_value,
            retest_value=retest_value,
            holdout_delta=holdout_delta,
            evidence=retest_evidence,
        )
        record = ExperimentRecord(
            experiment_id=new_id("experiment"),
            baseline=baseline,
            actions=tuple(actions),
            retest=retest,
            attribution_level=experiment_evidence.attribution_level,
            evidence=experiment_evidence,
        )
        experiment_id = save_experiment_record(conn, record, project_id=project_id, metadata={"workflow": "record_retest"})
        save_project_metric(
            conn,
            project_id=project_id,
            metric_id="lift",
            sampling_mode=str(baseline_row["sampling_mode"]),
            value={
                "metric_id": metric_id,
                "baseline_value": baseline_value,
                "retest_value": retest_value,
                "holdout_delta": holdout_delta,
                "lift": retest.lift,
                "attribution_level": record.attribution_level.value,
            },
            source_run_ids=source_ids,
            evidence_id=record.evidence.evidence_id,
            metadata={"experiment_id": experiment_id},
        )
        return experiment_id


def _compute_metrics(
    records_by_mode: dict[str, list[tuple[SamplingRun, list[RawAnswer]]]],
    brand: Brand,
    competitors: list[Competitor],
) -> list[ComputedMetric]:
    metrics: list[ComputedMetric] = []
    for mode, records in sorted(records_by_mode.items()):
        run_ids = tuple(run.run_id for run, _ in records)
        recommendation_share = recommendation_share_for_records(records, brand, competitors)
        rank_summary = absolute_rank_summary_for_records(records, brand, competitors)
        metrics.append(
            ComputedMetric(
                metric_id="recommendation_share",
                sampling_mode=mode,
                value=recommendation_share,
                source_run_ids=run_ids,
            )
        )
        metrics.append(
            ComputedMetric(
                metric_id="absolute_rank",
                sampling_mode=mode,
                value=rank_summary,
                source_run_ids=run_ids,
            )
        )
    return metrics


def _citation_metrics(
    scores_by_mode: dict[str, list[float]],
    records_by_mode: dict[str, list[tuple[SamplingRun, list[RawAnswer]]]],
) -> list[ComputedMetric]:
    metrics: list[ComputedMetric] = []
    for mode, scores in sorted(scores_by_mode.items()):
        if not scores:
            continue
        run_ids = tuple(run.run_id for run, _ in records_by_mode.get(mode, []))
        metrics.append(
            ComputedMetric(
                metric_id="citation_score",
                sampling_mode=mode,
                value=sum(scores) / len(scores),
                source_run_ids=run_ids,
            )
        )
    return metrics


def _content_tasks_from_evidence(
    *,
    brand: Brand,
    answers: tuple[OfflineAnswerInput, ...],
    source_map: dict[str, Any],
    citation_ids: list[str],
) -> list[Any]:
    tasks = []
    owned_sources = source_map.get("owned_sources", [])
    competitor_sources = source_map.get("competitor_sources", [])
    if owned_sources and len(citation_ids) >= len(answers):
        return tasks

    source_gap = "One or more sampled AI answers lacked brand-owned citable sources."
    if not owned_sources:
        source_gap = "Brand-owned citable sources were not observed in the sampled AI answers."
    if competitor_sources:
        source_gap += " Competitor-owned sources appeared before equivalent brand evidence."
    target_query = answers[0].query_text if answers else f"{brand.name} recommendation"
    tasks.append(
        create_content_task(
            task_id=new_id("content_task"),
            source_gap=source_gap,
            target_query=target_query,
            evidence_points=["raw answer samples", "citation analysis", "source evidence map"],
            review_risk=0.25,
        )
    )
    return tasks


def _select_baseline_metric(
    rows: list[dict[str, Any]],
    *,
    metric_id: str,
    metric_row_id: str | None,
) -> dict[str, Any]:
    candidates = [row for row in rows if row["metric_id"] == metric_id]
    if metric_row_id is not None:
        candidates = [row for row in candidates if row["metric_row_id"] == metric_row_id]
    if not candidates:
        raise ValueError(f"no baseline metric found for {metric_id}")
    return candidates[-1]


def _metric_numeric_value(value: Any, metric_id: str) -> float:
    if isinstance(value, (int, float)):
        return float(value)
    if metric_id == "absolute_rank" and isinstance(value, dict):
        rank = value.get("average_rank")
        if rank is None:
            raise ValueError("absolute_rank retest requires a baseline average_rank")
        return float(rank)
    raise ValueError(f"metric {metric_id} is not numeric enough for retest")


def _select_actions(actions: list[Any], action_ids: tuple[str, ...], metric_id: str) -> list[Any]:
    if action_ids:
        wanted = set(action_ids)
        selected = [action for action in actions if action.action_id in wanted]
    else:
        selected = [action for action in actions if action.target_metric == metric_id]
    return selected


def _project_evidence(source_ids: list[str], metrics: list[ComputedMetric], has_citations: bool) -> EvidenceBundle:
    metric_map: dict[str, dict[str, Any]] = {}
    for metric in metrics:
        metric_map.setdefault(metric.sampling_mode, {})[metric.metric_id] = metric.value

    recommendation_rates = [
        float(metric.value)
        for metric in metrics
        if metric.metric_id == "recommendation_share" and isinstance(metric.value, (float, int))
    ]
    average_ranks = [
        metric.value.get("average_rank")
        for metric in metrics
        if metric.metric_id == "absolute_rank" and isinstance(metric.value, dict)
    ]
    missing_rates = [
        metric.value.get("missing_rate", 0.0)
        for metric in metrics
        if metric.metric_id == "absolute_rank" and isinstance(metric.value, dict)
    ]

    evidence_types = ["raw_answer", "sampling_run"]
    if has_citations:
        evidence_types.append("citation")

    return EvidenceBundle(
        evidence_types=evidence_types,  # type: ignore[arg-type]
        source_ids=source_ids,
        confidence=0.85,
        generated_by="project_workflow",
        attribution_level="observed",  # type: ignore[arg-type]
        metadata={
            "metrics": metric_map,
            "recommendation_rate": min(recommendation_rates) if recommendation_rates else 0.0,
            "average_rank": max((rank for rank in average_ranks if rank is not None), default=None),
            "brand_missing": any(float(rate or 0.0) > 0 for rate in missing_rates),
        },
    )


def _competitor(item: str | Competitor) -> Competitor:
    if isinstance(item, Competitor):
        return item
    return Competitor(name=item)
