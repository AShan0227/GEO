"""SQLite repository for multi-tenant SaaS state."""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator, Sequence

from .models import utc_now_iso
from .saas_runtime import CONTENT_EXPERIMENT_JOB_FLOW, ContentExperimentJob
from .saas_models import (
    ActionQueueItem,
    ApprovalRequest,
    ApprovalStatus,
    AuditLogEntry,
    AuthSession,
    BillingAccount,
    BrandProject,
    CaptureArtifact,
    IntakeResponse,
    PasswordCredential,
    QueueStatus,
    SaaSUser,
    ScheduledJob,
    ScheduledJobStatus,
    SecretRecord,
    SubscriptionPlan,
    Workspace,
    WorkspaceMembership,
    WorkspaceRole,
)


SAAS_SCHEMA_VERSION = 1
_ATOMIC_CONNECTIONS: set[int] = set()


@contextmanager
def atomic(conn: sqlite3.Connection) -> Iterator[None]:
    """Run SaaS repository writes as one rollback-safe unit."""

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


def init_saas_db(database: str | Path | sqlite3.Connection) -> sqlite3.Connection:
    """Create the SaaS schema and return a ready SQLite connection."""

    conn = _connection(database)
    conn.executescript(
        """
        PRAGMA foreign_keys = ON;

        CREATE TABLE IF NOT EXISTS saas_schema_meta (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS subscription_plans (
            plan_id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            interval TEXT NOT NULL,
            price_cents INTEGER NOT NULL,
            currency TEXT NOT NULL,
            workspace_limit INTEGER NOT NULL,
            project_limit INTEGER NOT NULL,
            user_limit INTEGER NOT NULL,
            action_limit INTEGER NOT NULL,
            features_json TEXT NOT NULL DEFAULT '[]',
            active INTEGER NOT NULL,
            created_at TEXT NOT NULL,
            metadata_json TEXT NOT NULL DEFAULT '{}'
        );

        CREATE TABLE IF NOT EXISTS workspaces (
            workspace_id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            slug TEXT NOT NULL UNIQUE,
            subscription_plan_id TEXT,
            status TEXT NOT NULL,
            created_at TEXT NOT NULL,
            metadata_json TEXT NOT NULL DEFAULT '{}',
            FOREIGN KEY (subscription_plan_id) REFERENCES subscription_plans(plan_id)
        );

        CREATE TABLE IF NOT EXISTS saas_users (
            user_id TEXT PRIMARY KEY,
            email TEXT NOT NULL UNIQUE,
            display_name TEXT NOT NULL,
            status TEXT NOT NULL,
            created_at TEXT NOT NULL,
            metadata_json TEXT NOT NULL DEFAULT '{}'
        );

        CREATE TABLE IF NOT EXISTS workspace_memberships (
            workspace_id TEXT NOT NULL,
            user_id TEXT NOT NULL,
            role TEXT NOT NULL,
            created_at TEXT NOT NULL,
            PRIMARY KEY (workspace_id, user_id),
            FOREIGN KEY (workspace_id) REFERENCES workspaces(workspace_id) ON DELETE CASCADE,
            FOREIGN KEY (user_id) REFERENCES saas_users(user_id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS brand_projects (
            project_id TEXT PRIMARY KEY,
            workspace_id TEXT NOT NULL,
            name TEXT NOT NULL,
            brand_name TEXT NOT NULL,
            status TEXT NOT NULL,
            owner_user_id TEXT,
            created_at TEXT NOT NULL,
            metadata_json TEXT NOT NULL DEFAULT '{}',
            FOREIGN KEY (workspace_id) REFERENCES workspaces(workspace_id) ON DELETE CASCADE,
            FOREIGN KEY (owner_user_id) REFERENCES saas_users(user_id)
        );

        CREATE TABLE IF NOT EXISTS intake_responses (
            response_id TEXT PRIMARY KEY,
            workspace_id TEXT NOT NULL,
            project_id TEXT NOT NULL,
            submitted_by_user_id TEXT NOT NULL,
            schema_version TEXT NOT NULL,
            answers_json TEXT NOT NULL,
            submitted_at TEXT NOT NULL,
            metadata_json TEXT NOT NULL DEFAULT '{}',
            FOREIGN KEY (workspace_id) REFERENCES workspaces(workspace_id) ON DELETE CASCADE,
            FOREIGN KEY (project_id) REFERENCES brand_projects(project_id) ON DELETE CASCADE,
            FOREIGN KEY (submitted_by_user_id) REFERENCES saas_users(user_id)
        );

        CREATE TABLE IF NOT EXISTS action_queue (
            queue_id TEXT PRIMARY KEY,
            workspace_id TEXT NOT NULL,
            project_id TEXT NOT NULL,
            action_type TEXT NOT NULL,
            title TEXT NOT NULL,
            payload_json TEXT NOT NULL DEFAULT '{}',
            status TEXT NOT NULL,
            priority INTEGER NOT NULL,
            run_after TEXT,
            created_by_user_id TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            metadata_json TEXT NOT NULL DEFAULT '{}',
            FOREIGN KEY (workspace_id) REFERENCES workspaces(workspace_id) ON DELETE CASCADE,
            FOREIGN KEY (project_id) REFERENCES brand_projects(project_id) ON DELETE CASCADE,
            FOREIGN KEY (created_by_user_id) REFERENCES saas_users(user_id)
        );

        CREATE TABLE IF NOT EXISTS approval_requests (
            approval_id TEXT PRIMARY KEY,
            workspace_id TEXT NOT NULL,
            project_id TEXT NOT NULL,
            subject_type TEXT NOT NULL,
            subject_id TEXT NOT NULL,
            requested_by_user_id TEXT NOT NULL,
            status TEXT NOT NULL,
            decided_by_user_id TEXT,
            decided_at TEXT,
            notes TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL,
            metadata_json TEXT NOT NULL DEFAULT '{}',
            FOREIGN KEY (workspace_id) REFERENCES workspaces(workspace_id) ON DELETE CASCADE,
            FOREIGN KEY (project_id) REFERENCES brand_projects(project_id) ON DELETE CASCADE,
            FOREIGN KEY (requested_by_user_id) REFERENCES saas_users(user_id),
            FOREIGN KEY (decided_by_user_id) REFERENCES saas_users(user_id)
        );

        CREATE TABLE IF NOT EXISTS audit_logs (
            audit_id TEXT PRIMARY KEY,
            workspace_id TEXT NOT NULL,
            project_id TEXT,
            actor_user_id TEXT,
            event_type TEXT NOT NULL,
            target_type TEXT NOT NULL,
            target_id TEXT NOT NULL,
            created_at TEXT NOT NULL,
            metadata_json TEXT NOT NULL DEFAULT '{}',
            FOREIGN KEY (workspace_id) REFERENCES workspaces(workspace_id) ON DELETE CASCADE,
            FOREIGN KEY (project_id) REFERENCES brand_projects(project_id) ON DELETE CASCADE,
            FOREIGN KEY (actor_user_id) REFERENCES saas_users(user_id)
        );

        CREATE TABLE IF NOT EXISTS user_credentials (
            user_id TEXT PRIMARY KEY,
            password_hash TEXT NOT NULL,
            hash_version TEXT NOT NULL,
            created_at TEXT NOT NULL,
            rotated_at TEXT,
            FOREIGN KEY (user_id) REFERENCES saas_users(user_id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS auth_sessions (
            session_id TEXT PRIMARY KEY,
            user_id TEXT NOT NULL,
            token_hash TEXT NOT NULL UNIQUE,
            expires_at TEXT NOT NULL,
            created_at TEXT NOT NULL,
            revoked_at TEXT,
            metadata_json TEXT NOT NULL DEFAULT '{}',
            FOREIGN KEY (user_id) REFERENCES saas_users(user_id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS secret_records (
            secret_id TEXT PRIMARY KEY,
            workspace_id TEXT NOT NULL,
            project_id TEXT,
            key_name TEXT NOT NULL,
            provider TEXT NOT NULL,
            secret_ref TEXT NOT NULL,
            secret_hash TEXT NOT NULL,
            redacted_value TEXT NOT NULL,
            created_by_user_id TEXT,
            created_at TEXT NOT NULL,
            rotated_at TEXT,
            metadata_json TEXT NOT NULL DEFAULT '{}',
            FOREIGN KEY (workspace_id) REFERENCES workspaces(workspace_id) ON DELETE CASCADE,
            FOREIGN KEY (project_id) REFERENCES brand_projects(project_id) ON DELETE CASCADE,
            FOREIGN KEY (created_by_user_id) REFERENCES saas_users(user_id)
        );

        CREATE TABLE IF NOT EXISTS scheduled_jobs (
            job_id TEXT PRIMARY KEY,
            workspace_id TEXT NOT NULL,
            project_id TEXT NOT NULL,
            job_type TEXT NOT NULL,
            cadence TEXT NOT NULL,
            next_run_at TEXT NOT NULL,
            payload_json TEXT NOT NULL DEFAULT '{}',
            status TEXT NOT NULL,
            created_by_user_id TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            metadata_json TEXT NOT NULL DEFAULT '{}',
            FOREIGN KEY (workspace_id) REFERENCES workspaces(workspace_id) ON DELETE CASCADE,
            FOREIGN KEY (project_id) REFERENCES brand_projects(project_id) ON DELETE CASCADE,
            FOREIGN KEY (created_by_user_id) REFERENCES saas_users(user_id)
        );

        CREATE TABLE IF NOT EXISTS capture_artifacts (
            artifact_id TEXT PRIMARY KEY,
            workspace_id TEXT NOT NULL,
            project_id TEXT NOT NULL,
            capture_type TEXT NOT NULL,
            path TEXT NOT NULL,
            content_type TEXT NOT NULL,
            sha256 TEXT NOT NULL,
            source_url TEXT,
            created_by_user_id TEXT,
            created_at TEXT NOT NULL,
            metadata_json TEXT NOT NULL DEFAULT '{}',
            FOREIGN KEY (workspace_id) REFERENCES workspaces(workspace_id) ON DELETE CASCADE,
            FOREIGN KEY (project_id) REFERENCES brand_projects(project_id) ON DELETE CASCADE,
            FOREIGN KEY (created_by_user_id) REFERENCES saas_users(user_id)
        );

        CREATE TABLE IF NOT EXISTS billing_accounts (
            billing_id TEXT PRIMARY KEY,
            workspace_id TEXT NOT NULL,
            plan_id TEXT NOT NULL,
            status TEXT NOT NULL,
            customer_ref TEXT NOT NULL,
            current_period_start TEXT,
            current_period_end TEXT,
            created_at TEXT NOT NULL,
            metadata_json TEXT NOT NULL DEFAULT '{}',
            FOREIGN KEY (workspace_id) REFERENCES workspaces(workspace_id) ON DELETE CASCADE,
            FOREIGN KEY (plan_id) REFERENCES subscription_plans(plan_id)
        );

        CREATE INDEX IF NOT EXISTS idx_memberships_user ON workspace_memberships(user_id);
        CREATE INDEX IF NOT EXISTS idx_brand_projects_workspace ON brand_projects(workspace_id);
        CREATE INDEX IF NOT EXISTS idx_intake_project ON intake_responses(project_id);
        CREATE INDEX IF NOT EXISTS idx_action_queue_scope ON action_queue(workspace_id, project_id, status, priority);
        CREATE INDEX IF NOT EXISTS idx_approvals_scope ON approval_requests(workspace_id, project_id, status);
        CREATE INDEX IF NOT EXISTS idx_audit_scope ON audit_logs(workspace_id, project_id, created_at);
        CREATE INDEX IF NOT EXISTS idx_auth_sessions_user ON auth_sessions(user_id, expires_at);
        CREATE INDEX IF NOT EXISTS idx_secret_records_scope ON secret_records(workspace_id, project_id, provider);
        CREATE INDEX IF NOT EXISTS idx_scheduled_jobs_due ON scheduled_jobs(status, next_run_at);
        CREATE INDEX IF NOT EXISTS idx_capture_artifacts_scope ON capture_artifacts(workspace_id, project_id, created_at);
        CREATE INDEX IF NOT EXISTS idx_billing_workspace ON billing_accounts(workspace_id, status);
        """
    )
    conn.execute(
        "INSERT OR REPLACE INTO saas_schema_meta(key, value) VALUES (?, ?)",
        ("schema_version", str(SAAS_SCHEMA_VERSION)),
    )
    _commit(conn)
    return conn


class SaaSRepository:
    """Small service-layer repository with explicit workspace scoping."""

    def __init__(self, database: str | Path | sqlite3.Connection):
        self.conn = init_saas_db(database)

    def close(self) -> None:
        self.conn.close()

    def save_subscription_plan(self, plan: SubscriptionPlan) -> str:
        return save_subscription_plan(self.conn, plan)

    def save_workspace(self, workspace: Workspace) -> str:
        return save_workspace(self.conn, workspace)

    def save_user(self, user: SaaSUser) -> str:
        return save_user(self.conn, user)

    def add_member(self, membership: WorkspaceMembership) -> str:
        return add_workspace_member(self.conn, membership)

    def create_brand_project(self, project: BrandProject) -> str:
        _require_member(self.conn, project.workspace_id, project.owner_user_id)
        return save_brand_project(self.conn, project)

    def submit_intake_response(self, response: IntakeResponse) -> str:
        _require_project_scope(self.conn, response.workspace_id, response.project_id)
        _require_member(self.conn, response.workspace_id, response.submitted_by_user_id)
        return save_intake_response(self.conn, response)

    def enqueue_action(self, item: ActionQueueItem) -> str:
        _require_project_scope(self.conn, item.workspace_id, item.project_id)
        _require_member(self.conn, item.workspace_id, item.created_by_user_id)
        return save_action_queue_item(self.conn, item)

    def request_approval(self, approval: ApprovalRequest) -> str:
        _require_project_scope(self.conn, approval.workspace_id, approval.project_id)
        _require_member(self.conn, approval.workspace_id, approval.requested_by_user_id)
        return save_approval_request(self.conn, approval)

    def write_audit_log(self, entry: AuditLogEntry) -> str:
        if entry.project_id is not None:
            _require_project_scope(self.conn, entry.workspace_id, entry.project_id)
        _require_member(self.conn, entry.workspace_id, entry.actor_user_id)
        return save_audit_log(self.conn, entry)

    def save_password_credential(self, credential: PasswordCredential) -> str:
        return save_password_credential(self.conn, credential)

    def create_auth_session(self, session: AuthSession) -> str:
        return save_auth_session(self.conn, session)

    def save_secret_record(self, secret: SecretRecord) -> str:
        if secret.project_id is not None:
            _require_project_scope(self.conn, secret.workspace_id, secret.project_id)
        _require_member(self.conn, secret.workspace_id, secret.created_by_user_id)
        return save_secret_record(self.conn, secret)

    def schedule_job(self, job: ScheduledJob) -> str:
        _require_project_scope(self.conn, job.workspace_id, job.project_id)
        _require_member(self.conn, job.workspace_id, job.created_by_user_id)
        return save_scheduled_job(self.conn, job)

    def save_capture_artifact(self, artifact: CaptureArtifact) -> str:
        _require_project_scope(self.conn, artifact.workspace_id, artifact.project_id)
        _require_member(self.conn, artifact.workspace_id, artifact.created_by_user_id)
        return save_capture_artifact(self.conn, artifact)

    def save_billing_account(self, billing: BillingAccount) -> str:
        _require_workspace_exists(self.conn, billing.workspace_id)
        return save_billing_account(self.conn, billing)

    def enqueue_content_experiment_runtime(
        self,
        *,
        workspace_id: str,
        project_id: str,
        jobs: list[ContentExperimentJob] | tuple[ContentExperimentJob, ...],
        retest_days: tuple[int, ...] = (7, 14, 30),
        created_by_user_id: str | None = None,
    ) -> dict[str, list[str]]:
        return enqueue_content_experiment_runtime(
            self.conn,
            workspace_id=workspace_id,
            project_id=project_id,
            jobs=jobs,
            retest_days=retest_days,
            created_by_user_id=created_by_user_id,
        )


def save_subscription_plan(conn: sqlite3.Connection, plan: SubscriptionPlan) -> str:
    conn.execute(
        """
        INSERT OR REPLACE INTO subscription_plans(
            plan_id, name, interval, price_cents, currency, workspace_limit,
            project_limit, user_limit, action_limit, features_json, active,
            created_at, metadata_json
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            plan.plan_id,
            plan.name,
            plan.interval,
            plan.price_cents,
            plan.currency,
            plan.workspace_limit,
            plan.project_limit,
            plan.user_limit,
            plan.action_limit,
            _json(list(plan.features)),
            int(plan.active),
            plan.created_at,
            _json(plan.metadata),
        ),
    )
    _commit(conn)
    return plan.plan_id


def load_subscription_plan(conn: sqlite3.Connection, plan_id: str) -> SubscriptionPlan:
    return _plan_from_row(_one(conn, "SELECT * FROM subscription_plans WHERE plan_id = ?", (plan_id,)))


def save_workspace(conn: sqlite3.Connection, workspace: Workspace) -> str:
    slug = workspace.slug or _slugify(workspace.name)
    conn.execute(
        """
        INSERT OR REPLACE INTO workspaces(
            workspace_id, name, slug, subscription_plan_id, status, created_at, metadata_json
        )
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            workspace.workspace_id,
            workspace.name,
            slug,
            workspace.subscription_plan_id,
            workspace.status,
            workspace.created_at,
            _json(workspace.metadata),
        ),
    )
    _commit(conn)
    return workspace.workspace_id


def load_workspace(conn: sqlite3.Connection, workspace_id: str) -> Workspace:
    return _workspace_from_row(_one(conn, "SELECT * FROM workspaces WHERE workspace_id = ?", (workspace_id,)))


def list_workspaces_for_user(conn: sqlite3.Connection, user_id: str) -> list[Workspace]:
    return [
        _workspace_from_row(row)
        for row in conn.execute(
            """
            SELECT workspaces.*
            FROM workspaces
            JOIN workspace_memberships USING (workspace_id)
            WHERE workspace_memberships.user_id = ?
            ORDER BY workspaces.created_at, workspaces.workspace_id
            """,
            (user_id,),
        )
    ]


def save_user(conn: sqlite3.Connection, user: SaaSUser) -> str:
    conn.execute(
        """
        INSERT OR REPLACE INTO saas_users(user_id, email, display_name, status, created_at, metadata_json)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (user.user_id, user.email.lower(), user.display_name, user.status, user.created_at, _json(user.metadata)),
    )
    _commit(conn)
    return user.user_id


def load_user(conn: sqlite3.Connection, user_id: str) -> SaaSUser:
    return _user_from_row(_one(conn, "SELECT * FROM saas_users WHERE user_id = ?", (user_id,)))


def load_user_by_email(conn: sqlite3.Connection, email: str) -> SaaSUser:
    return _user_from_row(_one(conn, "SELECT * FROM saas_users WHERE email = ?", (email.lower(),)))


def add_workspace_member(conn: sqlite3.Connection, membership: WorkspaceMembership) -> str:
    conn.execute(
        """
        INSERT OR REPLACE INTO workspace_memberships(workspace_id, user_id, role, created_at)
        VALUES (?, ?, ?, ?)
        """,
        (
            membership.workspace_id,
            membership.user_id,
            _enum_value(membership.role),
            membership.created_at,
        ),
    )
    _commit(conn)
    return f"{membership.workspace_id}:{membership.user_id}"


def list_workspace_members(conn: sqlite3.Connection, workspace_id: str) -> list[dict[str, Any]]:
    return [
        {
            "workspace_id": row["workspace_id"],
            "user_id": row["user_id"],
            "email": row["email"],
            "display_name": row["display_name"],
            "role": row["role"],
            "created_at": row["created_at"],
        }
        for row in conn.execute(
            """
            SELECT workspace_memberships.*, saas_users.email, saas_users.display_name
            FROM workspace_memberships
            JOIN saas_users USING (user_id)
            WHERE workspace_id = ?
            ORDER BY workspace_memberships.created_at, user_id
            """,
            (workspace_id,),
        )
    ]


def save_brand_project(conn: sqlite3.Connection, project: BrandProject) -> str:
    conn.execute(
        """
        INSERT OR REPLACE INTO brand_projects(
            project_id, workspace_id, name, brand_name, status, owner_user_id, created_at, metadata_json
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            project.project_id,
            project.workspace_id,
            project.name,
            project.brand_name,
            project.status,
            project.owner_user_id,
            project.created_at,
            _json(project.metadata),
        ),
    )
    _commit(conn)
    return project.project_id


def load_brand_project(conn: sqlite3.Connection, *, workspace_id: str, project_id: str) -> BrandProject:
    return _project_from_row(
        _one(
            conn,
            "SELECT * FROM brand_projects WHERE workspace_id = ? AND project_id = ?",
            (workspace_id, project_id),
        )
    )


def list_brand_projects(conn: sqlite3.Connection, *, workspace_id: str) -> list[BrandProject]:
    return [
        _project_from_row(row)
        for row in conn.execute(
            "SELECT * FROM brand_projects WHERE workspace_id = ? ORDER BY created_at, project_id",
            (workspace_id,),
        )
    ]


def save_intake_response(conn: sqlite3.Connection, response: IntakeResponse) -> str:
    _require_project_scope(conn, response.workspace_id, response.project_id)
    conn.execute(
        """
        INSERT OR REPLACE INTO intake_responses(
            response_id, workspace_id, project_id, submitted_by_user_id, schema_version,
            answers_json, submitted_at, metadata_json
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            response.response_id,
            response.workspace_id,
            response.project_id,
            response.submitted_by_user_id,
            response.schema_version,
            _json(response.answers),
            response.submitted_at,
            _json(response.metadata),
        ),
    )
    _commit(conn)
    return response.response_id


def list_intake_responses(conn: sqlite3.Connection, *, workspace_id: str, project_id: str | None = None) -> list[IntakeResponse]:
    sql = "SELECT * FROM intake_responses WHERE workspace_id = ?"
    params: list[Any] = [workspace_id]
    if project_id is not None:
        sql += " AND project_id = ?"
        params.append(project_id)
    sql += " ORDER BY submitted_at, response_id"
    return [_intake_from_row(row) for row in conn.execute(sql, tuple(params))]


def save_action_queue_item(conn: sqlite3.Connection, item: ActionQueueItem) -> str:
    _require_project_scope(conn, item.workspace_id, item.project_id)
    conn.execute(
        """
        INSERT OR REPLACE INTO action_queue(
            queue_id, workspace_id, project_id, action_type, title, payload_json,
            status, priority, run_after, created_by_user_id, created_at, updated_at, metadata_json
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            item.queue_id,
            item.workspace_id,
            item.project_id,
            item.action_type,
            item.title,
            _json(item.payload),
            _enum_value(item.status),
            item.priority,
            item.run_after,
            item.created_by_user_id,
            item.created_at,
            item.updated_at,
            _json(item.metadata),
        ),
    )
    _commit(conn)
    return item.queue_id


def list_action_queue(
    conn: sqlite3.Connection,
    *,
    workspace_id: str,
    project_id: str | None = None,
    status: QueueStatus | str | None = None,
) -> list[ActionQueueItem]:
    sql = "SELECT * FROM action_queue WHERE workspace_id = ?"
    params: list[Any] = [workspace_id]
    if project_id is not None:
        sql += " AND project_id = ?"
        params.append(project_id)
    if status is not None:
        sql += " AND status = ?"
        params.append(_enum_value(status))
    sql += " ORDER BY priority, COALESCE(run_after, created_at), created_at, queue_id"
    return [_queue_from_row(row) for row in conn.execute(sql, tuple(params))]


def update_queue_status(
    conn: sqlite3.Connection,
    *,
    workspace_id: str,
    queue_id: str,
    status: QueueStatus | str,
) -> ActionQueueItem:
    updated_at = utc_now_iso()
    cur = conn.execute(
        "UPDATE action_queue SET status = ?, updated_at = ? WHERE workspace_id = ? AND queue_id = ?",
        (_enum_value(status), updated_at, workspace_id, queue_id),
    )
    if cur.rowcount == 0:
        raise KeyError(f"queue item not found in workspace: {queue_id}")
    _commit(conn)
    row = _one(conn, "SELECT * FROM action_queue WHERE workspace_id = ? AND queue_id = ?", (workspace_id, queue_id))
    return _queue_from_row(row)


def enqueue_content_experiment_runtime(
    conn: sqlite3.Connection,
    *,
    workspace_id: str,
    project_id: str,
    jobs: Sequence[ContentExperimentJob],
    retest_days: Sequence[int] = (7, 14, 30),
    created_by_user_id: str | None = None,
) -> dict[str, list[str]]:
    _require_project_scope(conn, workspace_id, project_id)
    _require_member(conn, workspace_id, created_by_user_id)
    queue_ids: list[str] = []
    scheduled_job_ids: list[str] = []
    with atomic(conn):
        for job in jobs:
            if job.workspace_id != workspace_id or job.project_id != project_id:
                raise ValueError(f"content experiment job is outside project scope: {job.job_id}")
            queue_ids.append(
                save_action_queue_item(
                    conn,
                    ActionQueueItem(
                        workspace_id=workspace_id,
                        project_id=project_id,
                        action_type="execute_content_experiment",
                        title=f"Execute content experiment {job.action_id}",
                        payload=job.to_dict(),
                        priority=job.priority,
                        created_by_user_id=created_by_user_id,
                        metadata={
                            "content_experiment_job_id": job.job_id,
                            "status_flow": list(CONTENT_EXPERIMENT_JOB_FLOW),
                        },
                    ),
                )
            )
        if jobs:
            for day in retest_days:
                scheduled_job_ids.append(
                    save_scheduled_job(
                        conn,
                        ScheduledJob(
                            workspace_id=workspace_id,
                            project_id=project_id,
                            job_type="retest_content_experiment",
                            cadence=f"day_{day}",
                            next_run_at=f"Day {day:02d}",
                            payload={
                                "day": day,
                                "content_experiment_job_ids": [job.job_id for job in jobs],
                                "action_ids": [job.action_id for job in jobs],
                                "evidence_required": [
                                    "same_platform_same_query_retest",
                                    "visibility_evidence",
                                    "citation_or_narrative_match",
                                    "attribution_level",
                                ],
                            },
                            created_by_user_id=created_by_user_id,
                            metadata={"source": "content_experiment_runtime"},
                        ),
                    )
                )
        save_audit_log(
            conn,
            AuditLogEntry(
                workspace_id=workspace_id,
                project_id=project_id,
                actor_user_id=created_by_user_id,
                event_type="content_experiment.runtime_enqueued",
                target_type="content_experiment_runtime",
                target_id=project_id,
                metadata={
                    "queue_count": len(queue_ids),
                    "scheduled_job_count": len(scheduled_job_ids),
                    "content_experiment_job_ids": [job.job_id for job in jobs],
                },
            ),
        )
    return {"queue_ids": queue_ids, "scheduled_job_ids": scheduled_job_ids}


def save_approval_request(conn: sqlite3.Connection, approval: ApprovalRequest) -> str:
    _require_project_scope(conn, approval.workspace_id, approval.project_id)
    conn.execute(
        """
        INSERT OR REPLACE INTO approval_requests(
            approval_id, workspace_id, project_id, subject_type, subject_id,
            requested_by_user_id, status, decided_by_user_id, decided_at,
            notes, created_at, metadata_json
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            approval.approval_id,
            approval.workspace_id,
            approval.project_id,
            approval.subject_type,
            approval.subject_id,
            approval.requested_by_user_id,
            _enum_value(approval.status),
            approval.decided_by_user_id,
            approval.decided_at,
            approval.notes,
            approval.created_at,
            _json(approval.metadata),
        ),
    )
    _commit(conn)
    return approval.approval_id


def decide_approval(
    conn: sqlite3.Connection,
    *,
    workspace_id: str,
    approval_id: str,
    status: ApprovalStatus | str,
    decided_by_user_id: str,
    notes: str = "",
) -> ApprovalRequest:
    status_value = _enum_value(status)
    if status_value == ApprovalStatus.PENDING.value:
        raise ValueError("approval decisions must be terminal")
    _require_member(conn, workspace_id, decided_by_user_id)
    decided_at = utc_now_iso()
    cur = conn.execute(
        """
        UPDATE approval_requests
        SET status = ?, decided_by_user_id = ?, decided_at = ?, notes = ?
        WHERE workspace_id = ? AND approval_id = ? AND status = ?
        """,
        (status_value, decided_by_user_id, decided_at, notes, workspace_id, approval_id, ApprovalStatus.PENDING.value),
    )
    if cur.rowcount == 0:
        raise KeyError(f"pending approval not found in workspace: {approval_id}")
    _commit(conn)
    row = _one(
        conn,
        "SELECT * FROM approval_requests WHERE workspace_id = ? AND approval_id = ?",
        (workspace_id, approval_id),
    )
    return _approval_from_row(row)


def list_approval_requests(
    conn: sqlite3.Connection,
    *,
    workspace_id: str,
    project_id: str | None = None,
    status: ApprovalStatus | str | None = None,
) -> list[ApprovalRequest]:
    sql = "SELECT * FROM approval_requests WHERE workspace_id = ?"
    params: list[Any] = [workspace_id]
    if project_id is not None:
        sql += " AND project_id = ?"
        params.append(project_id)
    if status is not None:
        sql += " AND status = ?"
        params.append(_enum_value(status))
    sql += " ORDER BY created_at, approval_id"
    return [_approval_from_row(row) for row in conn.execute(sql, tuple(params))]


def save_audit_log(conn: sqlite3.Connection, entry: AuditLogEntry) -> str:
    conn.execute(
        """
        INSERT INTO audit_logs(
            audit_id, workspace_id, project_id, actor_user_id, event_type,
            target_type, target_id, created_at, metadata_json
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            entry.audit_id,
            entry.workspace_id,
            entry.project_id,
            entry.actor_user_id,
            entry.event_type,
            entry.target_type,
            entry.target_id,
            entry.created_at,
            _json(entry.metadata),
        ),
    )
    _commit(conn)
    return entry.audit_id


def list_audit_logs(conn: sqlite3.Connection, *, workspace_id: str, project_id: str | None = None) -> list[AuditLogEntry]:
    sql = "SELECT * FROM audit_logs WHERE workspace_id = ?"
    params: list[Any] = [workspace_id]
    if project_id is not None:
        sql += " AND project_id = ?"
        params.append(project_id)
    sql += " ORDER BY created_at, audit_id"
    return [_audit_from_row(row) for row in conn.execute(sql, tuple(params))]


def save_password_credential(conn: sqlite3.Connection, credential: PasswordCredential) -> str:
    _require_user_exists(conn, credential.user_id)
    conn.execute(
        """
        INSERT OR REPLACE INTO user_credentials(user_id, password_hash, hash_version, created_at, rotated_at)
        VALUES (?, ?, ?, ?, ?)
        """,
        (
            credential.user_id,
            credential.password_hash,
            credential.hash_version,
            credential.created_at,
            credential.rotated_at,
        ),
    )
    _commit(conn)
    return credential.user_id


def load_password_credential(conn: sqlite3.Connection, user_id: str) -> PasswordCredential:
    return _credential_from_row(_one(conn, "SELECT * FROM user_credentials WHERE user_id = ?", (user_id,)))


def save_auth_session(conn: sqlite3.Connection, session: AuthSession) -> str:
    _require_user_exists(conn, session.user_id)
    conn.execute(
        """
        INSERT OR REPLACE INTO auth_sessions(
            session_id, user_id, token_hash, expires_at, created_at, revoked_at, metadata_json
        )
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            session.session_id,
            session.user_id,
            session.token_hash,
            session.expires_at,
            session.created_at,
            session.revoked_at,
            _json(session.metadata),
        ),
    )
    _commit(conn)
    return session.session_id


def load_auth_session_by_hash(conn: sqlite3.Connection, token_hash: str) -> AuthSession:
    return _session_from_row(_one(conn, "SELECT * FROM auth_sessions WHERE token_hash = ?", (token_hash,)))


def revoke_auth_session(conn: sqlite3.Connection, *, session_id: str) -> AuthSession:
    revoked_at = utc_now_iso()
    cur = conn.execute("UPDATE auth_sessions SET revoked_at = ? WHERE session_id = ?", (revoked_at, session_id))
    if cur.rowcount == 0:
        raise KeyError(f"auth session not found: {session_id}")
    _commit(conn)
    return _session_from_row(_one(conn, "SELECT * FROM auth_sessions WHERE session_id = ?", (session_id,)))


def save_secret_record(conn: sqlite3.Connection, secret: SecretRecord) -> str:
    _require_workspace_exists(conn, secret.workspace_id)
    if secret.project_id is not None:
        _require_project_scope(conn, secret.workspace_id, secret.project_id)
    conn.execute(
        """
        INSERT OR REPLACE INTO secret_records(
            secret_id, workspace_id, project_id, key_name, provider, secret_ref,
            secret_hash, redacted_value, created_by_user_id, created_at, rotated_at, metadata_json
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            secret.secret_id,
            secret.workspace_id,
            secret.project_id,
            secret.key_name,
            secret.provider,
            secret.secret_ref,
            secret.secret_hash,
            secret.redacted_value,
            secret.created_by_user_id,
            secret.created_at,
            secret.rotated_at,
            _json(secret.metadata),
        ),
    )
    _commit(conn)
    return secret.secret_id


def list_secret_records(conn: sqlite3.Connection, *, workspace_id: str, project_id: str | None = None) -> list[SecretRecord]:
    sql = "SELECT * FROM secret_records WHERE workspace_id = ?"
    params: list[Any] = [workspace_id]
    if project_id is not None:
        sql += " AND (project_id = ? OR project_id IS NULL)"
        params.append(project_id)
    sql += " ORDER BY provider, key_name, created_at"
    return [_secret_from_row(row) for row in conn.execute(sql, tuple(params))]


def save_scheduled_job(conn: sqlite3.Connection, job: ScheduledJob) -> str:
    _require_project_scope(conn, job.workspace_id, job.project_id)
    conn.execute(
        """
        INSERT OR REPLACE INTO scheduled_jobs(
            job_id, workspace_id, project_id, job_type, cadence, next_run_at,
            payload_json, status, created_by_user_id, created_at, updated_at, metadata_json
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            job.job_id,
            job.workspace_id,
            job.project_id,
            job.job_type,
            job.cadence,
            job.next_run_at,
            _json(job.payload),
            _enum_value(job.status),
            job.created_by_user_id,
            job.created_at,
            job.updated_at,
            _json(job.metadata),
        ),
    )
    _commit(conn)
    return job.job_id


def list_scheduled_jobs(
    conn: sqlite3.Connection,
    *,
    workspace_id: str,
    project_id: str | None = None,
    status: ScheduledJobStatus | str | None = None,
) -> list[ScheduledJob]:
    sql = "SELECT * FROM scheduled_jobs WHERE workspace_id = ?"
    params: list[Any] = [workspace_id]
    if project_id is not None:
        sql += " AND project_id = ?"
        params.append(project_id)
    if status is not None:
        sql += " AND status = ?"
        params.append(_enum_value(status))
    sql += " ORDER BY next_run_at, job_id"
    return [_job_from_row(row) for row in conn.execute(sql, tuple(params))]


def update_scheduled_job_status(
    conn: sqlite3.Connection,
    *,
    workspace_id: str,
    job_id: str,
    status: ScheduledJobStatus | str,
    next_run_at: str | None = None,
) -> ScheduledJob:
    updated_at = utc_now_iso()
    cur = conn.execute(
        """
        UPDATE scheduled_jobs
        SET status = ?, next_run_at = COALESCE(?, next_run_at), updated_at = ?
        WHERE workspace_id = ? AND job_id = ?
        """,
        (_enum_value(status), next_run_at, updated_at, workspace_id, job_id),
    )
    if cur.rowcount == 0:
        raise KeyError(f"scheduled job not found in workspace: {job_id}")
    _commit(conn)
    return _job_from_row(_one(conn, "SELECT * FROM scheduled_jobs WHERE workspace_id = ? AND job_id = ?", (workspace_id, job_id)))


def save_capture_artifact(conn: sqlite3.Connection, artifact: CaptureArtifact) -> str:
    _require_project_scope(conn, artifact.workspace_id, artifact.project_id)
    conn.execute(
        """
        INSERT OR REPLACE INTO capture_artifacts(
            artifact_id, workspace_id, project_id, capture_type, path, content_type,
            sha256, source_url, created_by_user_id, created_at, metadata_json
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            artifact.artifact_id,
            artifact.workspace_id,
            artifact.project_id,
            artifact.capture_type,
            artifact.path,
            artifact.content_type,
            artifact.sha256,
            artifact.source_url,
            artifact.created_by_user_id,
            artifact.created_at,
            _json(artifact.metadata),
        ),
    )
    _commit(conn)
    return artifact.artifact_id


def list_capture_artifacts(conn: sqlite3.Connection, *, workspace_id: str, project_id: str | None = None) -> list[CaptureArtifact]:
    sql = "SELECT * FROM capture_artifacts WHERE workspace_id = ?"
    params: list[Any] = [workspace_id]
    if project_id is not None:
        sql += " AND project_id = ?"
        params.append(project_id)
    sql += " ORDER BY created_at, artifact_id"
    return [_capture_from_row(row) for row in conn.execute(sql, tuple(params))]


def save_billing_account(conn: sqlite3.Connection, billing: BillingAccount) -> str:
    _require_workspace_exists(conn, billing.workspace_id)
    conn.execute(
        """
        INSERT OR REPLACE INTO billing_accounts(
            billing_id, workspace_id, plan_id, status, customer_ref,
            current_period_start, current_period_end, created_at, metadata_json
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            billing.billing_id,
            billing.workspace_id,
            billing.plan_id,
            billing.status,
            billing.customer_ref,
            billing.current_period_start,
            billing.current_period_end,
            billing.created_at,
            _json(billing.metadata),
        ),
    )
    _commit(conn)
    return billing.billing_id


def list_billing_accounts(conn: sqlite3.Connection, *, workspace_id: str) -> list[BillingAccount]:
    return [
        _billing_from_row(row)
        for row in conn.execute(
            "SELECT * FROM billing_accounts WHERE workspace_id = ? ORDER BY created_at, billing_id",
            (workspace_id,),
        )
    ]


def require_workspace_role(
    conn: sqlite3.Connection,
    *,
    workspace_id: str,
    user_id: str,
    allowed_roles: set[WorkspaceRole | str],
) -> None:
    allowed = {_enum_value(role) for role in allowed_roles}
    row = conn.execute(
        "SELECT role FROM workspace_memberships WHERE workspace_id = ? AND user_id = ?",
        (workspace_id, user_id),
    ).fetchone()
    if row is None or row["role"] not in allowed:
        raise PermissionError(f"user lacks required workspace role: {user_id}")


def _connection(database: str | Path | sqlite3.Connection) -> sqlite3.Connection:
    if isinstance(database, sqlite3.Connection):
        database.row_factory = sqlite3.Row
        database.execute("PRAGMA foreign_keys = ON")
        return database
    conn = sqlite3.connect(database)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def _commit(conn: sqlite3.Connection) -> None:
    if id(conn) not in _ATOMIC_CONNECTIONS:
        conn.commit()


def _one(conn: sqlite3.Connection, sql: str, params: tuple[Any, ...]) -> sqlite3.Row:
    row = conn.execute(sql, params).fetchone()
    if row is None:
        raise KeyError("row not found")
    return row


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True)


def _loads(raw: str | None, default: Any) -> Any:
    if raw is None:
        return default
    return json.loads(raw)


def _enum_value(value: Any) -> str:
    return value.value if hasattr(value, "value") else str(value)


def _slugify(value: str) -> str:
    slug = "-".join(value.lower().strip().split())
    return slug or "workspace"


def _require_project_scope(conn: sqlite3.Connection, workspace_id: str, project_id: str) -> None:
    row = conn.execute(
        "SELECT 1 FROM brand_projects WHERE workspace_id = ? AND project_id = ?",
        (workspace_id, project_id),
    ).fetchone()
    if row is None:
        raise ValueError(f"project does not belong to workspace: {project_id}")


def _require_member(conn: sqlite3.Connection, workspace_id: str, user_id: str | None) -> None:
    if user_id is None:
        return
    row = conn.execute(
        "SELECT 1 FROM workspace_memberships WHERE workspace_id = ? AND user_id = ?",
        (workspace_id, user_id),
    ).fetchone()
    if row is None:
        raise ValueError(f"user is not a member of workspace: {user_id}")


def _require_workspace_exists(conn: sqlite3.Connection, workspace_id: str) -> None:
    row = conn.execute("SELECT 1 FROM workspaces WHERE workspace_id = ?", (workspace_id,)).fetchone()
    if row is None:
        raise ValueError(f"workspace not found: {workspace_id}")


def _require_user_exists(conn: sqlite3.Connection, user_id: str) -> None:
    row = conn.execute("SELECT 1 FROM saas_users WHERE user_id = ?", (user_id,)).fetchone()
    if row is None:
        raise ValueError(f"user not found: {user_id}")


def _plan_from_row(row: sqlite3.Row) -> SubscriptionPlan:
    return SubscriptionPlan(
        plan_id=row["plan_id"],
        name=row["name"],
        interval=row["interval"],
        price_cents=row["price_cents"],
        currency=row["currency"],
        workspace_limit=row["workspace_limit"],
        project_limit=row["project_limit"],
        user_limit=row["user_limit"],
        action_limit=row["action_limit"],
        features=tuple(_loads(row["features_json"], [])),
        active=bool(row["active"]),
        created_at=row["created_at"],
        metadata=_loads(row["metadata_json"], {}),
    )


def _workspace_from_row(row: sqlite3.Row) -> Workspace:
    return Workspace(
        workspace_id=row["workspace_id"],
        name=row["name"],
        slug=row["slug"],
        subscription_plan_id=row["subscription_plan_id"],
        status=row["status"],
        created_at=row["created_at"],
        metadata=_loads(row["metadata_json"], {}),
    )


def _user_from_row(row: sqlite3.Row) -> SaaSUser:
    return SaaSUser(
        user_id=row["user_id"],
        email=row["email"],
        display_name=row["display_name"],
        status=row["status"],
        created_at=row["created_at"],
        metadata=_loads(row["metadata_json"], {}),
    )


def _project_from_row(row: sqlite3.Row) -> BrandProject:
    return BrandProject(
        project_id=row["project_id"],
        workspace_id=row["workspace_id"],
        name=row["name"],
        brand_name=row["brand_name"],
        status=row["status"],
        owner_user_id=row["owner_user_id"],
        created_at=row["created_at"],
        metadata=_loads(row["metadata_json"], {}),
    )


def _intake_from_row(row: sqlite3.Row) -> IntakeResponse:
    return IntakeResponse(
        response_id=row["response_id"],
        workspace_id=row["workspace_id"],
        project_id=row["project_id"],
        submitted_by_user_id=row["submitted_by_user_id"],
        schema_version=row["schema_version"],
        answers=_loads(row["answers_json"], {}),
        submitted_at=row["submitted_at"],
        metadata=_loads(row["metadata_json"], {}),
    )


def _queue_from_row(row: sqlite3.Row) -> ActionQueueItem:
    return ActionQueueItem(
        queue_id=row["queue_id"],
        workspace_id=row["workspace_id"],
        project_id=row["project_id"],
        action_type=row["action_type"],
        title=row["title"],
        payload=_loads(row["payload_json"], {}),
        status=QueueStatus(row["status"]),
        priority=row["priority"],
        run_after=row["run_after"],
        created_by_user_id=row["created_by_user_id"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
        metadata=_loads(row["metadata_json"], {}),
    )


def _approval_from_row(row: sqlite3.Row) -> ApprovalRequest:
    return ApprovalRequest(
        approval_id=row["approval_id"],
        workspace_id=row["workspace_id"],
        project_id=row["project_id"],
        subject_type=row["subject_type"],
        subject_id=row["subject_id"],
        requested_by_user_id=row["requested_by_user_id"],
        status=ApprovalStatus(row["status"]),
        decided_by_user_id=row["decided_by_user_id"],
        decided_at=row["decided_at"],
        notes=row["notes"],
        created_at=row["created_at"],
        metadata=_loads(row["metadata_json"], {}),
    )


def _audit_from_row(row: sqlite3.Row) -> AuditLogEntry:
    return AuditLogEntry(
        audit_id=row["audit_id"],
        workspace_id=row["workspace_id"],
        project_id=row["project_id"],
        actor_user_id=row["actor_user_id"],
        event_type=row["event_type"],
        target_type=row["target_type"],
        target_id=row["target_id"],
        created_at=row["created_at"],
        metadata=_loads(row["metadata_json"], {}),
    )


def _credential_from_row(row: sqlite3.Row) -> PasswordCredential:
    return PasswordCredential(
        user_id=row["user_id"],
        password_hash=row["password_hash"],
        hash_version=row["hash_version"],
        created_at=row["created_at"],
        rotated_at=row["rotated_at"],
    )


def _session_from_row(row: sqlite3.Row) -> AuthSession:
    return AuthSession(
        session_id=row["session_id"],
        user_id=row["user_id"],
        token_hash=row["token_hash"],
        expires_at=row["expires_at"],
        created_at=row["created_at"],
        revoked_at=row["revoked_at"],
        metadata=_loads(row["metadata_json"], {}),
    )


def _secret_from_row(row: sqlite3.Row) -> SecretRecord:
    return SecretRecord(
        secret_id=row["secret_id"],
        workspace_id=row["workspace_id"],
        project_id=row["project_id"],
        key_name=row["key_name"],
        provider=row["provider"],
        secret_ref=row["secret_ref"],
        secret_hash=row["secret_hash"],
        redacted_value=row["redacted_value"],
        created_by_user_id=row["created_by_user_id"],
        created_at=row["created_at"],
        rotated_at=row["rotated_at"],
        metadata=_loads(row["metadata_json"], {}),
    )


def _job_from_row(row: sqlite3.Row) -> ScheduledJob:
    return ScheduledJob(
        job_id=row["job_id"],
        workspace_id=row["workspace_id"],
        project_id=row["project_id"],
        job_type=row["job_type"],
        cadence=row["cadence"],
        next_run_at=row["next_run_at"],
        payload=_loads(row["payload_json"], {}),
        status=ScheduledJobStatus(row["status"]),
        created_by_user_id=row["created_by_user_id"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
        metadata=_loads(row["metadata_json"], {}),
    )


def _capture_from_row(row: sqlite3.Row) -> CaptureArtifact:
    return CaptureArtifact(
        artifact_id=row["artifact_id"],
        workspace_id=row["workspace_id"],
        project_id=row["project_id"],
        capture_type=row["capture_type"],
        path=row["path"],
        content_type=row["content_type"],
        sha256=row["sha256"],
        source_url=row["source_url"],
        created_by_user_id=row["created_by_user_id"],
        created_at=row["created_at"],
        metadata=_loads(row["metadata_json"], {}),
    )


def _billing_from_row(row: sqlite3.Row) -> BillingAccount:
    return BillingAccount(
        billing_id=row["billing_id"],
        workspace_id=row["workspace_id"],
        plan_id=row["plan_id"],
        status=row["status"],
        customer_ref=row["customer_ref"],
        current_period_start=row["current_period_start"],
        current_period_end=row["current_period_end"],
        created_at=row["created_at"],
        metadata=_loads(row["metadata_json"], {}),
    )
