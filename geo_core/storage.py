"""SQLite persistence for offline GEO projects and evidence."""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from .ai_native_surface import SurfaceAsset
from .content_task_system import ContentTask
from .models import (
    ActionCandidate,
    AttributionLevel,
    BaselineSnapshot,
    Brand,
    Citation,
    Claim,
    ClaimSourceMatch,
    Diagnosis,
    EvidenceBundle,
    EvidenceSpan,
    ExperimentRecord,
    Provider,
    Query,
    RankingItem,
    RawAnswer,
    RetestResult,
    SamplingRun,
    SourceSnapshot,
    new_id,
    utc_now_iso,
)


SCHEMA_VERSION = 1
_ATOMIC_CONNECTIONS: set[int] = set()


@contextmanager
def atomic(conn: sqlite3.Connection) -> Iterator[None]:
    """Run storage writes as one rollback-safe unit."""

    key = id(conn)
    already_managed = key in _ATOMIC_CONNECTIONS
    outer = already_managed or conn.in_transaction
    if not already_managed:
        _ATOMIC_CONNECTIONS.add(key)
    if not outer:
        conn.execute("BEGIN")
    try:
        yield
    except Exception:
        if not outer:
            conn.rollback()
        raise
    else:
        if not outer:
            conn.commit()
    finally:
        if not already_managed:
            _ATOMIC_CONNECTIONS.discard(key)


def init_db(database: str | Path | sqlite3.Connection) -> sqlite3.Connection:
    """Create or migrate the SQLite schema and return a ready connection."""

    conn = _connection(database)
    _migrate_legacy_sampling_runs(conn)
    conn.executescript(
        """
        PRAGMA foreign_keys = ON;

        CREATE TABLE IF NOT EXISTS schema_meta (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS brands (
            brand_id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            aliases_json TEXT NOT NULL DEFAULT '[]',
            created_at TEXT NOT NULL,
            metadata_json TEXT NOT NULL DEFAULT '{}'
        );

        CREATE TABLE IF NOT EXISTS projects (
            project_id TEXT PRIMARY KEY,
            brand_id TEXT NOT NULL,
            name TEXT NOT NULL,
            created_at TEXT NOT NULL,
            metadata_json TEXT NOT NULL DEFAULT '{}',
            FOREIGN KEY (brand_id) REFERENCES brands(brand_id)
        );

        CREATE TABLE IF NOT EXISTS queries (
            query_id TEXT PRIMARY KEY,
            project_id TEXT,
            text TEXT NOT NULL,
            category TEXT NOT NULL,
            weight REAL NOT NULL,
            created_at TEXT NOT NULL,
            metadata_json TEXT NOT NULL DEFAULT '{}',
            FOREIGN KEY (project_id) REFERENCES projects(project_id)
        );

        CREATE TABLE IF NOT EXISTS sampling_runs (
            run_id TEXT PRIMARY KEY,
            project_id TEXT,
            query_id TEXT NOT NULL,
            query_text TEXT NOT NULL,
            query_category TEXT NOT NULL,
            query_weight REAL NOT NULL,
            provider_id TEXT NOT NULL,
            provider_name TEXT NOT NULL,
            provider_weight REAL NOT NULL,
            sampling_mode TEXT NOT NULL,
            region TEXT NOT NULL,
            account_state TEXT NOT NULL,
            model_version TEXT NOT NULL,
            sampled_at TEXT NOT NULL,
            metadata_json TEXT NOT NULL DEFAULT '{}',
            FOREIGN KEY (project_id) REFERENCES projects(project_id),
            FOREIGN KEY (query_id) REFERENCES queries(query_id)
        );

        CREATE TABLE IF NOT EXISTS raw_answers (
            answer_id TEXT PRIMARY KEY,
            run_id TEXT NOT NULL,
            text TEXT NOT NULL,
            captured_at TEXT NOT NULL,
            native_citations_json TEXT NOT NULL DEFAULT '[]',
            metadata_json TEXT NOT NULL DEFAULT '{}',
            FOREIGN KEY (run_id) REFERENCES sampling_runs(run_id)
        );

        CREATE TABLE IF NOT EXISTS rankings (
            ranking_id TEXT PRIMARY KEY,
            project_id TEXT,
            run_id TEXT NOT NULL,
            answer_id TEXT NOT NULL,
            entity_name TEXT NOT NULL,
            position INTEGER,
            is_target_brand INTEGER NOT NULL,
            is_competitor INTEGER NOT NULL,
            mention_type TEXT NOT NULL,
            sentiment TEXT NOT NULL,
            confidence REAL NOT NULL,
            evidence_json TEXT,
            created_at TEXT NOT NULL,
            metadata_json TEXT NOT NULL DEFAULT '{}',
            FOREIGN KEY (project_id) REFERENCES projects(project_id),
            FOREIGN KEY (run_id) REFERENCES sampling_runs(run_id),
            FOREIGN KEY (answer_id) REFERENCES raw_answers(answer_id)
        );

        CREATE TABLE IF NOT EXISTS citations (
            citation_id TEXT PRIMARY KEY,
            project_id TEXT,
            run_id TEXT,
            answer_id TEXT,
            url TEXT,
            title TEXT NOT NULL,
            explicit INTEGER NOT NULL,
            source_quality REAL NOT NULL,
            source_owner TEXT NOT NULL,
            attribution_level TEXT NOT NULL,
            certainty TEXT NOT NULL,
            evidence_json TEXT,
            source_snapshot_json TEXT,
            created_at TEXT NOT NULL,
            metadata_json TEXT NOT NULL DEFAULT '{}',
            FOREIGN KEY (project_id) REFERENCES projects(project_id),
            FOREIGN KEY (run_id) REFERENCES sampling_runs(run_id),
            FOREIGN KEY (answer_id) REFERENCES raw_answers(answer_id)
        );

        CREATE TABLE IF NOT EXISTS source_snapshots (
            source_id TEXT PRIMARY KEY,
            project_id TEXT,
            run_id TEXT,
            answer_id TEXT,
            url TEXT NOT NULL,
            title TEXT NOT NULL,
            text TEXT NOT NULL,
            source_kind TEXT NOT NULL,
            owner TEXT NOT NULL,
            created_at TEXT NOT NULL,
            metadata_json TEXT NOT NULL DEFAULT '{}',
            FOREIGN KEY (project_id) REFERENCES projects(project_id),
            FOREIGN KEY (run_id) REFERENCES sampling_runs(run_id),
            FOREIGN KEY (answer_id) REFERENCES raw_answers(answer_id)
        );

        CREATE TABLE IF NOT EXISTS claims (
            claim_id TEXT PRIMARY KEY,
            project_id TEXT,
            run_id TEXT,
            answer_id TEXT,
            text TEXT NOT NULL,
            evidence_json TEXT NOT NULL,
            created_at TEXT NOT NULL,
            metadata_json TEXT NOT NULL DEFAULT '{}',
            FOREIGN KEY (project_id) REFERENCES projects(project_id),
            FOREIGN KEY (run_id) REFERENCES sampling_runs(run_id),
            FOREIGN KEY (answer_id) REFERENCES raw_answers(answer_id)
        );

        CREATE TABLE IF NOT EXISTS claim_source_matches (
            match_id TEXT PRIMARY KEY,
            project_id TEXT,
            run_id TEXT,
            answer_id TEXT,
            claim_id TEXT NOT NULL,
            source_id TEXT NOT NULL,
            confidence REAL NOT NULL,
            inferred INTEGER NOT NULL,
            overlap_terms_json TEXT NOT NULL DEFAULT '[]',
            evidence_json TEXT,
            attribution_level TEXT NOT NULL,
            certainty TEXT NOT NULL,
            created_at TEXT NOT NULL,
            metadata_json TEXT NOT NULL DEFAULT '{}',
            FOREIGN KEY (project_id) REFERENCES projects(project_id),
            FOREIGN KEY (run_id) REFERENCES sampling_runs(run_id),
            FOREIGN KEY (answer_id) REFERENCES raw_answers(answer_id),
            FOREIGN KEY (claim_id) REFERENCES claims(claim_id)
        );

        CREATE TABLE IF NOT EXISTS evidence_bundles (
            evidence_id TEXT PRIMARY KEY,
            project_id TEXT,
            evidence_types_json TEXT NOT NULL,
            source_ids_json TEXT NOT NULL,
            spans_json TEXT NOT NULL,
            confidence REAL NOT NULL,
            generated_by TEXT NOT NULL,
            attribution_level TEXT NOT NULL,
            created_at TEXT NOT NULL,
            metadata_json TEXT NOT NULL DEFAULT '{}',
            FOREIGN KEY (project_id) REFERENCES projects(project_id)
        );

        CREATE TABLE IF NOT EXISTS diagnoses (
            diagnosis_id TEXT PRIMARY KEY,
            project_id TEXT,
            failure_type TEXT NOT NULL,
            message TEXT NOT NULL,
            confidence REAL NOT NULL,
            deterministic INTEGER NOT NULL,
            suggested_action_types_json TEXT NOT NULL DEFAULT '[]',
            evidence_id TEXT,
            evidence_json TEXT,
            created_at TEXT NOT NULL,
            metadata_json TEXT NOT NULL DEFAULT '{}',
            FOREIGN KEY (project_id) REFERENCES projects(project_id),
            FOREIGN KEY (evidence_id) REFERENCES evidence_bundles(evidence_id)
        );

        CREATE TABLE IF NOT EXISTS actions (
            action_id TEXT PRIMARY KEY,
            project_id TEXT,
            action_type TEXT NOT NULL,
            target_metric TEXT NOT NULL,
            failure_type TEXT NOT NULL,
            expected_mechanism TEXT NOT NULL,
            evidence_id TEXT,
            evidence_json TEXT NOT NULL,
            retest_after_days INTEGER NOT NULL,
            p_effect REAL NOT NULL,
            expected_lift REAL NOT NULL,
            query_brand_value REAL NOT NULL,
            evidence_confidence REAL NOT NULL,
            cost REAL NOT NULL,
            risk REAL NOT NULL,
            time_delay REAL NOT NULL,
            effectiveness_status TEXT NOT NULL,
            created_at TEXT NOT NULL,
            metadata_json TEXT NOT NULL DEFAULT '{}',
            FOREIGN KEY (project_id) REFERENCES projects(project_id),
            FOREIGN KEY (evidence_id) REFERENCES evidence_bundles(evidence_id)
        );

        CREATE TABLE IF NOT EXISTS experiments (
            experiment_id TEXT PRIMARY KEY,
            project_id TEXT,
            metric_id TEXT NOT NULL,
            baseline_value REAL NOT NULL,
            sampling_run_id TEXT NOT NULL,
            captured_at TEXT NOT NULL,
            action_ids_json TEXT NOT NULL DEFAULT '[]',
            retest_metric_id TEXT,
            retest_baseline_value REAL,
            retest_value REAL,
            holdout_delta REAL NOT NULL DEFAULT 0,
            attribution_level TEXT NOT NULL,
            evidence_id TEXT,
            evidence_json TEXT,
            created_at TEXT NOT NULL,
            metadata_json TEXT NOT NULL DEFAULT '{}',
            FOREIGN KEY (project_id) REFERENCES projects(project_id),
            FOREIGN KEY (evidence_id) REFERENCES evidence_bundles(evidence_id)
        );

        CREATE TABLE IF NOT EXISTS project_metrics (
            metric_row_id TEXT PRIMARY KEY,
            project_id TEXT NOT NULL,
            metric_id TEXT NOT NULL,
            sampling_mode TEXT NOT NULL,
            value_json TEXT NOT NULL,
            source_run_ids_json TEXT NOT NULL DEFAULT '[]',
            evidence_id TEXT,
            computed_at TEXT NOT NULL,
            metadata_json TEXT NOT NULL DEFAULT '{}',
            FOREIGN KEY (project_id) REFERENCES projects(project_id),
            FOREIGN KEY (evidence_id) REFERENCES evidence_bundles(evidence_id)
        );

        CREATE TABLE IF NOT EXISTS content_tasks (
            task_id TEXT PRIMARY KEY,
            project_id TEXT,
            title TEXT NOT NULL,
            source_gap TEXT NOT NULL,
            target_query TEXT NOT NULL,
            required_human_input_json TEXT NOT NULL DEFAULT '[]',
            citation_readiness_score REAL NOT NULL,
            review_risk REAL NOT NULL,
            created_at TEXT NOT NULL,
            metadata_json TEXT NOT NULL DEFAULT '{}',
            FOREIGN KEY (project_id) REFERENCES projects(project_id)
        );

        CREATE TABLE IF NOT EXISTS surface_assets (
            asset_id TEXT PRIMARY KEY,
            project_id TEXT,
            path TEXT NOT NULL,
            media_type TEXT NOT NULL,
            content TEXT NOT NULL,
            crawlable INTEGER NOT NULL,
            created_at TEXT NOT NULL,
            metadata_json TEXT NOT NULL DEFAULT '{}',
            FOREIGN KEY (project_id) REFERENCES projects(project_id)
        );

        CREATE TABLE IF NOT EXISTS report_exports (
            id TEXT PRIMARY KEY,
            created_at TEXT NOT NULL,
            payload TEXT NOT NULL
        );

        CREATE INDEX IF NOT EXISTS idx_queries_project ON queries(project_id);
        CREATE INDEX IF NOT EXISTS idx_sampling_runs_project ON sampling_runs(project_id);
        CREATE INDEX IF NOT EXISTS idx_raw_answers_run ON raw_answers(run_id);
        CREATE INDEX IF NOT EXISTS idx_rankings_answer ON rankings(answer_id);
        CREATE INDEX IF NOT EXISTS idx_citations_answer ON citations(answer_id);
        CREATE INDEX IF NOT EXISTS idx_citations_project ON citations(project_id);
        CREATE INDEX IF NOT EXISTS idx_source_snapshots_project ON source_snapshots(project_id);
        CREATE INDEX IF NOT EXISTS idx_claims_answer ON claims(answer_id);
        CREATE INDEX IF NOT EXISTS idx_claims_project ON claims(project_id);
        CREATE INDEX IF NOT EXISTS idx_claim_matches_claim ON claim_source_matches(claim_id);
        CREATE INDEX IF NOT EXISTS idx_claim_matches_project ON claim_source_matches(project_id);
        CREATE INDEX IF NOT EXISTS idx_diagnoses_project ON diagnoses(project_id);
        CREATE INDEX IF NOT EXISTS idx_actions_project ON actions(project_id);
        CREATE INDEX IF NOT EXISTS idx_experiments_project ON experiments(project_id);
        CREATE INDEX IF NOT EXISTS idx_project_metrics_project ON project_metrics(project_id);
        CREATE INDEX IF NOT EXISTS idx_content_tasks_project ON content_tasks(project_id);
        CREATE INDEX IF NOT EXISTS idx_surface_assets_project ON surface_assets(project_id);
        """
    )
    conn.execute(
        "INSERT OR REPLACE INTO schema_meta(key, value) VALUES (?, ?)",
        ("schema_version", str(SCHEMA_VERSION)),
    )
    _commit(conn)
    return conn


def save_brand(conn: sqlite3.Connection, brand: Brand, metadata: dict[str, Any] | None = None) -> str:
    conn.execute(
        """
        INSERT OR REPLACE INTO brands(brand_id, name, aliases_json, created_at, metadata_json)
        VALUES (?, ?, ?, COALESCE((SELECT created_at FROM brands WHERE brand_id = ?), ?), ?)
        """,
        (brand.brand_id, brand.name, _json(list(brand.aliases)), brand.brand_id, utc_now_iso(), _json(metadata or {})),
    )
    _commit(conn)
    return brand.brand_id


def load_brand(conn: sqlite3.Connection, brand_id: str) -> Brand:
    row = _one(conn, "SELECT * FROM brands WHERE brand_id = ?", (brand_id,))
    return Brand(name=row["name"], brand_id=row["brand_id"], aliases=tuple(_loads(row["aliases_json"], [])))


def save_project(
    conn: sqlite3.Connection,
    *,
    project_id: str,
    name: str,
    brand: Brand,
    metadata: dict[str, Any] | None = None,
    created_at: str | None = None,
) -> str:
    save_brand(conn, brand)
    conn.execute(
        """
        INSERT OR REPLACE INTO projects(project_id, brand_id, name, created_at, metadata_json)
        VALUES (?, ?, ?, ?, ?)
        """,
        (project_id, brand.brand_id, name, created_at or utc_now_iso(), _json(metadata or {})),
    )
    _commit(conn)
    return project_id


def load_project(conn: sqlite3.Connection, project_id: str) -> dict[str, Any]:
    row = _one(
        conn,
        """
        SELECT projects.*, brands.name AS brand_name, brands.aliases_json AS aliases_json
        FROM projects
        JOIN brands ON brands.brand_id = projects.brand_id
        WHERE projects.project_id = ?
        """,
        (project_id,),
    )
    return {
        "project_id": row["project_id"],
        "name": row["name"],
        "created_at": row["created_at"],
        "metadata": _loads(row["metadata_json"], {}),
        "brand": Brand(
            name=row["brand_name"],
            brand_id=row["brand_id"],
            aliases=tuple(_loads(row["aliases_json"], [])),
        ),
    }


def save_query(
    conn: sqlite3.Connection,
    query: Query,
    *,
    project_id: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> str:
    conn.execute(
        """
        INSERT OR REPLACE INTO queries(query_id, project_id, text, category, weight, created_at, metadata_json)
        VALUES (?, ?, ?, ?, ?, COALESCE((SELECT created_at FROM queries WHERE query_id = ?), ?), ?)
        """,
        (
            query.query_id,
            project_id,
            query.text,
            query.category,
            query.weight,
            query.query_id,
            utc_now_iso(),
            _json(metadata or {}),
        ),
    )
    _commit(conn)
    return query.query_id


def load_queries(conn: sqlite3.Connection, project_id: str | None = None) -> list[Query]:
    sql = "SELECT * FROM queries"
    params: tuple[Any, ...] = ()
    if project_id is not None:
        sql += " WHERE project_id = ?"
        params = (project_id,)
    sql += " ORDER BY created_at, query_id"
    return [
        Query(text=row["text"], query_id=row["query_id"], category=row["category"], weight=row["weight"])
        for row in conn.execute(sql, params)
    ]


def save_sampling_run(conn: sqlite3.Connection, run: SamplingRun, *, project_id: str | None = None) -> str:
    save_query(conn, run.query, project_id=project_id)
    conn.execute(
        """
        INSERT OR REPLACE INTO sampling_runs(
            run_id, project_id, query_id, query_text, query_category, query_weight,
            provider_id, provider_name, provider_weight, sampling_mode, region,
            account_state, model_version, sampled_at, metadata_json
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            run.run_id,
            project_id,
            run.query.query_id,
            run.query.text,
            run.query.category,
            run.query.weight,
            run.provider.provider_id,
            run.provider.name,
            run.provider.platform_weight,
            run.sampling_mode,
            run.region,
            run.account_state,
            run.model_version,
            run.sampled_at,
            _json(run.metadata),
        ),
    )
    _commit(conn)
    return run.run_id


def load_sampling_runs(conn: sqlite3.Connection, project_id: str | None = None) -> list[SamplingRun]:
    sql = "SELECT * FROM sampling_runs"
    params: tuple[Any, ...] = ()
    if project_id is not None:
        sql += " WHERE project_id = ?"
        params = (project_id,)
    sql += " ORDER BY sampled_at, run_id"
    return [_run_from_row(row) for row in conn.execute(sql, params)]


def save_raw_answer(conn: sqlite3.Connection, answer: RawAnswer) -> str:
    conn.execute(
        """
        INSERT OR REPLACE INTO raw_answers(answer_id, run_id, text, captured_at, native_citations_json, metadata_json)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            answer.answer_id,
            answer.run_id,
            answer.text,
            answer.captured_at,
            _json(answer.native_citations),
            _json(answer.metadata),
        ),
    )
    _commit(conn)
    return answer.answer_id


def load_raw_answers(conn: sqlite3.Connection, run_id: str | None = None) -> list[RawAnswer]:
    sql = "SELECT * FROM raw_answers"
    params: tuple[Any, ...] = ()
    if run_id is not None:
        sql += " WHERE run_id = ?"
        params = (run_id,)
    sql += " ORDER BY captured_at, answer_id"
    return [_answer_from_row(row) for row in conn.execute(sql, params)]


def save_ranking_item(
    conn: sqlite3.Connection,
    item: RankingItem,
    *,
    answer_id: str,
    run_id: str,
    project_id: str | None = None,
    ranking_id: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> str:
    ranking_id = ranking_id or new_id("ranking")
    conn.execute(
        """
        INSERT OR REPLACE INTO rankings(
            ranking_id, project_id, run_id, answer_id, entity_name, position,
            is_target_brand, is_competitor, mention_type, sentiment, confidence,
            evidence_json, created_at, metadata_json
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            ranking_id,
            project_id,
            run_id,
            answer_id,
            item.entity_name,
            item.position,
            int(item.is_target_brand),
            int(item.is_competitor),
            item.mention_type,
            item.sentiment,
            item.confidence,
            _json(_span_to_dict(item.evidence) if item.evidence else None),
            utc_now_iso(),
            _json(metadata or {}),
        ),
    )
    _commit(conn)
    return ranking_id


def load_rankings(
    conn: sqlite3.Connection,
    *,
    answer_id: str | None = None,
    run_id: str | None = None,
    project_id: str | None = None,
) -> list[RankingItem]:
    sql = "SELECT * FROM rankings WHERE 1 = 1"
    params: list[Any] = []
    if answer_id is not None:
        sql += " AND answer_id = ?"
        params.append(answer_id)
    if run_id is not None:
        sql += " AND run_id = ?"
        params.append(run_id)
    if project_id is not None:
        sql += " AND project_id = ?"
        params.append(project_id)
    sql += " ORDER BY COALESCE(position, 9999), created_at, ranking_id"
    return [_ranking_from_row(row) for row in conn.execute(sql, tuple(params))]


def save_citation(
    conn: sqlite3.Connection,
    citation: Citation,
    *,
    answer_id: str | None = None,
    run_id: str | None = None,
    project_id: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> str:
    conn.execute(
        """
        INSERT OR REPLACE INTO citations(
            citation_id, project_id, run_id, answer_id, url, title, explicit,
            source_quality, source_owner, attribution_level, certainty,
            evidence_json, source_snapshot_json, created_at, metadata_json
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            citation.citation_id,
            project_id,
            run_id,
            answer_id,
            citation.url,
            citation.title,
            int(citation.explicit),
            citation.source_quality,
            citation.source_owner,
            citation.attribution_level,
            citation.certainty,
            _json(_span_to_dict(citation.evidence) if citation.evidence else None),
            _json(_source_to_dict(citation.source_snapshot) if citation.source_snapshot else None),
            utc_now_iso(),
            _json(metadata or {}),
        ),
    )
    _commit(conn)
    return citation.citation_id


def load_citations(conn: sqlite3.Connection, *, answer_id: str | None = None, project_id: str | None = None) -> list[Citation]:
    sql = "SELECT * FROM citations WHERE 1 = 1"
    params: list[Any] = []
    if answer_id is not None:
        sql += " AND answer_id = ?"
        params.append(answer_id)
    if project_id is not None:
        sql += " AND project_id = ?"
        params.append(project_id)
    sql += " ORDER BY created_at, citation_id"
    return [_citation_from_row(row) for row in conn.execute(sql, tuple(params))]


def save_source_snapshot(
    conn: sqlite3.Connection,
    source: SourceSnapshot,
    *,
    answer_id: str | None = None,
    run_id: str | None = None,
    project_id: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> str:
    conn.execute(
        """
        INSERT OR REPLACE INTO source_snapshots(
            source_id, project_id, run_id, answer_id, url, title, text,
            source_kind, owner, created_at, metadata_json
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            source.source_id,
            project_id,
            run_id,
            answer_id,
            source.url,
            source.title,
            source.text,
            source.source_kind,
            source.owner,
            utc_now_iso(),
            _json(metadata or {}),
        ),
    )
    _commit(conn)
    return source.source_id


def load_source_snapshots(
    conn: sqlite3.Connection,
    *,
    answer_id: str | None = None,
    project_id: str | None = None,
) -> list[SourceSnapshot]:
    sql = "SELECT * FROM source_snapshots WHERE 1 = 1"
    params: list[Any] = []
    if answer_id is not None:
        sql += " AND answer_id = ?"
        params.append(answer_id)
    if project_id is not None:
        sql += " AND project_id = ?"
        params.append(project_id)
    sql += " ORDER BY created_at, source_id"
    return [_source_snapshot_from_row(row) for row in conn.execute(sql, tuple(params))]


def save_claim(
    conn: sqlite3.Connection,
    claim: Claim,
    *,
    answer_id: str | None = None,
    run_id: str | None = None,
    project_id: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> str:
    conn.execute(
        """
        INSERT OR REPLACE INTO claims(
            claim_id, project_id, run_id, answer_id, text, evidence_json, created_at, metadata_json
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            claim.claim_id,
            project_id,
            run_id,
            answer_id,
            claim.text,
            _json(_span_to_dict(claim.evidence)),
            utc_now_iso(),
            _json(metadata or {}),
        ),
    )
    _commit(conn)
    return claim.claim_id


def load_claims(
    conn: sqlite3.Connection,
    *,
    answer_id: str | None = None,
    project_id: str | None = None,
) -> list[Claim]:
    sql = "SELECT * FROM claims WHERE 1 = 1"
    params: list[Any] = []
    if answer_id is not None:
        sql += " AND answer_id = ?"
        params.append(answer_id)
    if project_id is not None:
        sql += " AND project_id = ?"
        params.append(project_id)
    sql += " ORDER BY created_at, claim_id"
    return [_claim_from_row(row) for row in conn.execute(sql, tuple(params))]


def save_claim_source_match(
    conn: sqlite3.Connection,
    match: ClaimSourceMatch,
    *,
    answer_id: str | None = None,
    run_id: str | None = None,
    project_id: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> str:
    match_id = (metadata or {}).get("match_id") or new_id("claim_match")
    conn.execute(
        """
        INSERT OR REPLACE INTO claim_source_matches(
            match_id, project_id, run_id, answer_id, claim_id, source_id,
            confidence, inferred, overlap_terms_json, evidence_json,
            attribution_level, certainty, created_at, metadata_json
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            match_id,
            project_id,
            run_id,
            answer_id,
            match.claim_id,
            match.source_id,
            match.confidence,
            int(match.inferred),
            _json(list(match.overlap_terms)),
            _json(_span_to_dict(match.evidence) if match.evidence else None),
            match.attribution_level,
            match.certainty,
            utc_now_iso(),
            _json(metadata or {}),
        ),
    )
    _commit(conn)
    return str(match_id)


def load_claim_source_matches(
    conn: sqlite3.Connection,
    *,
    answer_id: str | None = None,
    project_id: str | None = None,
    claim_id: str | None = None,
) -> list[ClaimSourceMatch]:
    sql = "SELECT * FROM claim_source_matches WHERE 1 = 1"
    params: list[Any] = []
    if answer_id is not None:
        sql += " AND answer_id = ?"
        params.append(answer_id)
    if project_id is not None:
        sql += " AND project_id = ?"
        params.append(project_id)
    if claim_id is not None:
        sql += " AND claim_id = ?"
        params.append(claim_id)
    sql += " ORDER BY created_at, match_id"
    return [_claim_match_from_row(row) for row in conn.execute(sql, tuple(params))]


def save_evidence_bundle(conn: sqlite3.Connection, evidence: EvidenceBundle, *, project_id: str | None = None) -> str:
    conn.execute(
        """
        INSERT OR REPLACE INTO evidence_bundles(
            evidence_id, project_id, evidence_types_json, source_ids_json, spans_json,
            confidence, generated_by, attribution_level, created_at, metadata_json
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            evidence.evidence_id,
            project_id,
            _json(list(evidence.evidence_types)),
            _json(list(evidence.source_ids)),
            _json([_span_to_dict(span) for span in evidence.spans]),
            evidence.confidence,
            evidence.generated_by,
            _enum_value(evidence.attribution_level),
            evidence.created_at,
            _json(evidence.metadata),
        ),
    )
    _commit(conn)
    return evidence.evidence_id


def load_evidence_bundle(conn: sqlite3.Connection, evidence_id: str) -> EvidenceBundle:
    row = _one(conn, "SELECT * FROM evidence_bundles WHERE evidence_id = ?", (evidence_id,))
    return _evidence_from_row(row)


def save_diagnosis(
    conn: sqlite3.Connection,
    diagnosis: Diagnosis,
    *,
    project_id: str | None = None,
    diagnosis_id: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> str:
    evidence_id = save_evidence_bundle(conn, diagnosis.evidence, project_id=project_id) if diagnosis.evidence else None
    diagnosis_id = diagnosis_id or new_id("diagnosis")
    conn.execute(
        """
        INSERT OR REPLACE INTO diagnoses(
            diagnosis_id, project_id, failure_type, message, confidence, deterministic,
            suggested_action_types_json, evidence_id, evidence_json, created_at, metadata_json
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            diagnosis_id,
            project_id,
            diagnosis.failure_type,
            diagnosis.message,
            diagnosis.confidence,
            int(diagnosis.deterministic),
            _json(diagnosis.suggested_action_types),
            evidence_id,
            _json(_evidence_to_dict(diagnosis.evidence) if diagnosis.evidence else None),
            utc_now_iso(),
            _json(metadata or {}),
        ),
    )
    _commit(conn)
    return diagnosis_id


def load_diagnoses(conn: sqlite3.Connection, *, project_id: str | None = None) -> list[Diagnosis]:
    sql = "SELECT * FROM diagnoses"
    params: tuple[Any, ...] = ()
    if project_id is not None:
        sql += " WHERE project_id = ?"
        params = (project_id,)
    sql += " ORDER BY created_at, diagnosis_id"
    return [_diagnosis_from_row(row) for row in conn.execute(sql, params)]


def save_action_candidate(
    conn: sqlite3.Connection,
    action: ActionCandidate,
    *,
    project_id: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> str:
    evidence_id = save_evidence_bundle(conn, action.evidence, project_id=project_id)
    conn.execute(
        """
        INSERT OR REPLACE INTO actions(
            action_id, project_id, action_type, target_metric, failure_type,
            expected_mechanism, evidence_id, evidence_json, retest_after_days,
            p_effect, expected_lift, query_brand_value, evidence_confidence,
            cost, risk, time_delay, effectiveness_status, created_at, metadata_json
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            action.action_id,
            project_id,
            action.action_type,
            action.target_metric,
            action.failure_type,
            action.expected_mechanism,
            evidence_id,
            _json(_evidence_to_dict(action.evidence)),
            action.retest_after_days,
            action.p_effect,
            action.expected_lift,
            action.query_brand_value,
            action.evidence_confidence,
            action.cost,
            action.risk,
            action.time_delay,
            action.effectiveness_status,
            utc_now_iso(),
            _json(metadata or {}),
        ),
    )
    _commit(conn)
    return action.action_id


def load_actions(conn: sqlite3.Connection, *, project_id: str | None = None) -> list[ActionCandidate]:
    sql = "SELECT * FROM actions"
    params: tuple[Any, ...] = ()
    if project_id is not None:
        sql += " WHERE project_id = ?"
        params = (project_id,)
    sql += " ORDER BY created_at, action_id"
    return [_action_from_row(row) for row in conn.execute(sql, params)]


def save_experiment_record(
    conn: sqlite3.Connection,
    record: ExperimentRecord,
    *,
    project_id: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> str:
    evidence_id = save_evidence_bundle(conn, record.evidence, project_id=project_id)
    conn.execute(
        """
        INSERT OR REPLACE INTO experiments(
            experiment_id, project_id, metric_id, baseline_value, sampling_run_id,
            captured_at, action_ids_json, retest_metric_id, retest_baseline_value,
            retest_value, holdout_delta, attribution_level, evidence_id, evidence_json,
            created_at, metadata_json
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            record.experiment_id,
            project_id,
            record.baseline.metric_id,
            record.baseline.metric_value,
            record.baseline.sampling_run_id,
            record.baseline.captured_at,
            _json([action.action_id for action in record.actions]),
            record.retest.metric_id,
            record.retest.baseline_value,
            record.retest.retest_value,
            record.retest.holdout_delta,
            _enum_value(record.attribution_level),
            evidence_id,
            _json(_evidence_to_dict(record.evidence)),
            utc_now_iso(),
            _json(metadata or {}),
        ),
    )
    _commit(conn)
    return record.experiment_id


def load_experiment_rows(conn: sqlite3.Connection, *, project_id: str | None = None) -> list[dict[str, Any]]:
    sql = "SELECT * FROM experiments"
    params: tuple[Any, ...] = ()
    if project_id is not None:
        sql += " WHERE project_id = ?"
        params = (project_id,)
    sql += " ORDER BY created_at, experiment_id"
    return [
        {
            "experiment_id": row["experiment_id"],
            "project_id": row["project_id"],
            "baseline": {
                "metric_id": row["metric_id"],
                "metric_value": row["baseline_value"],
                "sampling_run_id": row["sampling_run_id"],
                "captured_at": row["captured_at"],
            },
            "action_ids": _loads(row["action_ids_json"], []),
            "retest": {
                "metric_id": row["retest_metric_id"],
                "baseline_value": row["retest_baseline_value"],
                "retest_value": row["retest_value"],
                "holdout_delta": row["holdout_delta"],
            },
            "attribution_level": row["attribution_level"],
            "evidence": _loads(row["evidence_json"], None),
            "metadata": _loads(row["metadata_json"], {}),
        }
        for row in conn.execute(sql, params)
    ]


def save_project_metric(
    conn: sqlite3.Connection,
    *,
    project_id: str,
    metric_id: str,
    sampling_mode: str,
    value: Any,
    source_run_ids: list[str],
    evidence_id: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> str:
    metric_row_id = new_id("metric")
    conn.execute(
        """
        INSERT INTO project_metrics(
            metric_row_id, project_id, metric_id, sampling_mode, value_json,
            source_run_ids_json, evidence_id, computed_at, metadata_json
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            metric_row_id,
            project_id,
            metric_id,
            sampling_mode,
            _json(value),
            _json(source_run_ids),
            evidence_id,
            utc_now_iso(),
            _json(metadata or {}),
        ),
    )
    _commit(conn)
    return metric_row_id


def load_project_metrics(conn: sqlite3.Connection, *, project_id: str) -> list[dict[str, Any]]:
    return [
        {
            "metric_row_id": row["metric_row_id"],
            "project_id": row["project_id"],
            "metric_id": row["metric_id"],
            "sampling_mode": row["sampling_mode"],
            "value": _loads(row["value_json"], None),
            "source_run_ids": _loads(row["source_run_ids_json"], []),
            "evidence_id": row["evidence_id"],
            "computed_at": row["computed_at"],
            "metadata": _loads(row["metadata_json"], {}),
        }
        for row in conn.execute(
            "SELECT * FROM project_metrics WHERE project_id = ? ORDER BY computed_at, metric_row_id",
            (project_id,),
        )
    ]


def save_content_task(
    conn: sqlite3.Connection,
    task: ContentTask,
    *,
    project_id: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> str:
    conn.execute(
        """
        INSERT OR REPLACE INTO content_tasks(
            task_id, project_id, title, source_gap, target_query,
            required_human_input_json, citation_readiness_score, review_risk,
            created_at, metadata_json
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            task.task_id,
            project_id,
            task.title,
            task.source_gap,
            task.target_query,
            _json(task.required_human_input),
            task.citation_readiness_score,
            task.review_risk,
            utc_now_iso(),
            _json(metadata or {}),
        ),
    )
    _commit(conn)
    return task.task_id


def load_content_tasks(conn: sqlite3.Connection, *, project_id: str | None = None) -> list[ContentTask]:
    sql = "SELECT * FROM content_tasks"
    params: tuple[Any, ...] = ()
    if project_id is not None:
        sql += " WHERE project_id = ?"
        params = (project_id,)
    sql += " ORDER BY created_at, task_id"
    return [
        ContentTask(
            task_id=row["task_id"],
            title=row["title"],
            source_gap=row["source_gap"],
            target_query=row["target_query"],
            required_human_input=list(_loads(row["required_human_input_json"], [])),
            citation_readiness_score=row["citation_readiness_score"],
            review_risk=row["review_risk"],
        )
        for row in conn.execute(sql, params)
    ]


def save_surface_asset(
    conn: sqlite3.Connection,
    asset: SurfaceAsset,
    *,
    project_id: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> str:
    asset_id = new_id("surface")
    conn.execute(
        """
        INSERT INTO surface_assets(
            asset_id, project_id, path, media_type, content, crawlable, created_at, metadata_json
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            asset_id,
            project_id,
            asset.path,
            asset.media_type,
            asset.content,
            int(asset.crawlable),
            utc_now_iso(),
            _json(metadata or {}),
        ),
    )
    _commit(conn)
    return asset_id


def load_surface_assets(conn: sqlite3.Connection, *, project_id: str | None = None) -> list[SurfaceAsset]:
    sql = "SELECT * FROM surface_assets"
    params: tuple[Any, ...] = ()
    if project_id is not None:
        sql += " WHERE project_id = ?"
        params = (project_id,)
    sql += " ORDER BY created_at, asset_id"
    return [
        SurfaceAsset(
            path=row["path"],
            media_type=row["media_type"],
            content=row["content"],
            crawlable=bool(row["crawlable"]),
        )
        for row in conn.execute(sql, params)
    ]


def load_evidence_bundles(conn: sqlite3.Connection, *, project_id: str | None = None) -> list[EvidenceBundle]:
    sql = "SELECT * FROM evidence_bundles"
    params: tuple[Any, ...] = ()
    if project_id is not None:
        sql += " WHERE project_id = ?"
        params = (project_id,)
    sql += " ORDER BY created_at, evidence_id"
    return [_evidence_from_row(row) for row in conn.execute(sql, params)]


def _connection(database: str | Path | sqlite3.Connection) -> sqlite3.Connection:
    if isinstance(database, sqlite3.Connection):
        database.row_factory = sqlite3.Row
        return database
    path = Path(database)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    return conn


def _commit(conn: sqlite3.Connection) -> None:
    if id(conn) not in _ATOMIC_CONNECTIONS:
        conn.commit()


def _table_exists(conn: sqlite3.Connection, table_name: str) -> bool:
    row = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?",
        (table_name,),
    ).fetchone()
    return row is not None


def _table_columns(conn: sqlite3.Connection, table_name: str) -> set[str]:
    if not _table_exists(conn, table_name):
        return set()
    return {str(row[1]) for row in conn.execute(f"PRAGMA table_info({table_name})")}


def _migrate_legacy_sampling_runs(conn: sqlite3.Connection) -> None:
    columns = _table_columns(conn, "sampling_runs")
    if not columns or "project_id" in columns:
        return

    target = "legacy_sampling_runs"
    if _table_exists(conn, target):
        target = f"legacy_sampling_runs_{new_id('archive').replace('-', '_')}"
    conn.execute(f"ALTER TABLE sampling_runs RENAME TO {target}")
    _commit(conn)


def _one(conn: sqlite3.Connection, sql: str, params: tuple[Any, ...]) -> sqlite3.Row:
    row = conn.execute(sql, params).fetchone()
    if row is None:
        raise KeyError(f"row not found for query: {sql}")
    return row


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True)


def _loads(raw: str | None, default: Any) -> Any:
    if raw is None:
        return default
    return json.loads(raw)


def _enum_value(value: Any) -> str:
    return value.value if hasattr(value, "value") else str(value)


def _span_to_dict(span: EvidenceSpan | None) -> dict[str, Any] | None:
    if span is None:
        return None
    return {"text": span.text, "start": span.start, "end": span.end}


def _span_from_dict(data: dict[str, Any] | None) -> EvidenceSpan | None:
    if not data:
        return None
    return EvidenceSpan(text=data["text"], start=int(data["start"]), end=int(data["end"]))


def _source_to_dict(source: SourceSnapshot | None) -> dict[str, Any] | None:
    if source is None:
        return None
    return {
        "source_id": source.source_id,
        "url": source.url,
        "title": source.title,
        "text": source.text,
        "source_kind": source.source_kind,
        "owner": source.owner,
    }


def _source_from_dict(data: dict[str, Any] | None) -> SourceSnapshot | None:
    if not data:
        return None
    return SourceSnapshot(
        url=data["url"],
        title=data.get("title", ""),
        text=data.get("text", ""),
        source_id=data["source_id"],
        source_kind=data.get("source_kind", "unknown"),
        owner=data.get("owner", "unknown"),
    )


def _evidence_to_dict(evidence: EvidenceBundle | None) -> dict[str, Any] | None:
    if evidence is None:
        return None
    return {
        "evidence_id": evidence.evidence_id,
        "evidence_types": list(evidence.evidence_types),
        "source_ids": list(evidence.source_ids),
        "spans": [_span_to_dict(span) for span in evidence.spans],
        "confidence": evidence.confidence,
        "generated_by": evidence.generated_by,
        "attribution_level": _enum_value(evidence.attribution_level),
        "created_at": evidence.created_at,
        "metadata": evidence.metadata,
    }


def _evidence_from_dict(data: dict[str, Any] | None) -> EvidenceBundle | None:
    if not data:
        return None
    return EvidenceBundle(
        evidence_id=data["evidence_id"],
        evidence_types=list(data.get("evidence_types", [])),
        source_ids=list(data.get("source_ids", [])),
        spans=[span for span in (_span_from_dict(item) for item in data.get("spans", [])) if span],
        confidence=float(data.get("confidence", 0.0)),
        generated_by=data.get("generated_by", "manual"),
        attribution_level=AttributionLevel(data.get("attribution_level", AttributionLevel.UNCERTAIN.value)),
        created_at=data.get("created_at", utc_now_iso()),
        metadata=dict(data.get("metadata", {})),
    )


def _evidence_from_row(row: sqlite3.Row) -> EvidenceBundle:
    return EvidenceBundle(
        evidence_id=row["evidence_id"],
        evidence_types=list(_loads(row["evidence_types_json"], [])),
        source_ids=list(_loads(row["source_ids_json"], [])),
        spans=[span for span in (_span_from_dict(item) for item in _loads(row["spans_json"], [])) if span],
        confidence=row["confidence"],
        generated_by=row["generated_by"],
        attribution_level=AttributionLevel(row["attribution_level"]),
        created_at=row["created_at"],
        metadata=_loads(row["metadata_json"], {}),
    )


def _run_from_row(row: sqlite3.Row) -> SamplingRun:
    query = Query(
        text=row["query_text"],
        query_id=row["query_id"],
        category=row["query_category"],
        weight=row["query_weight"],
    )
    provider = Provider(
        name=row["provider_name"],
        provider_id=row["provider_id"],
        platform_weight=row["provider_weight"],
    )
    return SamplingRun(
        query=query,
        provider=provider,
        sampling_mode=row["sampling_mode"],
        region=row["region"],
        account_state=row["account_state"],
        model_version=row["model_version"],
        run_id=row["run_id"],
        sampled_at=row["sampled_at"],
        metadata=_loads(row["metadata_json"], {}),
    )


def _answer_from_row(row: sqlite3.Row) -> RawAnswer:
    return RawAnswer(
        run_id=row["run_id"],
        text=row["text"],
        answer_id=row["answer_id"],
        captured_at=row["captured_at"],
        native_citations=list(_loads(row["native_citations_json"], [])),
        metadata=_loads(row["metadata_json"], {}),
    )


def _ranking_from_row(row: sqlite3.Row) -> RankingItem:
    return RankingItem(
        entity_name=row["entity_name"],
        position=row["position"],
        is_target_brand=bool(row["is_target_brand"]),
        is_competitor=bool(row["is_competitor"]),
        mention_type=row["mention_type"],
        sentiment=row["sentiment"],
        evidence=_span_from_dict(_loads(row["evidence_json"], None)),
        confidence=row["confidence"],
    )


def _citation_from_row(row: sqlite3.Row) -> Citation:
    return Citation(
        url=row["url"],
        title=row["title"],
        explicit=bool(row["explicit"]),
        evidence=_span_from_dict(_loads(row["evidence_json"], None)),
        source_quality=row["source_quality"],
        source_snapshot=_source_from_dict(_loads(row["source_snapshot_json"], None)),
        attribution_level=row["attribution_level"],
        certainty=row["certainty"],
        source_owner=row["source_owner"],
        citation_id=row["citation_id"],
    )


def _source_snapshot_from_row(row: sqlite3.Row) -> SourceSnapshot:
    return SourceSnapshot(
        source_id=row["source_id"],
        url=row["url"],
        title=row["title"],
        text=row["text"],
        source_kind=row["source_kind"],
        owner=row["owner"],
    )


def _claim_from_row(row: sqlite3.Row) -> Claim:
    evidence = _span_from_dict(_loads(row["evidence_json"], None))
    if evidence is None:
        raise ValueError(f"claim row {row['claim_id']} is missing evidence")
    return Claim(
        claim_id=row["claim_id"],
        text=row["text"],
        evidence=evidence,
    )


def _claim_match_from_row(row: sqlite3.Row) -> ClaimSourceMatch:
    return ClaimSourceMatch(
        claim_id=row["claim_id"],
        source_id=row["source_id"],
        confidence=row["confidence"],
        inferred=bool(row["inferred"]),
        overlap_terms=list(_loads(row["overlap_terms_json"], [])),
        evidence=_span_from_dict(_loads(row["evidence_json"], None)),
        attribution_level=row["attribution_level"],
        certainty=row["certainty"],
    )


def _diagnosis_from_row(row: sqlite3.Row) -> Diagnosis:
    return Diagnosis(
        failure_type=row["failure_type"],
        message=row["message"],
        confidence=row["confidence"],
        evidence=_evidence_from_dict(_loads(row["evidence_json"], None)),
        deterministic=bool(row["deterministic"]),
        suggested_action_types=list(_loads(row["suggested_action_types_json"], [])),
    )


def _action_from_row(row: sqlite3.Row) -> ActionCandidate:
    evidence = _evidence_from_dict(_loads(row["evidence_json"], None))
    if evidence is None:
        raise ValueError(f"stored action {row['action_id']} is missing evidence")
    return ActionCandidate(
        action_id=row["action_id"],
        action_type=row["action_type"],
        target_metric=row["target_metric"],
        failure_type=row["failure_type"],
        expected_mechanism=row["expected_mechanism"],
        evidence=evidence,
        retest_after_days=row["retest_after_days"],
        p_effect=row["p_effect"],
        expected_lift=row["expected_lift"],
        query_brand_value=row["query_brand_value"],
        evidence_confidence=row["evidence_confidence"],
        cost=row["cost"],
        risk=row["risk"],
        time_delay=row["time_delay"],
        effectiveness_status=row["effectiveness_status"],
    )
