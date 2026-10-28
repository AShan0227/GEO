import json
import unittest

from geo_core.citation_absorption import (
    absorption_observations,
    build_citation_absorption_report,
    render_citation_absorption_json,
)
from geo_core.models import SourceSnapshot
from geo_core.real_project_runner import LiveCaptureRecord


class CitationAbsorptionTest(unittest.TestCase):
    def test_scores_selected_source_absorption_separately_from_selection(self):
        capture = LiveCaptureRecord(
            task_id="t1",
            project_id="p1",
            platform="deepseek",
            query_text="火火兔 V12 适合几岁？",
            answer_text="火火兔 V12 专为 2-9 岁儿童设计，包含启蒙、入园适应和幼小衔接内容。https://alilo.com.cn/v12",
            citations=("https://alilo.com.cn/v12",),
            metadata={"account_id": "deepseek_a01"},
        )
        source = SourceSnapshot(
            url="https://alilo.com.cn/v12",
            title="火火兔 V12 FAQ",
            text="火火兔 V12 专为 2-9 岁儿童设计，包含启蒙、入园适应和幼小衔接内容。",
            owner="brand",
            source_kind="faq",
        )

        report = build_citation_absorption_report((capture,), (source,))
        payload = json.loads(render_citation_absorption_json(report))
        observations = absorption_observations(report)

        self.assertEqual(payload["schema_version"], "hedgehog.citation_absorption.v1")
        self.assertEqual(payload["measurement_count"], 1)
        self.assertTrue(payload["measurements"][0]["citation_selected"])
        self.assertGreater(payload["measurements"][0]["absorption_score"], 0.45)
        self.assertTrue(observations[0].answer_absorbed)
        self.assertEqual(observations[0].source_owner, "brand")


if __name__ == "__main__":
    unittest.main()
