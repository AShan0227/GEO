import json
import unittest

from geo_core.hedgehog_v3_plan import (
    build_hedgehog_v3_plan,
    render_hedgehog_v3_json,
    topological_stage_order,
    validate_v3_plan,
)


class HedgehogV3PlanTest(unittest.TestCase):
    def test_v3_plan_has_weights_dependencies_and_references(self):
        plan = build_hedgehog_v3_plan()
        payload = json.loads(render_hedgehog_v3_json(plan))
        order = [stage.stage_id for stage in topological_stage_order(plan.stages)]

        self.assertEqual(payload["schema_version"], "hedgehog.v3_product_plan.v1")
        self.assertEqual(payload["status"], "ready")
        self.assertEqual(payload["weight_sum"], 1.0)
        self.assertFalse(validate_v3_plan(plan.stages))
        self.assertLess(order.index("search_candidate_lab"), order.index("citation_trace_absorption_lab"))
        self.assertLess(order.index("citation_trace_absorption_lab"), order.index("action_experiment_library"))
        self.assertLess(order.index("enterprise_signal_layer"), order.index("ai_entry_probe_lab"))
        self.assertLess(order.index("causal_attribution_engine"), order.index("commercial_packaging_layer"))
        self.assertIn("citation_absorption", {ref["ref_id"] for ref in payload["references"]})
        self.assertIn("profound", {ref["ref_id"] for ref in payload["references"]})
        commercial = next(stage for stage in payload["stages"] if stage["stage_id"] == "commercial_packaging_layer")
        self.assertIn("effect-eligible metrics", commercial["outputs"])


if __name__ == "__main__":
    unittest.main()
