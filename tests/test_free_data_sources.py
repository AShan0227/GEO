import json
import unittest

from geo_core.free_data_sources import (
    assess_public_data_source_stack,
    build_free_public_data_source_plan,
    generate_free_public_data_sources_json,
    generate_free_public_data_sources_markdown,
)


class FreeDataSourcesTest(unittest.TestCase):
    def test_plan_prioritizes_free_sources_with_limits(self):
        plan = build_free_public_data_source_plan()
        source_ids = {source.source_id for source in plan.sources}

        self.assertEqual(plan.schema_version, "geo.free_public_data_sources.v1")
        self.assertIn("common_crawl", source_ids)
        self.assertIn("searxng_self_hosted", source_ids)
        self.assertIn("google_search_console", source_ids)
        self.assertIn("free live SERP coverage is not reliable enough", plan.conclusion)

    def test_stack_readiness_uses_discovery_and_first_party_data(self):
        ready = assess_public_data_source_stack({"common_crawl": True, "google_search_console": True})
        partial = assess_public_data_source_stack({"common_crawl": True})
        blocked = assess_public_data_source_stack({})

        self.assertEqual(ready["status"], "ready")
        self.assertEqual(partial["status"], "partial")
        self.assertEqual(blocked["status"], "blocked")

    def test_markdown_and_json_outputs(self):
        markdown = generate_free_public_data_sources_markdown()
        payload = json.loads(generate_free_public_data_sources_json())

        self.assertIn("GEO 免费搜索与公开数据源方案", markdown)
        self.assertEqual(payload["schema_version"], "geo.free_public_data_sources.v1")
        self.assertTrue(any(item["source_id"] == "server_cdn_logs" for item in payload["sources"]))


if __name__ == "__main__":
    unittest.main()
