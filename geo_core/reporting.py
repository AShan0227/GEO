"""Report and export generation for offline GEO projects."""

from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from dataclasses import fields, is_dataclass
from enum import Enum
from pathlib import Path
from typing import Any, Iterable, Mapping

from .models import Brand, Competitor, RawAnswer, SamplingRun, utc_now_iso
from .ranking_lab import absolute_rank_summary_for_records, recommendation_share_for_records


DEFAULT_PROJECT_NAME = "GEO Project"


def build_report_dataset(
    *,
    project: Mapping[str, Any] | None = None,
    brand: Brand | Mapping[str, Any] | None = None,
    sampling_records: Iterable[tuple[SamplingRun, list[RawAnswer]]] | None = None,
    competitors: Iterable[Competitor | Mapping[str, Any] | str] | None = None,
    metrics: Mapping[str, Any] | None = None,
    diagnoses: Iterable[Any] | None = None,
    actions: Iterable[Any] | None = None,
    experiments: Iterable[Any] | Mapping[str, Any] | None = None,
    citations: Iterable[Any] | None = None,
    source_snapshots: Iterable[Any] | None = None,
    claims: Iterable[Any] | None = None,
    claim_source_matches: Iterable[Any] | None = None,
    evidence_bundles: Iterable[Any] | None = None,
    content_tasks: Iterable[Any] | None = None,
    surface_assets: Iterable[Any] | None = None,
    governance: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Normalize in-memory GEO objects into a stable reporting dataset."""

    normalized_project = {
        "name": DEFAULT_PROJECT_NAME,
        "generated_at": utc_now_iso(),
    }
    normalized_project.update(dict(project or {}))

    brand_data = _normalize_brand(brand)
    competitor_data = [_normalize_competitor(item) for item in (competitors or [])]
    records = list(sampling_records or [])
    run_rows = [_run_to_dict(run, answers) for run, answers in records]

    metric_data = dict(metrics or {})
    if records and brand_data.get("name"):
        brand_model = Brand(name=str(brand_data["name"]), aliases=tuple(brand_data.get("aliases", ())))
        competitor_models = [
            Competitor(name=str(item["name"]), aliases=tuple(item.get("aliases", ())))
            for item in competitor_data
            if item.get("name")
        ]
        try:
            metric_data.setdefault(
                "recommendation_share",
                recommendation_share_for_records(records, brand_model, competitor_models),
            )
            metric_data.setdefault(
                "absolute_rank",
                absolute_rank_summary_for_records(records, brand_model, competitor_models),
            )
        except ValueError as exc:
            metric_data.setdefault("metric_warning", str(exc))

    metric_data.setdefault("sample_count", sum(len(answers) for _, answers in records))
    metric_data.setdefault("run_count", len(records))

    return {
        "schema_version": "geo.report.v1",
        "project": normalized_project,
        "brand": brand_data,
        "competitors": competitor_data,
        "metrics": _to_plain(metric_data),
        "sampling_runs": run_rows,
        "diagnoses": [_to_plain(item) for item in (diagnoses or [])],
        "actions": [_to_plain(item) for item in (actions or [])],
        "experiments": _normalize_experiments(experiments),
        "citations": [_to_plain(item) for item in (citations or [])],
        "source_snapshots": [_to_plain(item) for item in (source_snapshots or [])],
        "claims": [_to_plain(item) for item in (claims or [])],
        "claim_source_matches": [_to_plain(item) for item in (claim_source_matches or [])],
        "evidence_bundles": [_to_plain(item) for item in (evidence_bundles or [])],
        "content_tasks": [_to_plain(item) for item in (content_tasks or [])],
        "surface_assets": [_to_plain(item) for item in (surface_assets or [])],
        "governance": dict(governance or {}),
    }


def load_project_data(path: str | Path) -> dict[str, Any]:
    """Read a report dataset from JSON, SQLite storage, or a directory of records."""

    source = Path(path)
    if source.is_dir():
        return _load_directory(source)
    if source.suffix.lower() in {".db", ".sqlite", ".sqlite3"}:
        return load_sqlite_project(source)
    payload = json.loads(source.read_text(encoding="utf-8"))
    if payload.get("schema_version") == "geo.report.v1":
        return payload
    return _dataset_from_payload(payload)


def load_sqlite_project(path: str | Path) -> dict[str, Any]:
    """Load GEO SQLite storage.

    The release CLI writes the full geo_core schema. The older lightweight
    CLI format is still accepted so existing local demo DBs can be read.
    """

    db_path = Path(path)
    if not db_path.exists():
        raise FileNotFoundError(f"GEO SQLite database does not exist: {db_path}")
    with closing(sqlite3.connect(db_path)) as conn:
        conn.row_factory = sqlite3.Row
        if _has_table(conn, "projects") and _has_table(conn, "schema_meta"):
            return _load_core_sqlite_project(conn, db_path)

        if not (_has_table(conn, "project_meta") and _has_table(conn, "sampling_runs")):
            raise ValueError(f"not a recognized GEO SQLite database: {db_path}")
        meta = {
            row[0]: json.loads(row[1])
            for row in conn.execute("select key, value from project_meta order by key")
        }
        run_payloads = [
            json.loads(row[0])
            for row in conn.execute("select payload from sampling_runs order by created_at, run_id")
        ]

    records = [_record_from_payload(payload) for payload in run_payloads]
    brand = meta.get("brand", {})
    competitors = meta.get("competitors", [])
    project = {
        "name": meta.get("project_name", DEFAULT_PROJECT_NAME),
        "generated_at": utc_now_iso(),
        "storage": str(db_path),
    }
    return build_report_dataset(
        project=project,
        brand=brand,
        competitors=competitors,
        sampling_records=records,
        governance=meta.get("governance", {}),
    )


def _load_core_sqlite_project(conn: sqlite3.Connection, db_path: Path) -> dict[str, Any]:
    from .project_workflow import project_snapshot

    project_id = _active_project_id(conn)
    if project_id and not _project_exists(conn, project_id):
        project_id = None
    project_id = project_id or _latest_project_id(conn)
    if project_id is None:
        return build_report_dataset(
            project={"name": DEFAULT_PROJECT_NAME, "generated_at": utc_now_iso(), "storage": str(db_path)}
        )

    snapshot = project_snapshot(conn, project_id=project_id)
    project_row = dict(snapshot["project"])
    answers_by_run: dict[str, list[RawAnswer]] = {}
    for answer in snapshot["raw_answers"]:
        answers_by_run.setdefault(answer.run_id, []).append(answer)

    records = [(run, answers_by_run.get(run.run_id, [])) for run in snapshot["sampling_runs"]]
    metrics = _core_metric_rows(snapshot["metrics"])
    project = {
        "name": project_row.get("name", DEFAULT_PROJECT_NAME),
        "project_id": project_id,
        "generated_at": utc_now_iso(),
        "storage": str(db_path),
        "created_at": project_row.get("created_at"),
    }
    return build_report_dataset(
        project=project,
        brand=project_row.get("brand"),
        competitors=_competitors_from_rankings(snapshot["rankings"]),
        sampling_records=records,
        metrics=metrics,
        diagnoses=snapshot["diagnoses"],
        actions=snapshot["actions"],
        experiments=snapshot["experiments"],
        citations=snapshot["citations"],
        source_snapshots=snapshot["source_snapshots"],
        claims=snapshot["claims"],
        claim_source_matches=snapshot["claim_source_matches"],
        evidence_bundles=snapshot["evidence_bundles"],
        content_tasks=snapshot["content_tasks"],
        surface_assets=snapshot["surface_assets"],
        governance={"storage_schema": "geo_core.sqlite.v1"},
    )


def generate_json_export(dataset: Mapping[str, Any]) -> str:
    """Return a deterministic JSON export string."""

    return json.dumps(_to_plain(dict(dataset)), ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def write_json_export(dataset: Mapping[str, Any], path: str | Path) -> Path:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(generate_json_export(dataset), encoding="utf-8")
    return target


def generate_markdown_report(dataset: Mapping[str, Any]) -> str:
    """Render a human-readable Markdown report from a normalized dataset."""

    project = dict(dataset.get("project", {}))
    brand = dict(dataset.get("brand", {}))
    metrics = dict(dataset.get("metrics", {}))
    runs = list(dataset.get("sampling_runs", []))
    diagnoses = list(dataset.get("diagnoses", []))
    actions = list(dataset.get("actions", []))
    experiments = list(dataset.get("experiments", []))
    citations = list(dataset.get("citations", []))
    source_snapshots = list(dataset.get("source_snapshots", []))
    claims = list(dataset.get("claims", []))
    claim_source_matches = list(dataset.get("claim_source_matches", []))
    evidence_bundles = list(dataset.get("evidence_bundles", []))
    content_tasks = list(dataset.get("content_tasks", []))
    surface_assets = list(dataset.get("surface_assets", []))

    title = project.get("name") or DEFAULT_PROJECT_NAME
    brand_name = brand.get("name") or "Unknown brand"
    lines = [
        f"# {title} GEO Report",
        "",
        f"- Brand: {brand_name}",
        f"- Generated at: {project.get('generated_at', 'unknown')}",
        f"- Sampling runs: {_format_number(metrics.get('run_count', len(runs)))}",
        f"- Samples: {_format_number(metrics.get('sample_count', _answer_count(runs)))}",
        "",
        "## Executive Summary",
        "",
        _executive_summary(brand_name, metrics, diagnoses, actions),
        "",
        "## Core Metrics",
        "",
        "| Metric | Value |",
        "|---|---:|",
    ]
    for metric_name, value in _metric_rows(metrics):
        lines.append(f"| {metric_name} | {value} |")

    lines.extend(["", "## Sampling Coverage", "", "| Provider | Query | Mode | Region | Answers |", "|---|---|---|---|---:|"])
    if runs:
        for run in runs:
            lines.append(
                "| {provider} | {query} | {mode} | {region} | {answers} |".format(
                    provider=_escape_table(str(run.get("provider", ""))),
                    query=_escape_table(str(run.get("query", ""))),
                    mode=_escape_table(str(run.get("sampling_mode", ""))),
                    region=_escape_table(str(run.get("region", ""))),
                    answers=len(run.get("answers", [])),
                )
            )
    else:
        lines.append("| No samples | - | - | - | 0 |")

    lines.extend(["", "## Evidence Summary", ""])
    lines.extend(_bullets(evidence_bundles, _evidence_line, "No evidence bundles recorded."))

    lines.extend(["", "## Citations And Sources", ""])
    lines.extend(_bullets(citations, _citation_line, "No citations recorded."))

    lines.extend(["", "## Claim Source Audit Chain", ""])
    lines.extend(
        _audit_chain_lines(
            claims=claims,
            matches=claim_source_matches,
            sources=source_snapshots,
            citations=citations,
        )
    )

    lines.extend(["", "## Diagnoses", ""])
    lines.extend(_bullets(diagnoses, _diagnosis_line, "No deterministic diagnoses recorded."))

    lines.extend(["", "## Recommended Actions", ""])
    lines.extend(_bullets(actions, _action_line, "No action candidates recorded."))

    lines.extend(["", "## Experiment Memory", ""])
    lines.extend(_bullets(experiments, _experiment_line, "No experiment results recorded yet."))

    lines.extend(["", "## Content Tasks", ""])
    lines.extend(_bullets(content_tasks, _content_task_line, "No evidence-backed content tasks recorded."))

    lines.extend(["", "## AI Native Surface", ""])
    lines.extend(_bullets(surface_assets, _surface_asset_line, "No AI-native surface assets recorded."))

    warning = metrics.get("metric_warning")
    if warning:
        lines.extend(["", "## Metric Warning", "", str(warning)])

    lines.append("")
    return "\n".join(lines)


def write_markdown_report(dataset: Mapping[str, Any], path: str | Path) -> Path:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(generate_markdown_report(dataset), encoding="utf-8")
    return target


def persist_report_export(db_path: str | Path, dataset: Mapping[str, Any]) -> None:
    """Store the latest JSON export in CLI SQLite storage."""

    with closing(sqlite3.connect(db_path)) as conn:
        with conn:
            conn.execute(
                "create table if not exists report_exports("
                "id text primary key, created_at text not null, payload text not null)"
            )
            conn.execute(
                "insert or replace into report_exports(id, created_at, payload) values(?, ?, ?)",
                ("latest", utc_now_iso(), generate_json_export(dataset)),
            )


def _load_directory(source: Path) -> dict[str, Any]:
    for name in ("geo-report.json", "report.json", "geo_project.json", "project.json"):
        candidate = source / name
        if candidate.exists():
            return load_project_data(candidate)

    records: list[tuple[SamplingRun, list[RawAnswer]]] = []
    for candidate in sorted(source.rglob("*.json")):
        try:
            payload = json.loads(candidate.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            continue
        if "run" in payload and "answers" in payload:
            records.append(_record_from_payload(payload))
    return build_report_dataset(project={"name": source.name}, sampling_records=records)


def _dataset_from_payload(payload: Mapping[str, Any]) -> dict[str, Any]:
    if "run" in payload and "answers" in payload:
        return build_report_dataset(sampling_records=[_record_from_payload(payload)])
    records = [_record_from_payload(item) for item in payload.get("sampling_records", [])]
    return build_report_dataset(
        project=payload.get("project"),
        brand=payload.get("brand"),
        competitors=payload.get("competitors", []),
        sampling_records=records,
        metrics=payload.get("metrics"),
        diagnoses=payload.get("diagnoses", []),
        actions=payload.get("actions", []),
        experiments=payload.get("experiments", []),
        citations=payload.get("citations", []),
        source_snapshots=payload.get("source_snapshots", []),
        claims=payload.get("claims", []),
        claim_source_matches=payload.get("claim_source_matches", []),
        evidence_bundles=payload.get("evidence_bundles", []),
        content_tasks=payload.get("content_tasks", []),
        surface_assets=payload.get("surface_assets", []),
        governance=payload.get("governance"),
    )


def _record_from_payload(payload: Mapping[str, Any]) -> tuple[SamplingRun, list[RawAnswer]]:
    if "run" in payload and "answers" in payload:
        run_data = payload["run"]
        query = run_data["query"]
        provider = run_data["provider"]
        from .models import Provider, Query

        run = SamplingRun(
            query=Query(
                text=query["text"],
                query_id=query.get("query_id", "query_imported"),
                category=query.get("category", "general"),
                weight=float(query.get("weight", 1.0)),
            ),
            provider=Provider(
                name=provider["name"],
                provider_id=provider.get("provider_id", "provider_imported"),
                platform_weight=float(provider.get("platform_weight", 1.0)),
            ),
            sampling_mode=run_data.get("sampling_mode", "manual"),
            region=run_data.get("region", "unknown"),
            account_state=run_data.get("account_state", "unknown"),
            model_version=run_data.get("model_version", "unknown"),
            run_id=run_data.get("run_id", "run_imported"),
            sampled_at=run_data.get("sampled_at", utc_now_iso()),
            metadata=dict(run_data.get("metadata", {})),
        )
        answers = [
            RawAnswer(
                run_id=answer.get("run_id", run.run_id),
                text=answer.get("text", ""),
                answer_id=answer.get("answer_id", f"answer_imported_{index}"),
                captured_at=answer.get("captured_at", run.sampled_at),
                native_citations=list(answer.get("native_citations", [])),
                metadata=dict(answer.get("metadata", {})),
            )
            for index, answer in enumerate(payload.get("answers", []), start=1)
        ]
        return run, answers
    raise ValueError("unsupported sampling record payload")


def _has_table(conn: sqlite3.Connection, table_name: str) -> bool:
    row = conn.execute(
        "select 1 from sqlite_master where type = 'table' and name = ?",
        (table_name,),
    ).fetchone()
    return row is not None


def _active_project_id(conn: sqlite3.Connection) -> str | None:
    if not _has_table(conn, "geo_cli_meta"):
        return None
    row = conn.execute("select value from geo_cli_meta where key = ?", ("active_project_id",)).fetchone()
    return str(row[0]) if row else None


def _project_exists(conn: sqlite3.Connection, project_id: str) -> bool:
    row = conn.execute("select 1 from projects where project_id = ?", (project_id,)).fetchone()
    return row is not None


def _latest_project_id(conn: sqlite3.Connection) -> str | None:
    row = conn.execute("select project_id from projects order by created_at desc, project_id desc limit 1").fetchone()
    return str(row[0]) if row else None


def _core_metric_rows(rows: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    metrics: dict[str, Any] = {"by_mode": {}}
    for row in rows:
        metric_id = str(row["metric_id"])
        sampling_mode = str(row["sampling_mode"])
        value = row["value"]
        metrics["by_mode"].setdefault(sampling_mode, {})[metric_id] = value
        metrics.setdefault(metric_id, value)
    return metrics


def _competitors_from_rankings(rankings: Iterable[Any]) -> list[str]:
    names: list[str] = []
    seen: set[str] = set()
    for item in rankings:
        if getattr(item, "is_competitor", False) and getattr(item, "entity_name", None):
            name = str(item.entity_name)
            if name not in seen:
                names.append(name)
                seen.add(name)
    return names

def _normalize_brand(brand: Brand | Mapping[str, Any] | None) -> dict[str, Any]:
    if brand is None:
        return {}
    if isinstance(brand, Brand):
        return {"name": brand.name, "brand_id": brand.brand_id, "aliases": list(brand.aliases)}
    data = dict(brand)
    if "name" not in data:
        data["name"] = data.get("name_cn") or data.get("name_en") or data.get("brand_name", "")
    aliases = data.get("aliases", [])
    if isinstance(aliases, str):
        aliases = [aliases]
    data["aliases"] = list(aliases)
    return data


def _normalize_competitor(item: Competitor | Mapping[str, Any] | str) -> dict[str, Any]:
    if isinstance(item, Competitor):
        return {"name": item.name, "aliases": list(item.aliases)}
    if isinstance(item, str):
        return {"name": item, "aliases": []}
    data = dict(item)
    aliases = data.get("aliases", [])
    if isinstance(aliases, str):
        aliases = [aliases]
    return {"name": data.get("name", ""), "aliases": list(aliases), **{k: v for k, v in data.items() if k != "aliases"}}


def _normalize_experiments(experiments: Iterable[Any] | Mapping[str, Any] | None) -> list[Any]:
    if experiments is None:
        return []
    if isinstance(experiments, Mapping):
        return [_to_plain(item) for item in experiments.values()]
    return [_to_plain(item) for item in experiments]


def _run_to_dict(run: SamplingRun, answers: list[RawAnswer]) -> dict[str, Any]:
    return {
        "run_id": run.run_id,
        "query": run.query.text,
        "query_id": run.query.query_id,
        "query_category": run.query.category,
        "query_weight": run.query.weight,
        "provider": run.provider.name,
        "provider_id": run.provider.provider_id,
        "sampling_mode": run.sampling_mode,
        "region": run.region,
        "account_state": run.account_state,
        "model_version": run.model_version,
        "sampled_at": run.sampled_at,
        "metadata": _to_plain(run.metadata),
        "answers": [_to_plain(answer) for answer in answers],
    }


def _to_plain(value: Any) -> Any:
    if isinstance(value, Enum):
        return value.value
    if is_dataclass(value):
        return {field.name: _to_plain(getattr(value, field.name)) for field in fields(value)}
    if isinstance(value, Mapping):
        return {str(key): _to_plain(item) for key, item in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [_to_plain(item) for item in value]
    return value


def _metric_rows(metrics: Mapping[str, Any]) -> list[tuple[str, str]]:
    rows: list[tuple[str, str]] = []
    if "recommendation_share" in metrics:
        rows.append(("Recommendation share", _format_percent(metrics["recommendation_share"])))
    rank = metrics.get("absolute_rank")
    if isinstance(rank, Mapping):
        rows.extend(
            [
                ("Top 1 mentions", _format_number(rank.get("top1"))),
                ("Top 3 mentions", _format_number(rank.get("top3"))),
                ("Top 5 mentions", _format_number(rank.get("top5"))),
                ("Average rank", _format_number(rank.get("average_rank"))),
                ("Median rank", _format_number(rank.get("median_rank"))),
                ("Missing rate", _format_percent(rank.get("missing_rate"))),
            ]
        )
    for key in ("narrative_quality", "citation_score", "action_priority"):
        if key in metrics:
            rows.append((key.replace("_", " ").title(), _format_number(metrics[key])))
    lift = metrics.get("lift")
    if isinstance(lift, Mapping):
        rows.append(("Lift", _format_number(lift.get("lift"))))
        rows.append(("Attribution Level", str(lift.get("attribution_level", "unknown"))))
    rows.append(("Run count", _format_number(metrics.get("run_count", 0))))
    rows.append(("Sample count", _format_number(metrics.get("sample_count", 0))))
    return rows


def _executive_summary(brand_name: str, metrics: Mapping[str, Any], diagnoses: list[Any], actions: list[Any]) -> str:
    share = metrics.get("recommendation_share")
    rank = metrics.get("absolute_rank")
    parts = [f"{brand_name} has {metrics.get('sample_count', 0)} offline AI answer samples in this export."]
    if share is not None:
        parts.append(f"Current recommendation share is {_format_percent(share)}.")
    if isinstance(rank, Mapping) and rank.get("average_rank") is not None:
        parts.append(f"Average positive recommendation rank is {_format_number(rank.get('average_rank'))}.")
    if diagnoses:
        parts.append(f"{len(diagnoses)} diagnosis item(s) require review.")
    if actions:
        parts.append(f"{len(actions)} prioritized action candidate(s) are ready for retest planning.")
    return " ".join(parts)


def _bullets(items: list[Any], renderer, empty: str) -> list[str]:
    if not items:
        return [empty]
    return [f"- {renderer(dict(item) if isinstance(item, Mapping) else item)}" for item in items]


def _diagnosis_line(item: Any) -> str:
    data = dict(item)
    confidence = _format_percent(data.get("confidence"))
    return f"{data.get('failure_type', 'diagnosis')}: {data.get('message', '')} ({confidence})"


def _evidence_line(item: Any) -> str:
    data = dict(item)
    metadata = data.get("metadata") if isinstance(data.get("metadata"), Mapping) else {}
    source_map = metadata.get("source_map", {}) if isinstance(metadata, Mapping) else {}
    source_bits = []
    if source_map:
        source_bits.append(f"owned={len(source_map.get('owned_sources', []))}")
        source_bits.append(f"third_party={len(source_map.get('third_party_sources', []))}")
        source_bits.append(f"competitor={len(source_map.get('competitor_sources', []))}")
    suffix = f"; {' '.join(source_bits)}" if source_bits else ""
    return (
        f"{data.get('evidence_id', 'evidence')}: types={','.join(data.get('evidence_types', []))}; "
        f"confidence={_format_percent(data.get('confidence'))}; attribution={data.get('attribution_level', 'unknown')}{suffix}"
    )


def _citation_line(item: Any) -> str:
    data = dict(item)
    url = data.get("url") or "implicit source"
    return (
        f"{url} owner={data.get('source_owner', 'unknown')} "
        f"certainty={data.get('certainty', 'unknown')} attribution={data.get('attribution_level', 'unknown')}"
    )


def _audit_chain_lines(*, claims: list[Any], matches: list[Any], sources: list[Any], citations: list[Any]) -> list[str]:
    if not claims and not matches and not sources:
        return ["No claim-source audit chain recorded."]

    source_by_id = {
        str(source.get("source_id")): source
        for source in (dict(item) for item in sources if isinstance(item, Mapping))
        if source.get("source_id")
    }
    source_by_id.update(
        {
            str(citation.get("citation_id")): {
                "url": citation.get("url") or "implicit source",
                "title": citation.get("title", ""),
            }
            for citation in (dict(item) for item in citations if isinstance(item, Mapping))
            if citation.get("citation_id")
        }
    )
    matches_by_claim: dict[str, list[dict[str, Any]]] = {}
    for item in matches:
        if not isinstance(item, Mapping):
            continue
        data = dict(item)
        claim_id = str(data.get("claim_id", ""))
        matches_by_claim.setdefault(claim_id, []).append(data)

    lines: list[str] = [
        f"- Claims: {len(claims)}; source snapshots: {len(sources)}; claim-source matches: {len(matches)}"
    ]
    for item in claims[:20]:
        if not isinstance(item, Mapping):
            continue
        claim = dict(item)
        claim_id = str(claim.get("claim_id", "claim"))
        linked = matches_by_claim.get(claim_id, [])
        claim_text = _compact_text(str(claim.get("text", "")), 120)
        if not linked:
            lines.append(f"- {claim_id}: {claim_text}; no linked source match")
            continue
        for match in linked[:5]:
            source = source_by_id.get(str(match.get("source_id")), {})
            source_label = source.get("url") or match.get("source_id") or "unknown source"
            overlap = ",".join(match.get("overlap_terms", [])[:6]) if isinstance(match.get("overlap_terms"), list) else ""
            overlap_suffix = f"; overlap={overlap}" if overlap else ""
            lines.append(
                f"- {claim_id}: {claim_text}; source={source_label}; "
                f"confidence={_format_percent(match.get('confidence'))}; "
                f"certainty={match.get('certainty', 'unknown')}{overlap_suffix}"
            )
    if len(claims) > 20:
        lines.append(f"- {len(claims) - 20} additional claim(s) omitted from Markdown; present in JSON export.")
    return lines


def _action_line(item: Any) -> str:
    data = dict(item)
    action_id = data.get("action_id") or data.get("action_type") or "action"
    return f"{action_id} -> {data.get('target_metric', 'metric')} via {data.get('expected_mechanism', 'mechanism not recorded')}"


def _experiment_line(item: Any) -> str:
    data = dict(item)
    lift = data.get("lift")
    if lift is None and isinstance(data.get("retest"), Mapping):
        retest = data["retest"]
        lift = float(retest.get("retest_value", 0)) - float(retest.get("baseline_value", 0)) - float(
            retest.get("holdout_delta", 0)
        )
    return f"{data.get('experiment_id', 'experiment')}: lift {_format_number(lift)}; attribution {data.get('attribution_level', 'unknown')}"


def _content_task_line(item: Any) -> str:
    data = dict(item)
    return (
        f"{data.get('title', data.get('task_id', 'content task'))}: "
        f"readiness={_format_percent(data.get('citation_readiness_score'))}; "
        f"risk={_format_percent(data.get('review_risk'))}"
    )


def _surface_asset_line(item: Any) -> str:
    data = dict(item)
    return f"{data.get('path', 'asset')} ({data.get('media_type', 'unknown')}); crawlable={data.get('crawlable', False)}"


def _answer_count(runs: list[Any]) -> int:
    return sum(len(run.get("answers", [])) for run in runs if isinstance(run, Mapping))


def _format_percent(value: Any) -> str:
    if value is None:
        return "-"
    try:
        return f"{float(value) * 100:.1f}%"
    except (TypeError, ValueError):
        return str(value)


def _format_number(value: Any) -> str:
    if value is None:
        return "-"
    try:
        number = float(value)
    except (TypeError, ValueError):
        return str(value)
    if number.is_integer():
        return str(int(number))
    return f"{number:.2f}"


def _escape_table(value: str) -> str:
    return value.replace("|", "\\|").replace("\n", " ")


def _compact_text(value: str, limit: int) -> str:
    text = " ".join(value.split())
    if len(text) <= limit:
        return text
    return text[: max(0, limit - 3)].rstrip() + "..."
