"""Data models for the multi-tenant SaaS service layer."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Literal

from .models import new_id, utc_now_iso


class WorkspaceRole(str, Enum):
    OWNER = "owner"
    ADMIN = "admin"
    MEMBER = "member"
    VIEWER = "viewer"


class QueueStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    BLOCKED = "blocked"
    DONE = "done"
    CANCELED = "canceled"


class ApprovalStatus(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    CANCELED = "canceled"


class ScheduledJobStatus(str, Enum):
    ACTIVE = "active"
    PAUSED = "paused"
    RUNNING = "running"
    FAILED = "failed"
    DONE = "done"


SubscriptionInterval = Literal["monthly", "annual", "custom"]


@dataclass(frozen=True)
class SubscriptionPlan:
    plan_id: str
    name: str
    interval: SubscriptionInterval = "monthly"
    price_cents: int = 0
    currency: str = "USD"
    workspace_limit: int = 1
    project_limit: int = 3
    user_limit: int = 5
    action_limit: int = 100
    features: tuple[str, ...] = ()
    active: bool = True
    created_at: str = field(default_factory=utc_now_iso)
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.price_cents < 0:
            raise ValueError("subscription price cannot be negative")
        for value in (self.workspace_limit, self.project_limit, self.user_limit, self.action_limit):
            if value < 0:
                raise ValueError("subscription limits cannot be negative")


@dataclass(frozen=True)
class Workspace:
    name: str
    workspace_id: str = field(default_factory=lambda: new_id("ws"))
    slug: str = ""
    subscription_plan_id: str | None = None
    status: Literal["active", "suspended", "archived"] = "active"
    created_at: str = field(default_factory=utc_now_iso)
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class SaaSUser:
    email: str
    display_name: str
    user_id: str = field(default_factory=lambda: new_id("user"))
    status: Literal["active", "invited", "disabled"] = "active"
    created_at: str = field(default_factory=utc_now_iso)
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class WorkspaceMembership:
    workspace_id: str
    user_id: str
    role: WorkspaceRole = WorkspaceRole.MEMBER
    created_at: str = field(default_factory=utc_now_iso)


@dataclass(frozen=True)
class BrandProject:
    workspace_id: str
    name: str
    brand_name: str
    project_id: str = field(default_factory=lambda: new_id("saas_project"))
    status: Literal["active", "paused", "archived"] = "active"
    owner_user_id: str | None = None
    created_at: str = field(default_factory=utc_now_iso)
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class IntakeResponse:
    workspace_id: str
    project_id: str
    submitted_by_user_id: str
    answers: dict[str, Any]
    response_id: str = field(default_factory=lambda: new_id("intake"))
    schema_version: str = "v1"
    submitted_at: str = field(default_factory=utc_now_iso)
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ActionQueueItem:
    workspace_id: str
    project_id: str
    action_type: str
    title: str
    payload: dict[str, Any] = field(default_factory=dict)
    queue_id: str = field(default_factory=lambda: new_id("queue"))
    status: QueueStatus = QueueStatus.PENDING
    priority: int = 100
    run_after: str | None = None
    created_by_user_id: str | None = None
    created_at: str = field(default_factory=utc_now_iso)
    updated_at: str = field(default_factory=utc_now_iso)
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ApprovalRequest:
    workspace_id: str
    project_id: str
    subject_type: str
    subject_id: str
    requested_by_user_id: str
    approval_id: str = field(default_factory=lambda: new_id("approval"))
    status: ApprovalStatus = ApprovalStatus.PENDING
    decided_by_user_id: str | None = None
    decided_at: str | None = None
    notes: str = ""
    created_at: str = field(default_factory=utc_now_iso)
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class AuditLogEntry:
    workspace_id: str
    actor_user_id: str | None
    event_type: str
    target_type: str
    target_id: str
    audit_id: str = field(default_factory=lambda: new_id("audit"))
    project_id: str | None = None
    created_at: str = field(default_factory=utc_now_iso)
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class PasswordCredential:
    user_id: str
    password_hash: str
    hash_version: str = "pbkdf2_sha256_v1"
    created_at: str = field(default_factory=utc_now_iso)
    rotated_at: str | None = None


@dataclass(frozen=True)
class AuthSession:
    user_id: str
    token_hash: str
    expires_at: str
    session_id: str = field(default_factory=lambda: new_id("session"))
    created_at: str = field(default_factory=utc_now_iso)
    revoked_at: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class SecretRecord:
    workspace_id: str
    key_name: str
    provider: str
    secret_ref: str
    secret_id: str = field(default_factory=lambda: new_id("secret"))
    project_id: str | None = None
    secret_hash: str = ""
    redacted_value: str = ""
    created_by_user_id: str | None = None
    created_at: str = field(default_factory=utc_now_iso)
    rotated_at: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ScheduledJob:
    workspace_id: str
    project_id: str
    job_type: str
    cadence: str
    next_run_at: str
    payload: dict[str, Any] = field(default_factory=dict)
    job_id: str = field(default_factory=lambda: new_id("job"))
    status: ScheduledJobStatus = ScheduledJobStatus.ACTIVE
    created_by_user_id: str | None = None
    created_at: str = field(default_factory=utc_now_iso)
    updated_at: str = field(default_factory=utc_now_iso)
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class CaptureArtifact:
    workspace_id: str
    project_id: str
    capture_type: str
    path: str
    sha256: str
    artifact_id: str = field(default_factory=lambda: new_id("capture"))
    content_type: str = "application/octet-stream"
    source_url: str | None = None
    created_by_user_id: str | None = None
    created_at: str = field(default_factory=utc_now_iso)
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class BillingAccount:
    workspace_id: str
    plan_id: str
    status: Literal["trialing", "active", "past_due", "canceled"] = "trialing"
    billing_id: str = field(default_factory=lambda: new_id("billing"))
    customer_ref: str = ""
    current_period_start: str | None = None
    current_period_end: str | None = None
    created_at: str = field(default_factory=utc_now_iso)
    metadata: dict[str, Any] = field(default_factory=dict)
