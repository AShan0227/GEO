import unittest

from geo_core.brand_score import (
    AI_BRAND_SCORE_FORMULA,
    OutcomeScore,
    ScoreObservation,
    compute_ai_brand_score,
    platform_weight_for,
)
from geo_core.query_strategy import build_query_weight


class BrandScoreTests(unittest.TestCase):
    def test_ai_brand_score_breakdown_uses_formula_terms(self):
        outcome = OutcomeScore(
            recommendation=1.0,
            rank=0.8,
            narrative=0.7,
            citation=0.6,
            competitor_delta=0.5,
        )
        result = compute_ai_brand_score(
            [
                ScoreObservation(
                    query_id="q1",
                    query_text="best GEO tool",
                    platform="chatgpt",
                    query_weight=2.0,
                    platform_weight=0.5,
                    outcome=outcome,
                    confidence=0.8,
                )
            ]
        )

        expected_outcome = 0.3 + 0.16 + 0.14 + 0.09 + 0.075

        self.assertEqual(AI_BRAND_SCORE_FORMULA, result.formula)
        self.assertAlmostEqual(expected_outcome * 2.0 * 0.5 * 0.8, result.total_score)
        self.assertEqual(1, len(result.breakdown))
        self.assertEqual("q1", result.breakdown[0]["query_id"])
        self.assertAlmostEqual(expected_outcome, result.breakdown[0]["outcome_score"])
        self.assertIn("competitor_delta", result.breakdown[0]["outcome_components"])
        self.assertEqual(2.0, result.breakdown[0]["formula_terms"]["QueryWeight"])

    def test_platform_weights_change_contribution(self):
        outcome = OutcomeScore(
            recommendation=1.0,
            rank=1.0,
            narrative=1.0,
            citation=1.0,
            competitor_delta=1.0,
        )
        result = compute_ai_brand_score(
            [
                ScoreObservation(query_id="q1", platform="chatgpt", outcome=outcome, confidence=1.0),
                ScoreObservation(query_id="q2", platform="niche_ai", outcome=outcome, confidence=1.0),
            ],
            platform_weights={"chatgpt": 1.0, "niche_ai": 0.4},
        )

        self.assertEqual(1.0, platform_weight_for("chatgpt"))
        self.assertEqual(0.4, result.breakdown[1]["platform_weight"])
        self.assertAlmostEqual(1.4, result.total_score)

    def test_missing_confidence_is_downweighted(self):
        outcome = OutcomeScore(
            recommendation=1.0,
            rank=1.0,
            narrative=1.0,
            citation=1.0,
            competitor_delta=1.0,
        )
        observed = compute_ai_brand_score(
            [ScoreObservation(query_id="q1", platform="chatgpt", outcome=outcome, confidence=1.0)]
        )
        missing = compute_ai_brand_score(
            [ScoreObservation(query_id="q1", platform="chatgpt", outcome=outcome, confidence=None)]
        )

        self.assertEqual("missing_default_downweighted", missing.breakdown[0]["confidence_source"])
        self.assertEqual(0.5, missing.breakdown[0]["confidence"])
        self.assertAlmostEqual(observed.total_score * 0.5, missing.total_score)

    def test_query_weight_object_can_feed_brand_score(self):
        query_weight = build_query_weight("risk_defense", ["risk defense"])
        outcome = OutcomeScore(
            recommendation=0.4,
            rank=0.5,
            narrative=0.8,
            citation=0.7,
            competitor_delta=0.9,
        )
        result = compute_ai_brand_score(
            [
                ScoreObservation(
                    query_id="risk-q",
                    platform="perplexity",
                    query_weight=query_weight,
                    outcome=outcome,
                    confidence=0.75,
                )
            ]
        )

        self.assertEqual(query_weight.total, result.breakdown[0]["query_weight"])
        self.assertGreater(result.breakdown[0]["contribution"], 0)
        self.assertGreater(result.score_100, 0)

    def test_outcome_score_rejects_out_of_range_values(self):
        with self.assertRaises(ValueError):
            OutcomeScore(recommendation=1.2)

        rank_outcome = OutcomeScore.from_rank_position(
            rank_position=1,
            max_rank=10,
            recommendation=1.0,
            narrative=1.0,
            citation=1.0,
            competitor_delta=1.0,
        )
        self.assertEqual(1.0, rank_outcome.rank)


if __name__ == "__main__":
    unittest.main()
