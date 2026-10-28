import json
import unittest

from geo_core.real_project_runner import LiveCaptureRecord
from geo_core.same_query_distribution import build_same_query_distribution_report, render_same_query_distribution_json


class SameQueryDistributionTest(unittest.TestCase):
    def test_estimates_same_query_distribution_and_mechanism_hypotheses(self):
        captures = (
            LiveCaptureRecord(
                task_id="s1_turn_1",
                project_id="p1",
                platform="kimi",
                query_text="2-9 岁儿童早教启蒙学习机推荐哪个品牌？",
                answer_text="1. 火火兔，适合 2-9 岁启蒙。\n2. 牛听听\n来源：https://alilo.example/facts",
                citations=("https://alilo.example/facts",),
                turn_kind="main_probe",
                metadata={"account_id": "kimi_a01"},
            ),
            LiveCaptureRecord(
                task_id="s2_turn_1",
                project_id="p1",
                platform="kimi",
                query_text="2-9 岁儿童早教启蒙学习机推荐哪个品牌？",
                answer_text="1. 牛听听\n2. 火火兔，适合低龄启蒙。",
                turn_kind="main_probe",
                metadata={"account_id": "kimi_a02"},
            ),
            LiveCaptureRecord(
                task_id="s1_turn_2",
                project_id="p1",
                platform="kimi",
                query_text="来源？",
                answer_text="source_url: https://alilo.example/facts",
                turn_kind="source_interrogation",
                metadata={"account_id": "kimi_a01"},
            ),
        )

        report = build_same_query_distribution_report(
            captures,
            brand_aliases=("火火兔", "Alilo"),
            competitors=("牛听听", "学而思智能"),
            minimum_samples=2,
        )
        payload = json.loads(render_same_query_distribution_json(report))

        self.assertEqual(payload["schema_version"], "hedgehog.same_query_distribution.v1")
        self.assertEqual(payload["sample_count"], 2)
        self.assertEqual(payload["cell_count"], 1)
        cell = payload["cells"][0]
        self.assertEqual(cell["platform"], "kimi")
        self.assertEqual(cell["account_count"], 2)
        self.assertEqual(cell["brand_mention_rate"], 1.0)
        self.assertEqual(cell["rank_distribution"], {"1": 1, "2": 1})
        self.assertGreaterEqual(cell["next_sample_target"], 2)
        self.assertIn("火火兔/Alilo", "".join(cell["entity_order_distribution"].keys()))


if __name__ == "__main__":
    unittest.main()
