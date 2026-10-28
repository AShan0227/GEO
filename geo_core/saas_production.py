"""Production-oriented SaaS primitives for auth, secrets, jobs, captures, and billing."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Literal

from .saas_models import AuthSession, PasswordCredential, SecretRecord


ReadinessStatus = Literal["ready", "partial", "blocked"]


@dataclass(frozen=True)
class ProductionCapability:
    capability_id: str
    name: str
    purpose: str
    implemented_by: tuple[str, ...]
    remaining_external_dependency: tuple[str, ...] = ()


@dataclass(frozen=True)
class ProductionReadinessItem:
    capability_id: str
    status: ReadinessStatus
    reason: str


@dataclass(frozen=True)
class ProductionReadinessReport:
    schema_version: str
    status: ReadinessStatus
    ready_count: int
    partial_count: int
    blocked_count: int
    items: tuple[ProductionReadinessItem, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "status": self.status,
            "ready_count": self.ready_count,
            "partial_count": self.partial_count,
            "blocked_count": self.blocked_count,
            "items": [asdict(item) for item in self.items],
        }


PRODUCTION_CAPABILITIES: tuple[ProductionCapability, ...] = (
    ProductionCapability(
        "user_auth",
        "用户登录与会话",
        "PBKDF2 password hashing plus token-hash sessions; raw tokens are never stored.",
        ("PasswordCredential", "AuthSession", "hash_password", "verify_password", "hash_session_token"),
        ("email/SMS verification provider", "password reset email provider"),
    ),
    ProductionCapability(
        "tenant_isolation",
        "租户隔离",
        "Every business object is scoped by workspace_id and project_id; cross-workspace writes are rejected.",
        ("Workspace", "WorkspaceMembership", "BrandProject", "require_workspace_role"),
    ),
    ProductionCapability(
        "secret_management",
        "密钥管理",
        "API keys are represented as external env/KMS references plus fingerprint and redacted preview; plaintext is not persisted.",
        ("SecretRecord", "secret_record_from_ref", "fingerprint_secret", "redact_secret"),
        ("production KMS or cloud secret manager",),
    ),
    ProductionCapability(
        "task_queue",
        "任务队列",
        "Execution tasks are queued per workspace/project with status, priority, run_after, payload, and auditability.",
        ("ActionQueueItem", "QueueStatus", "list_action_queue", "update_queue_status"),
        ("worker runtime",),
    ),
    ProductionCapability(
        "scheduled_retests",
        "定时复测",
        "Retest jobs are persisted with cadence, next_run_at, status, payload, and tenant scope.",
        ("ScheduledJob", "ScheduledJobStatus", "save_scheduled_job", "update_scheduled_job_status"),
        ("scheduler process",),
    ),
    ProductionCapability(
        "capture_storage",
        "采样截图/证据资产",
        "Screenshot and raw capture metadata are stored with path, content type, sha256, source URL, and project scope.",
        ("CaptureArtifact", "save_capture_artifact", "list_capture_artifacts"),
        ("object storage bucket",),
    ),
    ProductionCapability(
        "audit_log",
        "审计日志",
        "Customer-visible and risky operations write immutable audit log entries.",
        ("AuditLogEntry", "save_audit_log", "list_audit_logs"),
    ),
    ProductionCapability(
        "rbac",
        "权限系统",
        "Workspace roles gate sensitive operations; owner/admin/member/viewer are explicit roles.",
        ("WorkspaceRole", "WorkspaceMembership", "require_workspace_role"),
    ),
    ProductionCapability(
        "billing",
        "计费",
        "Plans and billing accounts are persisted and can be linked to an external payment provider customer id.",
        ("SubscriptionPlan", "BillingAccount", "save_billing_account", "list_billing_accounts"),
        ("Stripe/LemonSqueezy/Paddle or domestic payment provider",),
    ),
)


def hash_password(password: str, *, salt: bytes | None = None, iterations: int = 210_000) -> str:
    if len(password) < 8:
        raise ValueError("password must be at least 8 characters")
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return "pbkdf2_sha256${iterations}${salt}${digest}".format(
        iterations=iterations,
        salt=base64.urlsafe_b64encode(salt).decode("ascii"),
        digest=base64.urlsafe_b64encode(digest).decode("ascii"),
    )


def verify_password(password: str, encoded: str) -> bool:
    try:
        algorithm, iterations_raw, salt_raw, digest_raw = encoded.split("$", 3)
        if algorithm != "pbkdf2_sha256":
            return False
        iterations = int(iterations_raw)
        salt = base64.urlsafe_b64decode(salt_raw.encode("ascii"))
        expected = base64.urlsafe_b64decode(digest_raw.encode("ascii"))
    except Exception:
        return False
    actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return hmac.compare_digest(actual, expected)


def password_credential_for_user(user_id: str, password: str) -> PasswordCredential:
    return PasswordCredential(user_id=user_id, password_hash=hash_password(password))


def new_session_token() -> str:
    return secrets.token_urlsafe(32)


def hash_session_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def auth_session_for_token(user_id: str, token: str, *, ttl_hours: int = 12) -> AuthSession:
    expires_at = (datetime.now(timezone.utc) + timedelta(hours=ttl_hours)).replace(microsecond=0).isoformat()
    return AuthSession(user_id=user_id, token_hash=hash_session_token(token), expires_at=expires_at)


def redact_secret(value: str) -> str:
    if not value:
        return ""
    if len(value) <= 8:
        return "*" * len(value)
    return f"{value[:4]}...{value[-4:]}"


def fingerprint_secret(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def secret_record_from_ref(
    *,
    workspace_id: str,
    key_name: str,
    provider: str,
    secret_ref: str,
    project_id: str | None = None,
    created_by_user_id: str | None = None,
    secret_value_for_fingerprint: str = "",
    metadata: dict[str, Any] | None = None,
) -> SecretRecord:
    return SecretRecord(
        workspace_id=workspace_id,
        project_id=project_id,
        key_name=key_name,
        provider=provider,
        secret_ref=secret_ref,
        secret_hash=fingerprint_secret(secret_value_for_fingerprint) if secret_value_for_fingerprint else "",
        redacted_value=redact_secret(secret_value_for_fingerprint) if secret_value_for_fingerprint else f"ref:{secret_ref}",
        created_by_user_id=created_by_user_id,
        metadata=metadata or {},
    )


def build_production_saas_plan() -> dict[str, Any]:
    return {
        "schema_version": "geo.production_saas.v1",
        "principle": (
            "Production SaaS must separate tenants, never store raw API keys, persist every task/retest/capture/audit event, "
            "and integrate external identity, KMS, workers, storage, and billing before public launch."
        ),
        "capabilities": [asdict(item) for item in PRODUCTION_CAPABILITIES],
    }


def assess_production_readiness(configured_external: set[str] | None = None) -> ProductionReadinessReport:
    configured_external = configured_external or set()
    items: list[ProductionReadinessItem] = []
    for capability in PRODUCTION_CAPABILITIES:
        missing_external = [item for item in capability.remaining_external_dependency if item not in configured_external]
        if not missing_external:
            status: ReadinessStatus = "ready"
            reason = "local implementation and external dependency ready"
        elif capability.capability_id in {"user_auth", "secret_management", "task_queue", "scheduled_retests", "capture_storage", "billing"}:
            status = "partial"
            reason = "local implementation ready; external dependency pending: " + ", ".join(missing_external)
        else:
            status = "ready"
            reason = "local implementation ready"
        items.append(ProductionReadinessItem(capability.capability_id, status, reason))

    ready_count = sum(1 for item in items if item.status == "ready")
    partial_count = sum(1 for item in items if item.status == "partial")
    blocked_count = sum(1 for item in items if item.status == "blocked")
    status: ReadinessStatus = "blocked" if blocked_count else ("partial" if partial_count else "ready")
    return ProductionReadinessReport("geo.production_saas_readiness.v1", status, ready_count, partial_count, blocked_count, tuple(items))


def generate_production_saas_json() -> str:
    return json.dumps(build_production_saas_plan(), ensure_ascii=False, indent=2, sort_keys=True) + "\n"
