import json
import unittest

from geo_core.auto_execution_engine import (
    APPROVAL_MODE,
    AUTO_MODE,
    HUMAN_MODE,
    ExecutionPermissionSet,
    build_repair_actions_from_diagnoses,
    execute_information_environment_repairs,
)
from geo_core.ai_native_surface import EvidenceSource
from geo_core.failure_diagnosis import diagnose_failure
from geo_core.models import EvidenceBundle, EvidenceSpan


BRAND = {
    "name": "AlphaCRM",
    "website": "https://alpha.example",
    "tagline": "Manufacturing CRM for dealer sales.",
    "description": "AlphaCRM helps manufacturing teams manage dealer sales and channel follow-up.",
}
PRODUCTS = [
    {
        "name": "AlphaCRM Pro",
        "description": "Dealer workflow CRM with quotation and follow-up pipelines.",
        "price": "$99/user/month",
        "category": "CRM",
        "url": "https://alpha.example/pro",
    }
]
FAQS = [
    {
        "question": "Who is AlphaCRM for?",
        "answer": "AlphaCRM is for manufacturing teams that sell through dealers.",
        "url": "https://alpha.example/faq",
    }
]
EVIDENCE = [EvidenceSource("src1", "https://alpha.example/facts", "Alpha facts", "Dealer workflow CRM evidence.")]


class AutoExecutionEngineTest(unittest.TestCase):
    def test_permissioned_low_risk_ai_surface_auto_executes(self):
        run = execute_information_environment_repairs(
            ["llms_txt"],
            brand=BRAND,
            products=PRODUCTS,
            faqs=FAQS,
            evidence_sources=EVIDENCE,
            permissions=ExecutionPermissionSet(can_edit_website=True),
        )

        self.assertEqual(run.status, "completed")
        self.assertEqual(run.auto_count, 1)
        self.assertEqual(run.steps[0].mode, AUTO_MODE)
        self.assertEqual(run.steps[0].artifacts[0].path, "/llms.txt")
        self.assertIn(7, run.next_retest_days)

    def test_customer_visible_schema_is_prepared_for_approval_when_required(self):
        run = execute_information_environment_repairs(
            ["schema_org_organization"],
            brand=BRAND,
            products=PRODUCTS,
            faqs=FAQS,
            evidence_sources=EVIDENCE,
            permissions=ExecutionPermissionSet(can_update_schema=True, customer_approval_required=True),
        )

        self.assertEqual(run.status, "partial")
        self.assertEqual(run.steps[0].mode, APPROVAL_MODE)
        self.assertEqual(run.steps[0].human_requests[0].reason, "customer_fact_approval_required")
        self.assertEqual(run.steps[0].artifacts[0].artifact_type, "schema_json_ld")

    def test_missing_permission_generates_human_request_but_keeps_prepared_package(self):
        run = execute_information_environment_repairs(
            ["merchant_product_feed"],
            brand=BRAND,
            products=PRODUCTS,
            faqs=FAQS,
            evidence_sources=EVIDENCE,
            permissions=ExecutionPermissionSet(can_edit_website=True, can_update_feeds=False),
        )

        self.assertEqual(run.steps[0].mode, HUMAN_MODE)
        self.assertEqual(run.steps[0].human_requests[0].reason, "missing_connector_permission")
        self.assertEqual(run.steps[0].artifacts[0].path, "/ai/feeds/products.json")

    def test_high_risk_source_action_routes_to_approval_even_with_permission(self):
        run = execute_information_environment_repairs(
            ["third_party_source_pitch"],
            brand=BRAND,
            products=PRODUCTS,
            faqs=FAQS,
            evidence_sources=EVIDENCE,
            permissions=ExecutionPermissionSet(can_publish_third_party=True, customer_approval_required=False),
        )

        self.assertEqual(run.steps[0].mode, APPROVAL_MODE)
        self.assertEqual(run.steps[0].human_requests[0].reason, "legal_or_reputation_review_required")
        self.assertEqual(run.steps[0].artifacts[0].artifact_type, "source_outreach_brief")

    def test_content_artifacts_use_distinct_strategy_not_product_first(self):
        run = execute_information_environment_repairs(
            ["brand_fact_sheet", "product_fact_sheet", "comparison_page"],
            brand=BRAND,
            products=PRODUCTS,
            faqs=FAQS,
            evidence_sources=EVIDENCE,
            permissions=ExecutionPermissionSet(can_publish_content=True, customer_approval_required=True),
        )

        contents = {step.action_id: step.artifacts[0].content for step in run.steps}

        self.assertIn("canonical brand source of truth", contents["brand_fact_sheet"])
        self.assertIn("not the optimization object", contents["brand_fact_sheet"])
        self.assertIn("support card for conversion", contents["product_fact_sheet"])
        self.assertIn("should not turn the whole GEO strategy into a single-product campaign", contents["product_fact_sheet"])
        self.assertIn("win the right category", contents["comparison_page"])
        self.assertNotEqual(contents["brand_fact_sheet"], contents["product_fact_sheet"])

    def test_diagnosis_can_drive_repair_actions_and_output_is_serializable(self):
        evidence = EvidenceBundle(
            evidence_types=["schema_check"],
            source_ids=["audit1"],
            spans=[EvidenceSpan("missing Product schema", 0, 22)],
            confidence=0.9,
            metadata={"missing": True},
        )
        diagnoses = diagnose_failure(evidence)

        actions = build_repair_actions_from_diagnoses(diagnoses)
        run = execute_information_environment_repairs(
            actions,
            brand=BRAND,
            products=PRODUCTS,
            faqs=FAQS,
            evidence_sources=EVIDENCE,
            permissions=ExecutionPermissionSet(can_update_schema=True, customer_approval_required=False),
        )

        self.assertIn("schema_product", {item.action_id for item in actions})
        self.assertGreaterEqual(run.auto_count, 1)
        self.assertEqual(run.summary["human_model"], "Human-in-the-loop, not Human-first")
        json.dumps(run.to_dict())


if __name__ == "__main__":
    unittest.main()
