import json
import unittest

from geo_core.real_validation_readiness import (
    assess_real_validation_payload,
    generate_real_validation_template,
)


class RealValidationReadinessTest(unittest.TestCase):
    def test_template_separates_minimum_execution_and_sampling_routes(self):
        template = generate_real_validation_template()

        self.assertEqual(template["schema_version"], "geo.real_validation_template.v1")
        self.assertTrue(any(item["field_id"] == "brand_name" for item in template["minimum_once_per_brand"]))
        self.assertTrue(any(item["field_id"] == "ai_platform_accounts" for item in template["ai_sampling_routes"]))
        self.assertIn("public_facts", template["we_can_autofill"])
        json.dumps(template, ensure_ascii=False)

    def test_missing_minimum_fields_blocks_real_validation(self):
        report = assess_real_validation_payload({"brand_name": "AlphaCRM"})

        self.assertEqual(report.status, "blocked")
        self.assertFalse(report.ready_for_day0_baseline)
        self.assertIn("official_site", report.missing_minimum_fields)
        self.assertTrue(any(gap.field_id == "ai_sampling_route" for gap in report.gaps))

    def test_minimum_plus_sampling_route_is_day0_ready_but_not_closed_loop(self):
        report = assess_real_validation_payload(
            {
                "brand_name": "AlphaCRM",
                "official_site": "https://alpha.example",
                "products": [{"name": "AlphaCRM Pro"}],
                "differentiators": ["dealer workflow"],
                "competitors": ["LegacyCRM"],
                "priority_platforms": ["ChatGPT", "豆包"],
                "must_not_say": ["do not guarantee ranking lift"],
                "manual_capture_operator": "ops-user-1",
            }
        )

        self.assertEqual(report.status, "partial")
        self.assertTrue(report.ready_for_day0_baseline)
        self.assertFalse(report.ready_for_closed_loop_retest)
        self.assertIn("manual_capture_operator", report.sampling_routes_available)

    def test_absent_strings_do_not_count_as_real_access(self):
        report = assess_real_validation_payload(
            {
                "brand_name": "AlphaCRM",
                "official_site": "https://alpha.example",
                "products": [{"name": "AlphaCRM Pro"}],
                "differentiators": ["dealer workflow"],
                "competitors": ["LegacyCRM"],
                "priority_platforms": ["ChatGPT", "豆包"],
                "must_not_say": ["do not guarantee ranking lift"],
                "target_queries": ["AlphaCRM 和 LegacyCRM 哪个好？"],
                "existing_content": ["https://alpha.example/blog"],
                "access": {"cms": "无", "search_console": "missing", "product_feed": "待确认"},
                "publishing_team": {"reviewer": "pm"},
                "ai_platform_accounts": {"ChatGPT": "ready"},
            }
        )

        self.assertEqual(report.status, "partial")
        self.assertFalse(report.ready_for_managed_execution)
        self.assertIn("cms", {gap.field_id for gap in report.gaps})

    def test_full_payload_is_ready_for_closed_loop_retest(self):
        report = assess_real_validation_payload(
            {
                "brand_name": "AlphaCRM",
                "official_site": "https://alpha.example",
                "products": [{"name": "AlphaCRM Pro"}],
                "differentiators": ["dealer workflow"],
                "competitors": ["LegacyCRM"],
                "priority_platforms": ["ChatGPT", "豆包"],
                "must_not_say": ["do not guarantee ranking lift"],
                "target_queries": ["AlphaCRM 和 LegacyCRM 哪个好？"],
                "existing_content": ["https://alpha.example/blog"],
                "access": {"cms": "ready"},
                "publishing_team": {"reviewer": "pm"},
                "ai_platform_accounts": {"ChatGPT": "ready"},
            }
        )

        self.assertEqual(report.status, "ready")
        self.assertTrue(report.ready_for_managed_execution)
        self.assertTrue(report.ready_for_closed_loop_retest)
        self.assertEqual(report.missing_minimum_fields, ())


if __name__ == "__main__":
    unittest.main()
