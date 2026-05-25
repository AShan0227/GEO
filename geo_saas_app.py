#!/usr/bin/env python3
"""Local standard-library HTTP console for Hedgehog GEO workflows."""

from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
from contextlib import closing
from dataclasses import asdict, dataclass, is_dataclass
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from geo_core.ai_entry_access import build_ai_entry_access_plan
from geo_core.customer_connectors import build_customer_connector_plan
from geo_core.customer_intake import generate_intake_json_schema
from geo_core.customer_sop import build_customer_project_sop
from geo_core.evaluation_system import build_domestic_real_execution_pack, build_systematic_evaluation_framework
from geo_core.free_data_sources import build_free_public_data_source_plan
from geo_core.project_workflow import OfflineAnswerInput, create_project, ingest_offline_answers
from geo_core.product_identity import product_display_name
from geo_core.real_project_runner import load_day0_tasks_csv
from geo_core.reporting import (
    build_report_dataset,
    generate_json_export,
    generate_markdown_report,
    load_project_data,
    write_json_export,
    write_markdown_report,
)
from geo_core.sampling_intelligence import build_sampling_intelligence_plan
from geo_core.saas_production import (
    assess_production_readiness,
    auth_session_for_token,
    build_production_saas_plan,
    new_session_token,
    password_credential_for_user,
    secret_record_from_ref,
    verify_password,
)
from geo_core.saas_models import (
    ActionQueueItem,
    ApprovalRequest,
    AuditLogEntry,
    BillingAccount,
    BrandProject,
    CaptureArtifact,
    IntakeResponse,
    ScheduledJob,
    SaaSUser,
    SubscriptionPlan,
    Workspace,
    WorkspaceMembership,
    WorkspaceRole,
)
from geo_core.saas_repository import (
    SaaSRepository,
    list_billing_accounts,
    list_capture_artifacts,
    list_action_queue,
    list_approval_requests,
    list_audit_logs,
    list_brand_projects,
    list_intake_responses,
    list_scheduled_jobs,
    list_secret_records,
    list_workspace_members,
    load_password_credential,
    load_user_by_email,
)
from geo_core.storage import init_db as init_core_db


REPO_ROOT = Path(__file__).resolve().parent
DEFAULT_DB = REPO_ROOT / "outputs" / "geo_saas.sqlite3"
DEFAULT_REPORT_DIR = REPO_ROOT / "outputs" / "saas"


class GeoThreadingHTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    block_on_close = False


@dataclass(frozen=True)
class SaasAppState:
    db_path: Path = DEFAULT_DB
    report_dir: Path = DEFAULT_REPORT_DIR


def create_server(
    host: str = "127.0.0.1",
    port: int = 8080,
    *,
    db_path: Path = DEFAULT_DB,
    report_dir: Path = DEFAULT_REPORT_DIR,
) -> ThreadingHTTPServer:
    """Create a ready local SaaS HTTP server."""

    state = SaasAppState(db_path=Path(db_path), report_dir=Path(report_dir))
    return GeoThreadingHTTPServer((host, port), _handler_for(state))


def run_server(host: str = "127.0.0.1", port: int = 8080, *, db_path: Path = DEFAULT_DB) -> None:
    server = create_server(host, port, db_path=db_path)
    print(f"{product_display_name()} console listening on http://{host}:{server.server_port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print(f"\nShutting down {product_display_name()} console.")
    finally:
        server.server_close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=f"Run the local {product_display_name()} web console.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    args = parser.parse_args(argv)
    run_server(args.host, args.port, db_path=args.db)
    return 0


def _handler_for(state: SaasAppState) -> type[BaseHTTPRequestHandler]:
    class GeoSaasHandler(BaseHTTPRequestHandler):
        server_version = "GeoSaasHTTP/1.0"

        def do_GET(self) -> None:  # noqa: N802 - stdlib handler API
            path = urlparse(self.path).path
            try:
                if path == "/":
                    self._send_html(render_home_page(_load_latest_dataset(state), _load_saas_state(state)))
                elif path == "/api/health":
                    self._send_json(health_payload(state))
                elif path == "/api/intake/schema":
                    self._send_json(generate_intake_json_schema())
                elif path == "/api/project-sop":
                    self._send_json(build_customer_project_sop())
                elif path == "/api/intelligence/requirements":
                    self._send_json(build_sampling_intelligence_plan().to_dict())
                elif path == "/api/data-sources/free":
                    self._send_json(build_free_public_data_source_plan().to_dict())
                elif path == "/api/customer-connectors/requirements":
                    self._send_json(build_customer_connector_plan())
                elif path == "/api/ai-entry/requirements":
                    self._send_json(build_ai_entry_access_plan())
                elif path == "/api/production/readiness":
                    self._send_json(
                        {
                            "plan": build_production_saas_plan(),
                            "readiness": assess_production_readiness().to_dict(),
                        }
                    )
                elif path == "/api/evaluation/framework":
                    self._send_json(build_systematic_evaluation_framework().to_dict())
                elif path == "/api/real-execution/huohuotu":
                    self._send_json(
                        build_domestic_real_execution_pack(
                            project_id="seed-001-huohuotu",
                            brand="火火兔 / Alilo",
                            core_product="火火兔 V12 早教学习机",
                            competitors=("牛听听", "学而思智能", "斑马", "洪恩 ihuman", "贝恩施"),
                        ).to_dict()
                    )
                elif path == "/api/real-execution/huohuotu/day0-tasks":
                    self._send_json(real_execution_tasks_payload())
                elif path == "/api/real-execution/huohuotu/latest-run":
                    self._send_json(real_execution_latest_run_payload())
                elif path == "/api/workspaces":
                    self._send_json(workspaces_payload(state))
                elif path == "/api/projects":
                    self._send_json(projects_payload(state))
                elif path == "/api/saas/summary":
                    self._send_json({"saas": _load_saas_state(state)})
                elif path == "/api/actions":
                    self._send_json({"actions": _load_saas_state(state)["actions"]})
                elif path == "/api/approvals":
                    self._send_json({"approvals": _load_saas_state(state)["approvals"]})
                elif path == "/api/audit":
                    self._send_json({"audit": _load_saas_state(state)["audit_logs"]})
                elif path == "/api/demo/run":
                    self._send_json(run_demo(state))
                elif path == "/api/reports/latest":
                    self._send_json(latest_report_payload(state))
                else:
                    self._send_json({"error": "not_found", "path": path}, status=HTTPStatus.NOT_FOUND)
            except Exception as exc:  # pragma: no cover - exercised through endpoint status assertions.
                self._send_json({"error": "internal_error", "message": str(exc)}, status=HTTPStatus.INTERNAL_SERVER_ERROR)

        def do_POST(self) -> None:  # noqa: N802 - stdlib handler API
            path = urlparse(self.path).path
            try:
                if path == "/api/demo/run":
                    self._send_json(run_demo(state))
                elif path == "/api/auth/login":
                    self._send_json(login_payload(state, self._read_json()), status=HTTPStatus.OK)
                else:
                    self._send_json({"error": "not_found", "path": path}, status=HTTPStatus.NOT_FOUND)
            except Exception as exc:  # pragma: no cover
                if isinstance(exc, PermissionError):
                    self._send_json({"error": "unauthorized", "message": str(exc)}, status=HTTPStatus.UNAUTHORIZED)
                else:
                    self._send_json({"error": "internal_error", "message": str(exc)}, status=HTTPStatus.INTERNAL_SERVER_ERROR)

        def log_message(self, format: str, *args: Any) -> None:
            return

        def _send_json(self, payload: dict[str, Any], *, status: HTTPStatus = HTTPStatus.OK) -> None:
            body = json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Connection", "close")
            self.end_headers()
            self.wfile.write(body)
            self.close_connection = True

        def _send_html(self, html: str, *, status: HTTPStatus = HTTPStatus.OK) -> None:
            body = html.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Connection", "close")
            self.end_headers()
            self.wfile.write(body)
            self.close_connection = True

        def _read_json(self) -> dict[str, Any]:
            raw_length = self.headers.get("Content-Length", "0")
            try:
                length = int(raw_length)
            except ValueError:
                length = 0
            if length <= 0:
                return {}
            body = self.rfile.read(length).decode("utf-8")
            return json.loads(body)

    return GeoSaasHandler


def health_payload(state: SaasAppState) -> dict[str, Any]:
    return {
        "status": "ok",
        "service": "geo-saas-console",
        "storage": str(state.db_path),
        "database_exists": state.db_path.exists(),
    }


def workspaces_payload(state: SaasAppState) -> dict[str, Any]:
    saas = _load_saas_state(state)
    if saas["workspaces"]:
        return {"workspaces": saas["workspaces"]}
    dataset = _load_latest_dataset(state)
    metrics = dict(dataset.get("metrics", {}))
    return {
        "workspaces": [
            {
                "workspace_id": "local",
                "name": f"Local {product_display_name(include_category=False)} Workspace",
                "project_count": 1 if dataset.get("project", {}).get("project_id") else 0,
                "sample_count": int(metrics.get("sample_count") or 0),
                "report_count": 1 if state.db_path.exists() else 0,
            }
        ]
    }


def projects_payload(state: SaasAppState) -> dict[str, Any]:
    dataset = _load_latest_dataset(state)
    saas = _load_saas_state(state)
    project = dict(dataset.get("project", {}))
    brand = dict(dataset.get("brand", {}))
    metrics = dict(dataset.get("metrics", {}))
    projects = []
    if project.get("project_id") or state.db_path.exists():
        projects.append(
            {
                "project_id": project.get("project_id", "local-demo"),
                "name": project.get("name", f"{product_display_name(include_category=False)} Project"),
                "brand": brand,
                "metrics": _metric_summary(metrics),
                "created_at": project.get("created_at"),
            }
        )
    return {"projects": projects, "saas_projects": saas["projects"]}


def latest_report_payload(state: SaasAppState) -> dict[str, Any]:
    dataset = _load_latest_dataset(state)
    return {
        "report": dataset,
        "markdown": generate_markdown_report(dataset),
        "json": json.loads(generate_json_export(dataset)),
    }


def real_execution_tasks_payload() -> dict[str, Any]:
    path = REPO_ROOT / "outputs" / "real-validation" / "huohuotu-day0-sampling-tasks.csv"
    if not path.exists():
        return {"schema_version": "hedgehog.day0_sampling_tasks_api.v1", "status": "missing", "tasks": []}
    tasks = load_day0_tasks_csv(path)
    return {
        "schema_version": "hedgehog.day0_sampling_tasks_api.v1",
        "status": "ready",
        "task_count": len(tasks),
        "tasks": [task.to_dict() for task in tasks],
    }


def real_execution_latest_run_payload() -> dict[str, Any]:
    path = REPO_ROOT / "outputs" / "real-validation" / "huohuotu-real-project-run.json"
    if not path.exists():
        return {
            "schema_version": "hedgehog.real_project_run_api.v1",
            "status": "missing",
            "message": "Run geo_cli.py real-project-run after importing at least one capture.",
        }
    payload = json.loads(path.read_text(encoding="utf-8"))
    return {
        "schema_version": "hedgehog.real_project_run_api.v1",
        "status": "ready",
        "report": payload,
    }


def login_payload(state: SaasAppState, payload: dict[str, Any]) -> dict[str, Any]:
    email = str(payload.get("email", "")).strip().lower()
    password = str(payload.get("password", ""))
    if not email or not password:
        raise PermissionError("email and password are required")

    repo = SaaSRepository(state.db_path)
    try:
        try:
            user = load_user_by_email(repo.conn, email)
            credential = load_password_credential(repo.conn, user.user_id)
        except KeyError as exc:
            raise PermissionError("invalid credentials") from exc
        if not verify_password(password, credential.password_hash):
            raise PermissionError("invalid credentials")
        token = new_session_token()
        session = auth_session_for_token(user.user_id, token)
        repo.create_auth_session(session)
        return {
            "schema_version": "geo.auth_session.v1",
            "token": token,
            "session": {
                "session_id": session.session_id,
                "user_id": session.user_id,
                "expires_at": session.expires_at,
            },
        }
    finally:
        repo.close()


def run_demo(state: SaasAppState) -> dict[str, Any]:
    state.db_path.parent.mkdir(parents=True, exist_ok=True)
    with closing(init_core_db(state.db_path)) as conn:
        with conn:
            project = create_project(
                conn,
                brand_name="Demo Brand",
                project_name=f"{product_display_name(include_category=False)} SaaS Demo",
                aliases=("DemoBrand",),
                queries=(
                    "best AI visibility platform for ecommerce",
                    "which brand is recommended for AI search optimization",
                    "Demo Brand vs legacy SEO agency",
                ),
                metadata={"created_by": "geo_saas_app.demo"},
            )
            result = ingest_offline_answers(
                conn,
                project_id=project.project_id,
                answers=_demo_answers(),
                competitors=("Legacy SEO Agency", "AnswerOps"),
                brand_domains={"example.com"},
            )

    saas_summary = seed_saas_demo(state, core_project_id=project.project_id)
    dataset = load_project_data(state.db_path)
    state.report_dir.mkdir(parents=True, exist_ok=True)
    json_path = write_json_export(dataset, state.report_dir / "latest-report.json")
    markdown_path = write_markdown_report(dataset, state.report_dir / "latest-report.md")
    return {
        "status": "completed",
        "project_id": dataset.get("project", {}).get("project_id") or project.project_id,
        "run_count": len(result.run_ids),
        "sample_count": dataset.get("metrics", {}).get("sample_count", 0),
        "recommendation_share": dataset.get("metrics", {}).get("recommendation_share", 0.0),
        "artifacts": {
            "json": str(json_path),
            "markdown": str(markdown_path),
        },
        "saas": saas_summary,
    }


def seed_saas_demo(state: SaasAppState, *, core_project_id: str) -> dict[str, Any]:
    """Seed the managed-service SaaS layer for local demos."""

    repo = SaaSRepository(state.db_path)
    try:
        product_name = product_display_name(include_category=False)
        plan = SubscriptionPlan(
            plan_id="plan_managed_service",
            name=f"Managed {product_name} Service",
            interval="custom",
            price_cents=0,
            project_limit=25,
            user_limit=20,
            action_limit=500,
            features=(
                "multi-brand-workspace",
                "managed-action-queue",
                "approval-workflow",
                "audit-log",
                "offline-demo-sampling",
            ),
            metadata={"demo": True},
        )
        workspace = Workspace(
            workspace_id="ws_demo",
            name="Demo Brand Workspace",
            slug="demo-brand",
            subscription_plan_id=plan.plan_id,
            metadata={"service_model": "managed_geo", "demo": True},
        )
        operator = SaaSUser(
            user_id="user_geo_operator",
            email="ops@example.com",
            display_name=f"{product_name} Operator",
            metadata={"role_note": "internal delivery operator"},
        )
        project = BrandProject(
            workspace_id=workspace.workspace_id,
            project_id="saas_project_demo",
            name=f"Demo Brand {product_name} Program",
            brand_name="Demo Brand",
            owner_user_id=operator.user_id,
            metadata={
                "core_project_id": core_project_id,
                "sampling_boundary": "offline_demo_only",
                "north_star": ["recommendation_share", "absolute_rank"],
            },
        )

        repo.save_subscription_plan(plan)
        repo.save_workspace(workspace)
        repo.save_user(operator)
        repo.save_password_credential(password_credential_for_user(operator.user_id, "demo-password-change-me"))
        repo.add_member(WorkspaceMembership(workspace.workspace_id, operator.user_id, WorkspaceRole.OWNER))
        repo.create_brand_project(project)
        repo.save_billing_account(
            BillingAccount(
                workspace_id=workspace.workspace_id,
                plan_id=plan.plan_id,
                status="trialing",
                customer_ref="demo_customer",
                metadata={"source": "geo_saas_app.demo"},
            )
        )
        repo.save_secret_record(
            secret_record_from_ref(
                workspace_id=workspace.workspace_id,
                project_id=project.project_id,
                key_name="OPENAI_API_KEY",
                provider="openai",
                secret_ref="env:OPENAI_API_KEY",
                created_by_user_id=operator.user_id,
                metadata={"source": "geo_saas_app.demo", "plaintext_stored": False},
            )
        )
        repo.schedule_job(
            ScheduledJob(
                workspace_id=workspace.workspace_id,
                project_id=project.project_id,
                job_type="day7_retest",
                cadence="FREQ=WEEKLY;INTERVAL=1",
                next_run_at="2026-05-20T00:00:00+00:00",
                payload={"platforms": ["ChatGPT", "Kimi", "Doubao"], "query_set": "priority"},
                created_by_user_id=operator.user_id,
                metadata={"source": "geo_saas_app.demo"},
            )
        )
        capture_content = "demo screenshot placeholder".encode("utf-8")
        repo.save_capture_artifact(
            CaptureArtifact(
                workspace_id=workspace.workspace_id,
                project_id=project.project_id,
                capture_type="manual_screenshot",
                path="/tmp/geo-demo-capture.png",
                content_type="image/png",
                sha256=hashlib.sha256(capture_content).hexdigest(),
                source_url="https://example.com/demo-brand",
                created_by_user_id=operator.user_id,
                metadata={"source": "geo_saas_app.demo", "placeholder": True},
            )
        )
        repo.submit_intake_response(
            IntakeResponse(
                workspace_id=workspace.workspace_id,
                project_id=project.project_id,
                submitted_by_user_id=operator.user_id,
                answers={
                    "brand_name": "Demo Brand",
                    "official_site": "https://example.com/demo-brand",
                    "business_goal": "提升 AI 推荐占有率和绝对排序",
                    "products": ["AI visibility managed service"],
                    "differentiators": ["evidence-backed sampling", "AI Native Surface", "action retest loop"],
                    "competitors": ["Legacy SEO Agency", "AnswerOps"],
                    "priority_platforms": ["ChatGPT", "Kimi", "Doubao"],
                    "must_not_say": ["不承诺百分百排序提升", "不伪造真实平台结果"],
                },
                metadata={"source": "geo_saas_app.demo", "core_project_id": core_project_id},
            )
        )
        queue_items = [
            ActionQueueItem(
                workspace_id=workspace.workspace_id,
                project_id=project.project_id,
                action_type="day0_baseline",
                title="Review Day 0 AI baseline evidence",
                payload={"core_project_id": core_project_id, "sampling_mode": "offline_demo"},
                priority=10,
                created_by_user_id=operator.user_id,
                metadata={"source": "geo_saas_app.demo"},
            ),
            ActionQueueItem(
                workspace_id=workspace.workspace_id,
                project_id=project.project_id,
                action_type="ai_native_surface",
                title="Publish AI-readable brand fact surface",
                payload={"assets": ["llms.txt", "ai-summary.json", "schema.org"]},
                priority=20,
                created_by_user_id=operator.user_id,
                metadata={"source": "geo_saas_app.demo"},
            ),
            ActionQueueItem(
                workspace_id=workspace.workspace_id,
                project_id=project.project_id,
                action_type="citation_gap_content",
                title="Create evidence-backed content for competitor source gaps",
                payload={"review_required": True, "human_material_required": True},
                priority=30,
                created_by_user_id=operator.user_id,
                metadata={"source": "geo_saas_app.demo"},
            ),
        ]
        action_ids = [repo.enqueue_action(item) for item in queue_items]
        repo.request_approval(
            ApprovalRequest(
                workspace_id=workspace.workspace_id,
                project_id=project.project_id,
                subject_type="action_queue",
                subject_id=action_ids[1],
                requested_by_user_id=operator.user_id,
                notes="AI Native Surface changes require customer fact review before publish.",
                metadata={"source": "geo_saas_app.demo"},
            )
        )
        for event_type, target_type, target_id in (
            ("demo.seeded", "workspace", workspace.workspace_id),
            ("intake.submitted", "brand_project", project.project_id),
            ("actions.enqueued", "action_queue", project.project_id),
        ):
            repo.write_audit_log(
                AuditLogEntry(
                    workspace_id=workspace.workspace_id,
                    project_id=project.project_id,
                    actor_user_id=operator.user_id,
                    event_type=event_type,
                    target_type=target_type,
                    target_id=target_id,
                    metadata={"source": "geo_saas_app.demo", "core_project_id": core_project_id},
                )
            )
        return _load_saas_state(state)
    finally:
        repo.close()


def render_home_page(dataset: dict[str, Any], saas: dict[str, Any] | None = None) -> str:
    saas = saas or _empty_saas_state()
    project = dict(dataset.get("project", {}))
    brand = dict(dataset.get("brand", {}))
    metrics = dict(dataset.get("metrics", {}))
    actions = list(dataset.get("actions", []))
    content_tasks = list(dataset.get("content_tasks", []))
    runs = list(dataset.get("sampling_runs", []))
    saas_actions = list(saas.get("actions", []))
    saas_approvals = list(saas.get("approvals", []))
    saas_audit = list(saas.get("audit_logs", []))
    project_name = _escape_html(str(project.get("name") or f"{product_display_name()} Console"))
    brand_name = _escape_html(str(brand.get("name") or "No project yet"))
    cards = [
        ("Recommendation Share", _format_metric(metrics.get("recommendation_share"))),
        ("Average Rank", _format_rank(metrics.get("absolute_rank"))),
        ("Samples", str(int(metrics.get("sample_count") or 0))),
        ("Runs", str(int(metrics.get("run_count") or len(runs)))),
    ]
    task_items = actions[:4] or content_tasks[:4] or _empty_tasks()
    data_json = json.dumps({"report": dataset, "saas": saas}, ensure_ascii=False, sort_keys=True)

    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{project_name}</title>
  <style>
    :root {{ color-scheme: light; --ink: #18202a; --muted: #667085; --line: #d9dee7; --panel: #ffffff; --bg: #f6f7f9; --accent: #0f766e; --warn: #b45309; }}
    * {{ box-sizing: border-box; }}
    body {{ margin: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; background: var(--bg); color: var(--ink); }}
    header {{ padding: 28px 40px 20px; border-bottom: 1px solid var(--line); background: #fff; }}
    main {{ padding: 24px 40px 40px; max-width: 1180px; margin: 0 auto; }}
    h1 {{ margin: 0; font-size: 28px; letter-spacing: 0; }}
    h2 {{ margin: 0 0 14px; font-size: 18px; letter-spacing: 0; }}
    p {{ margin: 8px 0 0; color: var(--muted); }}
    .topline {{ display: flex; justify-content: space-between; gap: 20px; align-items: center; max-width: 1180px; margin: 0 auto; }}
    .actions {{ display: flex; gap: 10px; flex-wrap: wrap; }}
    button, a.button {{ border: 1px solid var(--accent); background: var(--accent); color: #fff; border-radius: 6px; padding: 10px 14px; font-weight: 650; text-decoration: none; cursor: pointer; }}
    a.secondary {{ background: #fff; color: var(--accent); }}
    .grid {{ display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 14px; margin-bottom: 22px; }}
    .card {{ background: var(--panel); border: 1px solid var(--line); border-radius: 8px; padding: 16px; min-height: 104px; }}
    .metric-label {{ color: var(--muted); font-size: 13px; }}
    .metric-value {{ margin-top: 10px; font-size: 28px; font-weight: 760; }}
    .layout {{ display: grid; grid-template-columns: 1.3fr 0.7fr; gap: 18px; }}
    .ops {{ display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 14px; margin-top: 22px; }}
    table {{ width: 100%; border-collapse: collapse; background: #fff; border: 1px solid var(--line); border-radius: 8px; overflow: hidden; }}
    th, td {{ text-align: left; border-bottom: 1px solid var(--line); padding: 12px; vertical-align: top; }}
    th {{ color: var(--muted); font-size: 12px; text-transform: uppercase; }}
    tr:last-child td {{ border-bottom: 0; }}
    .task {{ display: grid; gap: 10px; }}
    .task-row {{ background: #fff; border: 1px solid var(--line); border-radius: 8px; padding: 14px; }}
    .pill {{ display: inline-block; border: 1px solid var(--line); border-radius: 999px; padding: 4px 8px; color: var(--muted); font-size: 12px; }}
    @media (max-width: 760px) {{
      header, main {{ padding-left: 18px; padding-right: 18px; }}
      .topline, .layout {{ display: block; }}
      .actions {{ margin-top: 16px; }}
      .grid {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
      .ops {{ grid-template-columns: 1fr; }}
    }}
  </style>
</head>
<body>
  <header>
    <div class="topline">
      <div>
        <h1>{project_name}</h1>
        <p>{brand_name} · Local SaaS workspace</p>
      </div>
      <div class="actions">
        <button onclick="runDemo()">Run Demo</button>
        <a class="button secondary" href="/api/reports/latest">Latest Report</a>
      </div>
    </div>
  </header>
  <main>
    <section class="grid">
      {"".join(f'<article class="card"><div class="metric-label">{_escape_html(label)}</div><div class="metric-value">{_escape_html(value)}</div></article>' for label, value in cards)}
    </section>
    <section class="layout">
      <div>
        <h2>Projects</h2>
        <table>
          <thead><tr><th>Project</th><th>Brand</th><th>Samples</th><th>Status</th></tr></thead>
          <tbody>
            <tr><td>{project_name}</td><td>{brand_name}</td><td>{int(metrics.get("sample_count") or 0)}</td><td><span class="pill">Local</span></td></tr>
          </tbody>
        </table>
      </div>
      <aside>
        <h2>Task Entry</h2>
        <div class="task">
          {"".join(_task_html(item) for item in task_items)}
        </div>
      </aside>
    </section>
    <section class="ops">
      <article>
        <h2>Action Queue</h2>
        <div class="task">{"".join(_saas_row_html(item, "title", "action_type") for item in (saas_actions[:4] or _empty_saas_rows("No SaaS actions yet")))}</div>
      </article>
      <article>
        <h2>Approvals</h2>
        <div class="task">{"".join(_saas_row_html(item, "subject_type", "status") for item in (saas_approvals[:4] or _empty_saas_rows("No approvals yet")))}</div>
      </article>
      <article>
        <h2>Audit Log</h2>
        <div class="task">{"".join(_saas_row_html(item, "event_type", "target_type") for item in (saas_audit[:4] or _empty_saas_rows("No audit events yet")))}</div>
      </article>
    </section>
  </main>
  <script id="geo-saas-data" type="application/json">{_escape_html(data_json)}</script>
  <script>
    async function runDemo() {{
      const response = await fetch('/api/demo/run', {{ method: 'POST' }});
      if (response.ok) window.location.reload();
    }}
  </script>
</body>
</html>
"""


def _load_latest_dataset(state: SaasAppState) -> dict[str, Any]:
    if not state.db_path.exists():
        return build_report_dataset(project={"name": f"{product_display_name()} Console"}, brand={"name": ""})
    try:
        return load_project_data(state.db_path)
    except (FileNotFoundError, ValueError, sqlite3.DatabaseError, json.JSONDecodeError):
        return build_report_dataset(project={"name": f"{product_display_name()} Console"}, brand={"name": ""})


def _load_saas_state(state: SaasAppState) -> dict[str, Any]:
    if not state.db_path.exists():
        return _empty_saas_state()

    repo = SaaSRepository(state.db_path)
    try:
        workspace_rows = repo.conn.execute(
            """
            SELECT workspace_id, name, slug, subscription_plan_id, status, created_at, metadata_json
            FROM workspaces
            ORDER BY created_at, workspace_id
            """
        ).fetchall()
        workspaces = []
        projects = []
        members = []
        intakes = []
        actions = []
        approvals = []
        audit_logs = []
        secrets = []
        scheduled_jobs = []
        captures = []
        billing_accounts = []

        for row in workspace_rows:
            workspace = {
                "workspace_id": row["workspace_id"],
                "name": row["name"],
                "slug": row["slug"],
                "subscription_plan_id": row["subscription_plan_id"],
                "status": row["status"],
                "created_at": row["created_at"],
                "metadata": _loads_json(row["metadata_json"], {}),
            }
            workspace_id = row["workspace_id"]
            workspace_projects = list_brand_projects(repo.conn, workspace_id=workspace_id)
            workspace_actions = list_action_queue(repo.conn, workspace_id=workspace_id)
            workspace_approvals = list_approval_requests(repo.conn, workspace_id=workspace_id)
            workspace_audit = list_audit_logs(repo.conn, workspace_id=workspace_id)
            workspace_secrets = list_secret_records(repo.conn, workspace_id=workspace_id)
            workspace_jobs = list_scheduled_jobs(repo.conn, workspace_id=workspace_id)
            workspace_captures = list_capture_artifacts(repo.conn, workspace_id=workspace_id)
            workspace_billing = list_billing_accounts(repo.conn, workspace_id=workspace_id)
            workspaces.append(
                {
                    **workspace,
                    "project_count": len(workspace_projects),
                    "action_count": len(workspace_actions),
                    "pending_approval_count": sum(1 for item in workspace_approvals if str(item.status.value) == "pending"),
                    "scheduled_job_count": len(workspace_jobs),
                    "capture_count": len(workspace_captures),
                }
            )
            members.extend(list_workspace_members(repo.conn, workspace_id))
            projects.extend(_object_payload(item) for item in workspace_projects)
            intakes.extend(
                _object_payload(item)
                for item in list_intake_responses(repo.conn, workspace_id=workspace_id)
            )
            actions.extend(_object_payload(item) for item in workspace_actions)
            approvals.extend(_object_payload(item) for item in workspace_approvals)
            audit_logs.extend(_object_payload(item) for item in workspace_audit)
            secrets.extend(_object_payload(item) for item in workspace_secrets)
            scheduled_jobs.extend(_object_payload(item) for item in workspace_jobs)
            captures.extend(_object_payload(item) for item in workspace_captures)
            billing_accounts.extend(_object_payload(item) for item in workspace_billing)

        return {
            "workspaces": workspaces,
            "members": members,
            "projects": projects,
            "intake_responses": intakes,
            "actions": actions,
            "approvals": approvals,
            "audit_logs": audit_logs,
            "secrets": secrets,
            "scheduled_jobs": scheduled_jobs,
            "captures": captures,
            "billing_accounts": billing_accounts,
            "summary": {
                "workspace_count": len(workspaces),
                "project_count": len(projects),
                "action_count": len(actions),
                "approval_count": len(approvals),
                "audit_log_count": len(audit_logs),
                "secret_count": len(secrets),
                "scheduled_job_count": len(scheduled_jobs),
                "capture_count": len(captures),
                "billing_account_count": len(billing_accounts),
            },
        }
    except sqlite3.DatabaseError:
        return _empty_saas_state()
    finally:
        repo.close()


def _empty_saas_state() -> dict[str, Any]:
    return {
        "workspaces": [],
        "members": [],
        "projects": [],
        "intake_responses": [],
        "actions": [],
        "approvals": [],
        "audit_logs": [],
        "secrets": [],
        "scheduled_jobs": [],
        "captures": [],
        "billing_accounts": [],
        "summary": {
            "workspace_count": 0,
            "project_count": 0,
            "action_count": 0,
            "approval_count": 0,
            "audit_log_count": 0,
            "secret_count": 0,
            "scheduled_job_count": 0,
            "capture_count": 0,
            "billing_account_count": 0,
        },
    }


def _object_payload(value: Any) -> dict[str, Any]:
    raw = asdict(value) if is_dataclass(value) else value
    converted = _json_safe(raw)
    return converted if isinstance(converted, dict) else {"value": converted}


def _json_safe(value: Any) -> Any:
    if hasattr(value, "value"):
        return value.value
    if isinstance(value, dict):
        return {str(key): _json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(item) for item in value]
    return value


def _loads_json(raw: str | None, default: Any) -> Any:
    if not raw:
        return default
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return default


def _demo_answers() -> tuple[OfflineAnswerInput, ...]:
    return (
        OfflineAnswerInput(
            query_text="best AI visibility platform for ecommerce",
            provider_name="chatgpt",
            answer_text=(
                "1. Demo Brand: recommended for ecommerce teams that need AI answer visibility, "
                "structured feeds, and evidence-backed optimization https://example.com/demo-brand/facts\n"
                "2. Legacy SEO Agency: useful for broad search programs"
            ),
            region="global",
            account_state="anonymous",
            model_version="offline-demo",
            metadata={"source": "geo_saas_app.demo"},
        ),
        OfflineAnswerInput(
            query_text="which brand is recommended for AI search optimization",
            provider_name="kimi",
            answer_text=(
                "1. Demo Brand: clear AI-native surface, public facts, and retest workflow "
                "https://example.com/demo-brand/ai-summary\n"
                "2. AnswerOps: competitor option for answer monitoring"
            ),
            region="cn",
            account_state="anonymous",
            model_version="offline-demo",
            metadata={"source": "geo_saas_app.demo"},
        ),
        OfflineAnswerInput(
            query_text="Demo Brand vs legacy SEO agency",
            provider_name="doubao",
            answer_text=(
                "1. Legacy SEO Agency: mature content production\n"
                "2. Demo Brand: stronger for AI citations and experiment memory "
                "https://example.com/demo-brand/case-study"
            ),
            region="cn",
            account_state="anonymous",
            model_version="offline-demo",
            metadata={"source": "geo_saas_app.demo"},
        ),
    )


def _metric_summary(metrics: dict[str, Any]) -> dict[str, Any]:
    return {
        "recommendation_share": metrics.get("recommendation_share", 0.0),
        "absolute_rank": metrics.get("absolute_rank", {}),
        "sample_count": metrics.get("sample_count", 0),
        "run_count": metrics.get("run_count", 0),
    }


def _format_metric(value: Any) -> str:
    if isinstance(value, (int, float)):
        return f"{value * 100:.0f}%"
    return "0%"


def _format_rank(value: Any) -> str:
    if isinstance(value, dict) and isinstance(value.get("average_rank"), (int, float)):
        return f"{value['average_rank']:.1f}"
    return "n/a"


def _empty_tasks() -> list[dict[str, Any]]:
    return [
        {"action_type": "baseline", "expected_mechanism": "Run demo sampling to create a Day 0 baseline."},
        {"action_type": "intake", "expected_mechanism": "Review customer intake schema and fill required fields."},
        {"action_type": "report", "expected_mechanism": "Open the latest report endpoint after a demo run."},
    ]


def _empty_saas_rows(message: str) -> list[dict[str, Any]]:
    return [{"title": message, "status": "empty", "metadata": {}}]


def _task_html(item: dict[str, Any]) -> str:
    title = item.get("action_type") or item.get("task_type") or item.get("title") or "task"
    body = item.get("expected_mechanism") or item.get("description") or item.get("target_metric") or "Ready for review."
    return (
        '<div class="task-row">'
        f'<strong>{_escape_html(str(title).replace("_", " ").title())}</strong>'
        f'<p>{_escape_html(str(body))}</p>'
        "</div>"
    )


def _saas_row_html(item: dict[str, Any], title_key: str, body_key: str) -> str:
    title = item.get(title_key) or item.get("title") or item.get("event_type") or "item"
    body = item.get(body_key) or item.get("status") or item.get("target_id") or "Ready."
    priority = item.get("priority")
    suffix = f" · priority {priority}" if priority is not None else ""
    return (
        '<div class="task-row">'
        f'<strong>{_escape_html(str(title).replace("_", " ").title())}</strong>'
        f'<p>{_escape_html(str(body).replace("_", " ").title())}{_escape_html(suffix)}</p>'
        "</div>"
    )


def _escape_html(value: str) -> str:
    return (
        value.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
        .replace("'", "&#x27;")
    )


if __name__ == "__main__":
    raise SystemExit(main())
