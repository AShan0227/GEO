import json
import unittest

from geo_core.platform_adoption_function import (
    build_platform_adoption_function_report,
    render_platform_adoption_function_json,
    render_platform_adoption_function_markdown,
)


class PlatformAdoptionFunctionTest(unittest.TestCase):
    def test_builds_candidate_from_blackbox_and_disclosure(self):
        blackbox = {
            "summaries": [
                {
                    "platform": "doubao",
                    "sample_count": 30,
                    "recommendation_rate": 0.77,
                    "top3_rate": 0.81,
                    "average_rank": 2.11,
                    "source_disclosure_rate": 0.9,
                    "visible_source_link_rate": 0.37,
                    "average_reference_count": 9.7,
                    "average_search_result_count": 0,
                }
            ],
            "weight_estimates": [
                {
                    "platform": "doubao",
                    "weights": {
                        "reputation_safety": 0.65,
                        "source_disclosure_visibility": 0.16,
                        "source_authority": 0.12,
                    },
                }
            ],
        }
        disclosure = {"platform_summaries": [{"platform": "doubao", "disclosure_rate": 0.9}]}

        report = build_platform_adoption_function_report(
            blackbox,
            disclosure,
            query_scope="2-9 early education learning machine",
        )
        payload = json.loads(render_platform_adoption_function_json(report))
        markdown = render_platform_adoption_function_markdown(report)

        self.assertEqual(payload["schema_version"], "hedgehog.platform_adoption_function.v1")
        self.assertEqual(payload["status"], "all_platform_candidates_ready")
        candidate = payload["candidates"][0]
        self.assertEqual(candidate["status"], "candidate_ready")
        self.assertIn("claim_boundary_and_reputation_repair", candidate["action_bias"])
        self.assertIn("source_disclosure_observable", candidate["dominant_signals"])
        self.assertIn("平台采纳函数候选", markdown)


if __name__ == "__main__":
    unittest.main()
