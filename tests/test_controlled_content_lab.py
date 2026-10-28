import json
import unittest

from geo_core.controlled_content_lab import build_controlled_content_lab_plan, render_controlled_content_json


class ControlledContentLabTest(unittest.TestCase):
    def test_builds_cells_with_quality_variables_and_dependencies(self):
        plan = build_controlled_content_lab_plan(
            platforms=("doubao", "kimi"),
            query_families=("comparison", "conversion"),
            max_cells=3,
        )
        payload = json.loads(render_controlled_content_json(plan))

        self.assertEqual(payload["schema_version"], "hedgehog.controlled_content_lab.v1")
        self.assertEqual(payload["status"], "ready_for_review")
        self.assertEqual(payload["cell_count"], 3)
        self.assertIn("search_candidate_lab", payload["dependency_order"])
        self.assertIn("citation_absorption_score", payload["cells"][0]["success_metrics"])
        self.assertTrue(payload["variables"])


if __name__ == "__main__":
    unittest.main()
