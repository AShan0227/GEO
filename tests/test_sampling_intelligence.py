import json
import unittest

from geo_core.sampling_intelligence import (
    assess_intelligence_readiness,
    build_sampling_intelligence_plan,
    generate_operator_requirements_json,
    generate_operator_requirements_markdown,
)


class SamplingIntelligenceTest(unittest.TestCase):
    def test_plan_contains_required_collection_channels_and_truth_policy(self):
        plan = build_sampling_intelligence_plan()
        channel_ids = {channel.channel_id for channel in plan.channels}

        self.assertEqual(plan.schema_version, "geo.sampling_intelligence.v1")
        self.assertEqual(
            channel_ids,
            {"ai_sampling", "serp_api", "public_web_crawl", "customer_connector", "manual_capture"},
        )
        self.assertIn("AI self-reported sources are leads only", plan.truth_policy)
        self.assertTrue(any(channel.source_tier == "S" for channel in plan.channels))

    def test_operator_requirements_cover_accounts_keys_permissions_and_people(self):
        plan = build_sampling_intelligence_plan()
        requirement_ids = {item.requirement_id for item in plan.operator_requirements}

        for requirement_id in (
            "company_email",
            "company_phone",
            "ai_platform_accounts",
            "ai_api_keys",
            "search_api_keys",
            "customer_access",
            "publishing_access",
            "operator_team",
        ):
            self.assertIn(requirement_id, requirement_ids)

    def test_readiness_is_ready_when_everything_is_provided(self):
        plan = build_sampling_intelligence_plan()
        provided = {item.requirement_id: "provided" for item in plan.operator_requirements}

        report = assess_intelligence_readiness(provided, plan=plan)

        self.assertEqual(report.status, "ready")
        self.assertEqual(report.blocked_count, 0)
        self.assertEqual(report.partial_count, 0)

    def test_readiness_is_partial_when_external_keys_or_permissions_are_missing(self):
        plan = build_sampling_intelligence_plan()
        provided = {
            item.requirement_id: "provided"
            for item in plan.operator_requirements
            if item.requirement_id not in {"ai_api_keys", "search_api_keys", "customer_access", "publishing_access"}
        }

        report = assess_intelligence_readiness(provided, plan=plan)

        self.assertEqual(report.status, "partial")
        self.assertEqual(report.blocked_count, 0)
        self.assertEqual(report.partial_count, 4)

    def test_readiness_blocks_when_operational_assets_are_missing(self):
        report = assess_intelligence_readiness({})

        self.assertEqual(report.status, "blocked")
        self.assertGreater(report.blocked_count, 0)
        self.assertTrue(any(item.requirement_id == "company_phone" for item in report.items))

    def test_markdown_and_json_outputs_are_actionable(self):
        markdown = generate_operator_requirements_markdown()
        payload = json.loads(generate_operator_requirements_json())

        self.assertIn("GEO 采样情报系统准备清单", markdown)
        self.assertIn("ChatGPT、豆包、Kimi", markdown)
        self.assertEqual(payload["schema_version"], "geo.sampling_intelligence.v1")
        self.assertGreaterEqual(len(payload["operator_requirements"]), 8)


if __name__ == "__main__":
    unittest.main()
