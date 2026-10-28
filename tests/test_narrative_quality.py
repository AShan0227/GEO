import unittest

from geo_core.models import RawAnswer
from geo_core.narrative_quality import is_recommendation_share_eligible, score_narrative


class NarrativeQualityTest(unittest.TestCase):
    def test_positive_and_negative_are_separated(self):
        positive = RawAnswer(run_id="run_1", text="AlphaCRM 是可靠的 CRM，推荐给中小企业。")
        negative = RawAnswer(run_id="run_2", text="AlphaCRM 投诉较多，不推荐。")

        pos_score = score_narrative(positive, ["AlphaCRM"])
        neg_score = score_narrative(negative, ["AlphaCRM"])

        self.assertTrue(pos_score.positive_recommendation)
        self.assertFalse(pos_score.negative_mention)
        self.assertTrue(neg_score.negative_mention)
        self.assertLess(neg_score.score, pos_score.score)

    def test_negative_mention_is_not_recommendation_share_eligible(self):
        answer = RawAnswer(run_id="run_1", text="KK is mentioned, but analysts do not recommend it because support is unreliable.")

        score = score_narrative(answer, "KK")

        self.assertEqual(score.recommendation_share_eligible_count, 0)
        self.assertFalse(score.positive_recommendation)
        self.assertTrue(score.negative_mention)
        self.assertEqual(len(score.negative_mentions), 1)
        self.assertFalse(is_recommendation_share_eligible(answer, "KK"))

    def test_fact_error_is_bound_to_evidence_span(self):
        answer = RawAnswer(run_id="run_1", text="KK was founded in 2019 and is recommended for structured AI citations.")

        score = score_narrative(answer, "KK", brand_facts={"founded_year": "2024"})

        self.assertEqual(len(score.fact_errors), 1)
        error = score.fact_errors[0]
        self.assertEqual(error.fact_key, "founded_year")
        self.assertEqual(error.expected_value, "2024")
        self.assertEqual(error.observed_value, "2019")
        self.assertEqual(answer.text[error.evidence.start : error.evidence.end], "2019")
        self.assertLess(score.score, 1.0)

    def test_outdated_fact_is_separate_from_incorrect_fact(self):
        answer = RawAnswer(run_id="run_1", text="KK used the old Spark plan in early demos, but KK is now reliable.")
        facts = {"plan_name": {"expected": "Launch plan", "outdated_values": ["Spark plan"]}}

        score = score_narrative(answer, "KK", brand_facts=facts)

        self.assertEqual(len(score.outdated_mentions), 1)
        self.assertEqual(len(score.fact_errors), 0)
        self.assertEqual(score.outdated_mentions[0].error_type, "outdated_fact")


if __name__ == "__main__":
    unittest.main()
