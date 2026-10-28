import json
import unittest

from geo_core.action_experiment_design import build_publish_experiment_design, render_publish_experiment_json


class ActionExperimentDesignTest(unittest.TestCase):
    def test_builds_staged_batches_with_holdouts_and_formula(self):
        rows = (
            {"asset": "owned_brand_facts_page", "publish_target": "官网"},
            {"asset": "v12_faq_support_card", "publish_target": "官网"},
            {"asset": "third_party_media_review", "publish_target": "媒体"},
        )

        design = build_publish_experiment_design(rows, batch_size=2, start_day=1)
        payload = json.loads(render_publish_experiment_json(design))

        self.assertEqual(payload["schema_version"], "hedgehog.publish_experiment_design.v1")
        self.assertEqual(payload["status"], "ready_for_review")
        self.assertEqual(payload["batch_count"], 2)
        self.assertIn("Lift(action)", payload["effect_formula"])
        self.assertEqual(payload["batches"][0]["day"], 1)
        self.assertIn("brand", payload["batches"][0]["treatment_query_families"])
        self.assertIn("risk", payload["batches"][0]["holdout_query_families"])


if __name__ == "__main__":
    unittest.main()
