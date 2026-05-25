import json
import unittest

from geo_core.ai_entry_access import (
    assess_ai_entry_readiness,
    build_ai_entry_access_plan,
    generate_ai_entry_access_json,
    generate_ai_entry_access_markdown,
)


class AIEntryAccessTest(unittest.TestCase):
    def test_plan_covers_required_ai_entries(self):
        plan = build_ai_entry_access_plan()
        platform_ids = {item["platform_id"] for item in plan["platforms"]}

        self.assertEqual(plan["schema_version"], "geo.ai_entry_access.v1")
        for platform_id in ("chatgpt", "doubao", "kimi", "yuanbao", "deepseek", "perplexity", "gemini"):
            self.assertIn(platform_id, platform_ids)
        self.assertIn("API、UI、搜索、人工采样不能混算", plan["principle"])

    def test_readiness_tracks_account_api_and_region(self):
        report = assess_ai_entry_readiness(
            {
                "chatgpt_account": "ready",
                "chatgpt_api_key": "env:OPENAI_API_KEY",
                "chatgpt_region": "US",
                "yuanbao_account": "ready",
                "yuanbao_region": "CN",
            }
        )

        self.assertEqual(report.status, "blocked")
        self.assertTrue(any(item.platform_id == "chatgpt" and item.status == "ready" for item in report.platforms))
        self.assertTrue(any(item.platform_id == "yuanbao" and item.status == "ready" for item in report.platforms))
        self.assertTrue(any(item.platform_id == "doubao" and item.status == "blocked" for item in report.platforms))

    def test_markdown_and_json_outputs(self):
        markdown = generate_ai_entry_access_markdown()
        payload = json.loads(generate_ai_entry_access_json())

        self.assertIn("GEO 真实 AI 入口账号/API/人工采样清单", markdown)
        self.assertEqual(payload["schema_version"], "geo.ai_entry_access.v1")
        self.assertTrue(payload["manual_sampling_sop"])


if __name__ == "__main__":
    unittest.main()
