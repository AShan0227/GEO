import sqlite3
import unittest

from geo_core.saas_runtime import build_content_experiment_jobs
from geo_core.saas_models import (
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
from geo_core.saas_repository import (
    SaaSRepository,
    decide_approval,
    enqueue_content_experiment_runtime,
    init_saas_db,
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
    list_workspaces_for_user,
    load_auth_session_by_hash,
    load_brand_project,
    load_password_credential,
    load_subscription_plan,
    load_user,
    load_workspace,
    require_workspace_role,
    revoke_auth_session,
    update_queue_status,
    update_scheduled_job_status,
)


class SaaSRepositoryTest(unittest.TestCase):
    def setUp(self):
        self.repo = SaaSRepository(sqlite3.connect(":memory:"))
        self.conn = self.repo.conn

    def tearDown(self):
        self.repo.close()

    def test_schema_contains_required_saas_tables(self):
        tables = {
            row["name"]
            for row in self.conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            )
        }

        self.assertTrue(
            {
                "subscription_plans",
                "workspaces",
                "saas_users",
                "workspace_memberships",
                "brand_projects",
                "intake_responses",
                "action_queue",
                "approval_requests",
                "audit_logs",
                "user_credentials",
                "auth_sessions",
                "secret_records",
                "scheduled_jobs",
                "capture_artifacts",
                "billing_accounts",
            }.issubset(tables)
        )

    def test_subscription_workspace_user_and_membership_round_trip(self):
        plan = SubscriptionPlan(
            plan_id="plan_growth",
            name="Growth",
            price_cents=9900,
            project_limit=10,
            user_limit=20,
            features=("multi-brand", "approval-workflow"),
        )
        workspace = Workspace(
            workspace_id="ws_alpha",
            name="Alpha Workspace",
            subscription_plan_id=plan.plan_id,
            metadata={"region": "US"},
        )
        user = SaaSUser(user_id="user_owner", email="OWNER@EXAMPLE.COM", display_name="Owner")

        self.repo.save_subscription_plan(plan)
        self.repo.save_workspace(workspace)
        self.repo.save_user(user)
        self.repo.add_member(
            WorkspaceMembership(workspace.workspace_id, user.user_id, WorkspaceRole.OWNER)
        )

        self.assertEqual(load_subscription_plan(self.conn, plan.plan_id).features, plan.features)
        self.assertEqual(load_workspace(self.conn, workspace.workspace_id).slug, "alpha-workspace")
        self.assertEqual(load_user(self.conn, user.user_id).email, "owner@example.com")
        self.assertEqual(list_workspace_members(self.conn, workspace.workspace_id)[0]["role"], "owner")
        self.assertEqual(list_workspaces_for_user(self.conn, user.user_id)[0].workspace_id, "ws_alpha")

    def test_brand_project_and_intake_are_scoped_to_workspace(self):
        owner = self._seed_workspace("ws_alpha")
        other_owner = self._seed_workspace("ws_beta")
        project = BrandProject(
            workspace_id="ws_alpha",
            project_id="saas_project_alpha",
            name="Alpha GEO",
            brand_name="Alpha",
            owner_user_id=owner.user_id,
            metadata={"market": "B2B"},
        )
        self.repo.create_brand_project(project)

        response = IntakeResponse(
            workspace_id="ws_alpha",
            project_id=project.project_id,
            submitted_by_user_id=owner.user_id,
            answers={"brand_url": "https://alpha.example", "competitors": ["Beta"]},
        )
        self.repo.submit_intake_response(response)

        self.assertEqual(load_brand_project(self.conn, workspace_id="ws_alpha", project_id=project.project_id).brand_name, "Alpha")
        self.assertEqual(list_brand_projects(self.conn, workspace_id="ws_alpha")[0].project_id, project.project_id)
        self.assertEqual(list_brand_projects(self.conn, workspace_id="ws_beta"), [])
        self.assertEqual(list_intake_responses(self.conn, workspace_id="ws_alpha")[0].answers["competitors"], ["Beta"])

        with self.assertRaises(ValueError):
            self.repo.submit_intake_response(
                IntakeResponse(
                    workspace_id="ws_beta",
                    project_id=project.project_id,
                    submitted_by_user_id=other_owner.user_id,
                    answers={"brand_url": "https://beta.example"},
                )
            )

    def test_queue_approval_and_audit_flow(self):
        owner = self._seed_workspace("ws_alpha")
        project = BrandProject(
            workspace_id="ws_alpha",
            project_id="saas_project_alpha",
            name="Alpha GEO",
            brand_name="Alpha",
            owner_user_id=owner.user_id,
        )
        self.repo.create_brand_project(project)

        queue_item = ActionQueueItem(
            workspace_id="ws_alpha",
            project_id=project.project_id,
            action_type="publish_fact_sheet",
            title="Publish public fact sheet",
            payload={"path": "public-fact-sheet.md"},
            priority=5,
            created_by_user_id=owner.user_id,
        )
        self.repo.enqueue_action(queue_item)
        updated = update_queue_status(
            self.conn,
            workspace_id="ws_alpha",
            queue_id=queue_item.queue_id,
            status=QueueStatus.RUNNING,
        )

        approval = ApprovalRequest(
            workspace_id="ws_alpha",
            project_id=project.project_id,
            subject_type="action_queue",
            subject_id=queue_item.queue_id,
            requested_by_user_id=owner.user_id,
        )
        self.repo.request_approval(approval)
        decided = decide_approval(
            self.conn,
            workspace_id="ws_alpha",
            approval_id=approval.approval_id,
            status=ApprovalStatus.APPROVED,
            decided_by_user_id=owner.user_id,
            notes="Ready to publish.",
        )

        self.repo.write_audit_log(
            AuditLogEntry(
                workspace_id="ws_alpha",
                project_id=project.project_id,
                actor_user_id=owner.user_id,
                event_type="approval.approved",
                target_type="approval",
                target_id=approval.approval_id,
                metadata={"queue_id": queue_item.queue_id},
            )
        )

        self.assertEqual(updated.status, QueueStatus.RUNNING)
        self.assertEqual(list_action_queue(self.conn, workspace_id="ws_alpha")[0].payload["path"], "public-fact-sheet.md")
        self.assertEqual(decided.status, ApprovalStatus.APPROVED)
        self.assertEqual(list_approval_requests(self.conn, workspace_id="ws_alpha")[0].notes, "Ready to publish.")
        self.assertEqual(list_audit_logs(self.conn, workspace_id="ws_alpha")[0].event_type, "approval.approved")

    def test_member_checks_reject_cross_workspace_actor(self):
        owner = self._seed_workspace("ws_alpha")
        outsider = self._seed_workspace("ws_beta")
        project = BrandProject(
            workspace_id="ws_alpha",
            project_id="saas_project_alpha",
            name="Alpha GEO",
            brand_name="Alpha",
            owner_user_id=owner.user_id,
        )
        self.repo.create_brand_project(project)

        with self.assertRaises(ValueError):
            self.repo.enqueue_action(
                ActionQueueItem(
                    workspace_id="ws_alpha",
                    project_id=project.project_id,
                    action_type="diagnose",
                    title="Run diagnosis",
                    created_by_user_id=outsider.user_id,
                )
            )

    def test_content_experiment_runtime_enqueues_actions_and_retest_jobs(self):
        owner = self._seed_workspace("ws_alpha")
        project = BrandProject(
            workspace_id="ws_alpha",
            project_id="saas_project_alpha",
            name="Alpha GEO",
            brand_name="Alpha",
            owner_user_id=owner.user_id,
        )
        self.repo.create_brand_project(project)
        jobs = build_content_experiment_jobs(
            workspace_id="ws_alpha",
            project_id=project.project_id,
            actions=(
                {
                    "action_id": "content_001",
                    "brand": "Alpha",
                    "hypothesis": "Category page should lift AI recommendation share.",
                    "query_family": "category_share",
                    "platform_target": "doubao",
                    "content_type": "category_page",
                    "channel": "owned_site",
                    "variables_under_test": ["category_fit"],
                },
            ),
        )

        result = enqueue_content_experiment_runtime(
            self.conn,
            workspace_id="ws_alpha",
            project_id=project.project_id,
            jobs=jobs,
            retest_days=(7, 14),
            created_by_user_id=owner.user_id,
        )

        queue = list_action_queue(self.conn, workspace_id="ws_alpha", project_id=project.project_id)
        schedules = list_scheduled_jobs(self.conn, workspace_id="ws_alpha", project_id=project.project_id)
        audits = list_audit_logs(self.conn, workspace_id="ws_alpha", project_id=project.project_id)
        self.assertEqual(len(result["queue_ids"]), 1)
        self.assertEqual(len(result["scheduled_job_ids"]), 2)
        self.assertEqual(queue[0].action_type, "execute_content_experiment")
        self.assertEqual(queue[0].payload["action_id"], "content_001")
        self.assertEqual([job.cadence for job in schedules], ["day_7", "day_14"])
        self.assertEqual(audits[0].event_type, "content_experiment.runtime_enqueued")

    def test_production_auth_secret_jobs_captures_and_billing_round_trip(self):
        owner = self._seed_workspace("ws_alpha")
        plan = SubscriptionPlan(plan_id="plan_prod", name="Prod", price_cents=10000)
        self.repo.save_subscription_plan(plan)
        project = BrandProject(
            workspace_id="ws_alpha",
            project_id="saas_project_alpha",
            name="Alpha GEO",
            brand_name="Alpha",
            owner_user_id=owner.user_id,
        )
        self.repo.create_brand_project(project)

        credential = PasswordCredential(user_id=owner.user_id, password_hash="hash")
        session = AuthSession(user_id=owner.user_id, token_hash="token_hash", expires_at="2030-01-01T00:00:00+00:00")
        secret = SecretRecord(
            workspace_id="ws_alpha",
            project_id=project.project_id,
            key_name="OPENAI_API_KEY",
            provider="openai",
            secret_ref="env:OPENAI_API_KEY",
            secret_hash="fingerprint",
            redacted_value="ref:env:OPENAI_API_KEY",
            created_by_user_id=owner.user_id,
        )
        job = ScheduledJob(
            workspace_id="ws_alpha",
            project_id=project.project_id,
            job_type="day7_retest",
            cadence="FREQ=WEEKLY;INTERVAL=1",
            next_run_at="2030-01-01T00:00:00+00:00",
            created_by_user_id=owner.user_id,
        )
        capture = CaptureArtifact(
            workspace_id="ws_alpha",
            project_id=project.project_id,
            capture_type="screenshot",
            path="/tmp/capture.png",
            content_type="image/png",
            sha256="abc123",
            created_by_user_id=owner.user_id,
        )
        billing = BillingAccount(workspace_id="ws_alpha", plan_id=plan.plan_id, status="active", customer_ref="cus_123")

        self.repo.save_password_credential(credential)
        self.repo.create_auth_session(session)
        self.repo.save_secret_record(secret)
        self.repo.schedule_job(job)
        self.repo.save_capture_artifact(capture)
        self.repo.save_billing_account(billing)

        self.assertEqual(load_password_credential(self.conn, owner.user_id).password_hash, "hash")
        self.assertEqual(load_auth_session_by_hash(self.conn, "token_hash").user_id, owner.user_id)
        self.assertEqual(revoke_auth_session(self.conn, session_id=session.session_id).revoked_at is not None, True)
        self.assertEqual(list_secret_records(self.conn, workspace_id="ws_alpha")[0].secret_ref, "env:OPENAI_API_KEY")
        self.assertEqual(list_scheduled_jobs(self.conn, workspace_id="ws_alpha")[0].job_type, "day7_retest")
        updated_job = update_scheduled_job_status(
            self.conn,
            workspace_id="ws_alpha",
            job_id=job.job_id,
            status=ScheduledJobStatus.PAUSED,
        )
        self.assertEqual(updated_job.status, ScheduledJobStatus.PAUSED)
        self.assertEqual(list_capture_artifacts(self.conn, workspace_id="ws_alpha")[0].sha256, "abc123")
        self.assertEqual(list_billing_accounts(self.conn, workspace_id="ws_alpha")[0].customer_ref, "cus_123")
        require_workspace_role(self.conn, workspace_id="ws_alpha", user_id=owner.user_id, allowed_roles={WorkspaceRole.OWNER})
        with self.assertRaises(PermissionError):
            require_workspace_role(self.conn, workspace_id="ws_alpha", user_id=owner.user_id, allowed_roles={WorkspaceRole.VIEWER})

    def test_init_accepts_path_or_connection(self):
        conn = init_saas_db(sqlite3.connect(":memory:"))
        try:
            version = conn.execute(
                "SELECT value FROM saas_schema_meta WHERE key = 'schema_version'"
            ).fetchone()["value"]
            self.assertEqual(version, "1")
        finally:
            conn.close()

    def _seed_workspace(self, workspace_id):
        user = SaaSUser(
            user_id=f"user_{workspace_id}",
            email=f"{workspace_id}@example.com",
            display_name=workspace_id,
        )
        self.repo.save_workspace(Workspace(workspace_id=workspace_id, name=workspace_id))
        self.repo.save_user(user)
        self.repo.add_member(WorkspaceMembership(workspace_id, user.user_id, WorkspaceRole.OWNER))
        return user


if __name__ == "__main__":
    unittest.main()
