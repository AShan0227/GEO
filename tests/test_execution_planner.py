import unittest

from geo_core.action_catalog import get_action
from geo_core.content_methodology import ContentSignals, score_content_methodology
from geo_core.execution_planner import build_execution_plan, plan_for_failure_types
from geo_core.models import EvidenceBundle, EvidenceSpan


class ExecutionPlannerTest(unittest.TestCase):
    def test_execution_plan_splits_actions_into_packages_and_retest(self):
        content_score = score_content_methodology(
            ContentSignals(
                real_experience=True,
                clear_conclusion=True,
                verifiable_data_points=3,
                case_count=2,
                has_comparison_table=True,
                has_faq=True,
                parameter_count=5,
                has_pricing=True,
                third_party_proof_count=3,
                updated_at="2026-05-01",
                heading_levels=3,
                max_paragraph_words=70,
            ),
            today="2026-05-13",
        )
        actions = [
            get_action("schema_product"),
            get_action("use_case_page"),
            get_action("third_party_source_pitch"),
            get_action("negative_source_mitigation"),
        ]

        plan = build_execution_plan(
            actions,
            content_score,
            evidence_by_action={
                "schema_product": ["schema_check", "product_fact_source"],
                "use_case_page": ["target_query_gap", "customer_use_case_evidence"],
                "third_party_source_pitch": ["source_gap_map", "approved_public_claims"],
                "negative_source_mitigation": ["negative_source_snapshot", "resolution_or_response_evidence"],
            },
        )

        self.assertEqual(["schema_product"], [task.action_id for task in plan.package("technical").tasks])
        self.assertEqual(["use_case_page"], [task.action_id for task in plan.package("content").tasks])
        self.assertEqual(["third_party_source_pitch"], [task.action_id for task in plan.package("source").tasks])
        self.assertEqual(["negative_source_mitigation"], [task.action_id for task in plan.package("reputation").tasks])
        self.assertEqual(4, len(plan.package("retest").tasks))
        self.assertTrue(all(task.owner_role for task in plan.tasks))
        self.assertTrue(all(task.evidence_after for task in plan.tasks))

    def test_missing_evidence_blocks_action_and_retest(self):
        plan = build_execution_plan([get_action("schema_product")], evidence_by_action={})

        technical_task = plan.package("technical").tasks[0]
        retest_task = plan.package("retest").tasks[0]

        self.assertTrue(technical_task.blocked)
        self.assertIn("missing evidence", technical_task.blocked_reason)
        self.assertIn("schema_check", technical_task.evidence_before)
        self.assertTrue(retest_task.blocked)

    def test_evidence_bundle_unblocks_action(self):
        evidence = EvidenceBundle(
            evidence_types=["schema_check"],
            source_ids=["schema_1"],
            spans=[EvidenceSpan("missing Product schema", 0, 22)],
            confidence=0.9,
        )

        plan = build_execution_plan([get_action("schema_product")], evidence_by_action={"schema_product": evidence})

        task = plan.package("technical").tasks[0]
        self.assertFalse(task.blocked)
        self.assertIn("schema_1", task.evidence_before)
        self.assertGreaterEqual(task.retest_day, 14)

    def test_content_score_drives_human_and_machine_fields(self):
        weak_score = score_content_methodology(
            {
                "real_experience": False,
                "clear_conclusion": False,
                "verifiable_data_points": 0,
                "case_count": 0,
                "has_comparison_table": False,
                "has_faq": False,
                "parameter_count": 0,
                "has_pricing": False,
                "third_party_proof_count": 0,
                "updated_at": None,
                "heading_levels": 0,
                "max_paragraph_words": 200,
            },
            today="2026-05-13",
        )

        plan = build_execution_plan(
            ["use_case_page"],
            weak_score,
            evidence_by_action={"use_case_page": ["target_query_gap", "customer_use_case_evidence"]},
        )

        task = plan.package("content").tasks[0]
        self.assertTrue(task.approval_required)
        self.assertIn("real_experience", task.human_required_fields)
        self.assertIn("build_comparison_table", task.machine_tasks)
        self.assertFalse(task.blocked)

    def test_can_plan_from_failure_types(self):
        plan = plan_for_failure_types(
            ["structured_data_gap"],
            evidence_by_action={"structured_data_gap": ["schema_check", "approved_fact_source"]},
        )

        action_ids = {task.action_id for task in plan.package("technical").tasks}
        self.assertIn("schema_org_organization", action_ids)
        self.assertIn("schema_product", action_ids)
        self.assertTrue(plan.package("retest").tasks)


if __name__ == "__main__":
    unittest.main()
