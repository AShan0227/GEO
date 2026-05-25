import csv
import io
import json
import unittest

from geo_core.post_publish_audit import build_post_publish_audit, render_post_publish_json, render_post_publish_markdown


class PostPublishAuditTest(unittest.TestCase):
    def test_marks_assets_waiting_for_url_and_verified(self):
        rows = [
            {"asset": "owned-site/pages/alilo-brand-facts.md", "published_url": ""},
            {"asset": "owned-site/ai/brand.md", "published_url": "https://brand.example/ai/brand.md"},
        ]
        report = build_post_publish_audit(
            rows,
            project_id="p1",
            observed_url_status={
                "https://brand.example/ai/brand.md": {
                    "http_2xx": True,
                    "crawl_allowed": True,
                    "index_submitted": True,
                    "ai_retest_done": True,
                    "ai_cited_or_reflected": True,
                }
            },
        )
        payload = json.loads(render_post_publish_json(report))

        self.assertEqual(payload["schema_version"], "hedgehog.post_publish_audit.v1")
        self.assertEqual(report.status, "blocked")
        self.assertIn("发布后可见性审计", render_post_publish_markdown(report))
        self.assertEqual(report.checks[1].status, "verified")


if __name__ == "__main__":
    unittest.main()
