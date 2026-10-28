import json
import unittest

from geo_core.customer_intake import (
    fields_by_source,
    generate_customer_one_pager,
    generate_intake_json_schema_text,
    intake_gap_analysis,
)


class CustomerIntakeTest(unittest.TestCase):
    def test_one_pager_separates_customer_and_auto_discovery_fields(self):
        markdown = generate_customer_one_pager()

        self.assertIn("品牌必须提供", markdown)
        self.assertIn("我们会自己补齐", markdown)
        self.assertIn("不需要客户填写", markdown)
        self.assertIn("官网和核心落地页", markdown)
        self.assertIn("竞品引用源", markdown)

    def test_schema_marks_required_customer_fields_for_saas_onboarding(self):
        payload = json.loads(generate_intake_json_schema_text())
        required = {field["id"] for field in payload["fields"] if field["required"]}
        auto = {field["id"] for field in payload["fields"] if field["source"] == "auto_discoverable"}

        self.assertIn("brand_name", required)
        self.assertIn("competitors", required)
        self.assertIn("public_facts", auto)
        self.assertIn("expanded_queries", auto)

    def test_gap_analysis_distinguishes_blockers_from_auto_fill(self):
        result = intake_gap_analysis({"brand_name": "AlphaCRM", "official_site": "https://alpha.example"})

        self.assertFalse(result["ready_for_day0"])
        self.assertIn("competitors", result["missing_required"])
        self.assertIn("public_facts", result["auto_discovery_fields"])
        self.assertIn("baseline_metrics", result["internal_generated_fields"])

    def test_all_source_groups_are_non_empty(self):
        self.assertTrue(fields_by_source("customer_required"))
        self.assertTrue(fields_by_source("customer_optional"))
        self.assertTrue(fields_by_source("auto_discoverable"))
        self.assertTrue(fields_by_source("internal_generated"))


if __name__ == "__main__":
    unittest.main()
