import json
import unittest

from geo_core.real_project_runner import LiveCaptureRecord
from geo_core.sample_variance import build_sample_variance_report, render_sample_variance_json


class SampleVarianceTest(unittest.TestCase):
    def test_reports_variance_by_platform_query_and_account(self):
        captures = (
            LiveCaptureRecord(
                task_id="t1",
                project_id="p1",
                platform="doubao",
                query_text="儿童早教学习机推荐哪个品牌？",
                answer_text="1. 火火兔，适合 2-9 岁启蒙。\n2. 牛听听",
                metadata={"account_id": "doubao_a01"},
            ),
            LiveCaptureRecord(
                task_id="t2",
                project_id="p1",
                platform="doubao",
                query_text="儿童早教学习机推荐哪个品牌？",
                answer_text="1. 牛听听\n2. 学而思智能",
                metadata={"account_id": "doubao_a02"},
            ),
        )

        report = build_sample_variance_report(
            captures,
            brand_aliases=("火火兔", "Alilo"),
            competitors=("牛听听", "学而思智能"),
            minimum_samples=3,
        )
        payload = json.loads(render_sample_variance_json(report))

        self.assertEqual(payload["schema_version"], "hedgehog.sample_variance.v1")
        self.assertEqual(payload["sample_count"], 2)
        self.assertEqual(len(payload["cells"]), 1)
        cell = payload["cells"][0]
        self.assertEqual(cell["account_count"], 2)
        self.assertEqual(cell["recommendation_rate"], 0.5)
        self.assertEqual(cell["status"], "underpowered")

    def test_followup_turns_do_not_pollute_variance_metrics(self):
        captures = (
            LiveCaptureRecord(
                task_id="s1_turn_1",
                project_id="p1",
                platform="doubao",
                query_text="儿童早教学习机推荐哪个品牌？",
                answer_text="1. 火火兔，适合 2-9 岁启蒙。",
                turn_kind="main_probe",
                metadata={"account_id": "doubao_a01"},
            ),
            LiveCaptureRecord(
                task_id="s1_turn_2",
                project_id="p1",
                platform="doubao",
                query_text="来源？",
                answer_text="source_url: https://example.com",
                turn_index=2,
                turn_kind="source_interrogation",
                metadata={"account_id": "doubao_a01"},
            ),
        )

        report = build_sample_variance_report(
            captures,
            brand_aliases=("火火兔", "Alilo"),
            competitors=("牛听听", "学而思智能"),
            minimum_samples=2,
        )

        self.assertEqual(report.sample_count, 1)
        self.assertEqual(len(report.cells), 1)
        self.assertEqual(report.cells[0].query_text, "儿童早教学习机推荐哪个品牌？")


if __name__ == "__main__":
    unittest.main()
