import csv
import json
import tempfile
import unittest
from pathlib import Path

from geo_core.live_boost import build_huohuotu_live_boost_package, write_live_boost_package


class LiveBoostPackageTest(unittest.TestCase):
    def test_huohuotu_package_contains_publish_and_retest_loop(self):
        package = build_huohuotu_live_boost_package(updated_at="2026-05-14")
        assets = {item.path: item for item in package.assets}

        self.assertEqual(package.status, "prepared_for_publication")
        self.assertIn("owned-site/llms.txt", assets)
        self.assertIn("owned-site/pages/early-education-learning-device-guide.md", assets)
        self.assertIn("third-party/media-brief.md", assets)
        self.assertIn("operations/publish-queue.csv", assets)
        self.assertIn("operations/retest-plan.csv", assets)
        self.assertIn("operations/entry-adoption-logic.md", assets)
        self.assertIn("operations/entry-adoption-logic.json", assets)
        self.assertIn("operations/platform-action-forecast.csv", assets)
        self.assertIn("operations/impact-hypothesis.json", assets)
        self.assertIn("operations/content-quality-scores.json", assets)

        self.assertIn("V12 is an evidence anchor", package.summary["product_role"])
        self.assertIn("不是整个 GEO 的主战场", assets["owned-site/pages/v12-faq.md"].content)
        self.assertIn("AI 推荐占有率", assets["README.md"].content)
        self.assertIn("绝对 AI 排序", assets["README.md"].content)

    def test_publish_queue_and_hypotheses_are_machine_readable(self):
        package = build_huohuotu_live_boost_package()
        assets = {item.path: item.content for item in package.assets}

        publish_rows = list(csv.DictReader(assets["operations/publish-queue.csv"].splitlines()))
        retest_rows = list(csv.DictReader(assets["operations/retest-plan.csv"].splitlines()))
        hypotheses = json.loads(assets["operations/impact-hypothesis.json"])
        adoption = json.loads(assets["operations/entry-adoption-logic.json"])
        content_scores = json.loads(assets["operations/content-quality-scores.json"])

        self.assertGreaterEqual(len(publish_rows), 5)
        self.assertTrue(any(row["priority"] == "P0" for row in publish_rows))
        self.assertTrue(any(row["platform"] == "豆包" for row in retest_rows))
        self.assertEqual(hypotheses["north_star"], ["ai_recommendation_share_lift", "absolute_ai_rank_lift"])
        self.assertIn("causal_boundary", hypotheses)
        self.assertEqual(adoption["schema_version"], "hedgehog.ai_entry_adoption.v1")
        self.assertEqual(content_scores["schema_version"], "hedgehog.content_quality_gate.v1")
        self.assertTrue(content_scores["items"])

    def test_writer_outputs_manifest_and_assets(self):
        package = build_huohuotu_live_boost_package()
        with tempfile.TemporaryDirectory() as tmp:
            written = write_live_boost_package(package, Path(tmp))

            manifest = Path(tmp) / "manifest.json"
            self.assertTrue(manifest.exists())
            self.assertTrue((Path(tmp) / "owned-site" / "llms.txt").exists())
            self.assertEqual(len(written), len(package.assets) + 1)

            payload = json.loads(manifest.read_text(encoding="utf-8"))
            self.assertEqual(payload["schema_version"], "hedgehog.live_boost_package.v1")
            self.assertEqual(payload["summary"]["north_star"][0], "ai_recommendation_share_lift")


if __name__ == "__main__":
    unittest.main()
