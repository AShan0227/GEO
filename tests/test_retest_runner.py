import json
import unittest

from geo_core.retest_runner import compare_real_project_runs, render_retest_json, render_retest_markdown


class RetestRunnerTest(unittest.TestCase):
    def test_compare_real_project_runs_computes_holdout_adjusted_lift(self):
        baseline = {
            "project_id": "p1",
            "metrics": {"recommendation_share": 0.2, "absolute_rank_score": 0.3, "narrative_quality": 0.5, "citation_quality": 0.4},
        }
        retest = {
            "project_id": "p1",
            "metrics": {"recommendation_share": 0.45, "absolute_rank_score": 0.5, "narrative_quality": 0.62, "citation_quality": 0.55},
            "action_priorities": [{"action_id": "a1"}],
        }

        report = compare_real_project_runs(
            baseline,
            retest,
            action_ids=("owned_site_ai_surface",),
            holdout_query_types=("unrelated_category",),
        )
        payload = json.loads(render_retest_json(report))

        self.assertEqual(report.attribution_level.value, "mechanism_supported")
        self.assertEqual(payload["schema_version"], "hedgehog.retest_attribution.v1")
        self.assertTrue(report.strategy_memory_updates)
        self.assertIn("复测归因报告", render_retest_markdown(report))


if __name__ == "__main__":
    unittest.main()
