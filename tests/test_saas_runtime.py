import unittest

from geo_core.content_experiment import ContentExperimentAction
from geo_core.saas_runtime import (
    advance_content_experiment_job,
    build_content_experiment_jobs,
    build_project_runtime_state,
)


class SaaSRuntimeTest(unittest.TestCase):
    def test_build_project_runtime_state_creates_tasks_and_retest_schedules(self):
        state = build_project_runtime_state(
            workspace_id="ws1",
            project_id="p1",
            action_ids=("a1", "a2"),
            retest_days=(7, 14, 30),
            capture_refs=({"path": "/tmp/capture.png"},),
        )

        self.assertEqual(state.schema_version, "hedgehog.saas_runtime.v1")
        self.assertEqual(len(state.tasks), 2)
        self.assertEqual(len(state.schedules), 3)
        self.assertEqual(state.capture_refs[0]["path"], "/tmp/capture.png")
        self.assertTrue(state.audit_events)

    def test_content_experiment_jobs_have_state_machine_and_retest_runtime(self):
        action = ContentExperimentAction(
            action_id="content_001",
            brand="火火兔",
            hypothesis="Owned category page should improve recommendation share.",
            query_family="category_share",
            platform_target="doubao,yuanbao",
            content_type="category_page",
            channel="owned_site",
            variables_under_test=("category_fit", "evidence_density"),
        )

        state = build_project_runtime_state(
            workspace_id="ws1",
            project_id="p1",
            content_experiment_actions=(action,),
            retest_days=(7, 14, 30),
        )

        self.assertEqual(len(state.content_experiment_jobs), 1)
        job = state.content_experiment_jobs[0]
        self.assertEqual(job.status, "planned")
        self.assertEqual(job.action_id, "content_001")
        self.assertIn("approved", job.to_dict()["allowed_next_statuses"])
        self.assertEqual(
            [item.task_type for item in state.tasks if item.task_type == "execute_content_experiment"],
            ["execute_content_experiment"],
        )
        self.assertEqual(
            [item.cadence for item in state.schedules if item.cadence.startswith("content_experiment_day_")],
            ["content_experiment_day_7", "content_experiment_day_14", "content_experiment_day_30"],
        )

    def test_content_experiment_job_transition_requires_order_and_evidence(self):
        job = build_content_experiment_jobs(
            workspace_id="ws1",
            project_id="p1",
            actions=(
                {
                    "action_id": "content_001",
                    "brand": "火火兔",
                    "hypothesis": "FAQ should improve citation quality.",
                    "variables_under_test": ["faq_structure"],
                },
            ),
        )[0]

        approved = advance_content_experiment_job(job, next_status="approved")
        published = advance_content_experiment_job(
            approved,
            next_status="published",
            evidence={"publish_url": "https://example.com/faq"},
        )
        visible = advance_content_experiment_job(
            published,
            next_status="visible",
            evidence={"index_status": "indexed", "snapshot": "/captures/faq.png"},
        )

        self.assertEqual(published.publish_url, "https://example.com/faq")
        self.assertEqual(visible.visibility_evidence["index_status"], "indexed")
        with self.assertRaises(ValueError):
            advance_content_experiment_job(visible, next_status="learned")


if __name__ == "__main__":
    unittest.main()
