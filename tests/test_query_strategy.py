import unittest

from geo_core.query_strategy import (
    DEFAULT_CADENCE_DAYS,
    SamplingProtocol,
    build_query_weight,
    build_sampling_protocol,
    generate_query_plan,
    sampling_cells_for_plan,
)


class QueryStrategyTests(unittest.TestCase):
    def test_query_weight_explains_business_components(self):
        weight = build_query_weight("conversion", ["increase sales conversion"])

        self.assertGreater(weight.total, 0)
        self.assertIn("品牌心智价值", weight.explanation)
        self.assertIn("转化价值", weight.explanation)
        self.assertIn("风险防御价值", weight.explanation)
        self.assertIn("老板关注度", weight.explanation)
        self.assertGreaterEqual(weight.conversion_value, weight.brand_mind_value)

    def test_risk_defense_queries_get_high_priority(self):
        plan = generate_query_plan(
            brand="IF Fruit Wine",
            product="low alcohol fruit wine",
            competitors=["RIO", "MissBerry"],
            business_goals=["risk defense", "competitor comparison"],
            platform_priorities={"chatgpt": 1.0},
        )

        top_types = [variant.question_type for variant in plan.top(2)]
        risk_priority = max(variant.priority_score for variant in plan.by_type("risk_defense"))
        general_priority = max(variant.priority_score for variant in plan.by_type("general"))

        self.assertTrue(all(question_type == "risk_defense" for question_type in top_types))
        self.assertGreater(risk_priority, general_priority)
        risk_texts = " ".join(variant.text for variant in plan.by_type("risk_defense"))
        self.assertIn("负面评价", risk_texts)

    def test_plan_contains_all_problem_types_and_platform_priorities(self):
        plan = generate_query_plan(
            brand="KK",
            product="GEO tool",
            competitors=["Profound"],
            business_goals=["brand awareness", "lead conversion"],
            platform_priorities=["chatgpt", "perplexity"],
        )

        question_types = {variant.question_type for variant in plan.variants}

        self.assertEqual({"brand_mind", "conversion", "risk_defense", "general"}, question_types)
        self.assertEqual({"chatgpt": 1.0, "perplexity": 0.9}, plan.platform_priorities)
        self.assertGreater(plan.by_type("brand_mind")[0].weight.brand_mind_value, 0)

    def test_sampling_protocol_validates_baseline_retest_constraints(self):
        protocol = build_sampling_protocol(
            min_rounds_per_query_platform=3,
            modes=("api", "ui"),
            region="CN",
            account_state="anonymous",
            model_version="gpt-5-2026-05-13",
        )

        self.assertEqual(DEFAULT_CADENCE_DAYS, protocol.cadence_days)
        self.assertEqual(0, protocol.baseline_day)
        self.assertEqual((7, 14, 30), protocol.retest_days)
        self.assertTrue(protocol.separate_modes)
        self.assertEqual("baseline", protocol.phase_for_day(0))
        self.assertEqual("retest", protocol.phase_for_day(14))
        self.assertIn("model_version", protocol.required_boundaries)

    def test_sampling_protocol_rejects_under_sampled_or_mixed_cells(self):
        with self.assertRaises(ValueError):
            SamplingProtocol(min_rounds_per_query_platform=2)

        with self.assertRaises(ValueError):
            SamplingProtocol(separate_modes=False)

        with self.assertRaises(ValueError):
            SamplingProtocol(cadence_days=(0, 7, 30), retest_days=(7, 30))

    def test_sampling_cells_expand_each_query_platform_mode_day(self):
        plan = generate_query_plan(
            brand="KK",
            product="GEO tool",
            platform_priorities={"chatgpt": 1.0},
        )
        cells = sampling_cells_for_plan(plan)
        unique_queries = {variant.text for variant in plan.variants}

        self.assertEqual(len(unique_queries) * 1 * 2 * 4, len(cells))
        self.assertTrue(all(cell.min_rounds == 3 for cell in cells))
        self.assertEqual({"baseline", "retest"}, {cell.phase for cell in cells})


if __name__ == "__main__":
    unittest.main()
