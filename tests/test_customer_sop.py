import json
import unittest

from geo_core.customer_sop import (
    build_customer_project_sop,
    generate_customer_project_sop_json,
    generate_customer_project_sop_markdown,
)


class CustomerSopTest(unittest.TestCase):
    def test_sop_covers_managed_delivery_loop(self):
        sop = build_customer_project_sop()
        step_ids = {step["step_id"] for step in sop["steps"]}

        self.assertEqual(sop["schema_version"], "geo.customer_project_sop.v1")
        self.assertIn("day0_baseline", step_ids)
        self.assertIn("diagnosis", step_ids)
        self.assertIn("execution", step_ids)
        self.assertIn("retest", step_ids)
        self.assertIn("learning", step_ids)

    def test_sop_steps_have_evidence_and_exit_gates(self):
        sop = build_customer_project_sop()

        for step in sop["steps"]:
            self.assertTrue(step["evidence_required"])
            self.assertTrue(step["outputs"])
            self.assertTrue(step["exit_gate"])

    def test_sop_renders_markdown_and_json(self):
        payload = json.loads(generate_customer_project_sop_json())
        markdown = generate_customer_project_sop_markdown()

        self.assertEqual(payload["schema_version"], "geo.customer_project_sop.v1")
        self.assertIn("GEO 客户项目内部 SOP", markdown)
        self.assertIn("AI 推荐占有率提升", markdown)


if __name__ == "__main__":
    unittest.main()
