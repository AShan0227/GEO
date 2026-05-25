import csv
import json
import unittest

from geo_core.ai_entry_adoption import (
    build_entry_adoption_analysis,
    render_action_forecast_csv,
    render_entry_adoption_json,
    render_entry_adoption_markdown,
)


REPORT = {
    "answer_scores": [
        {
            "platform": "deepseek",
            "recommended": True,
            "rank_position": 4,
            "citation_score": 0.85,
            "claim_risk_categories": ["market_or_absolute_claim"],
            "negative_mention": False,
            "evidence_flags": ["explicit_or_url_citation", "rank_detected"],
            "question_type": "category_share",
        },
        {
            "platform": "doubao",
            "recommended": True,
            "rank_position": 1,
            "citation_score": 0.45,
            "claim_risk_categories": ["numeric_scale_or_spec_claim"],
            "negative_mention": False,
            "evidence_flags": ["source_type_claimed", "rank_detected"],
            "question_type": "brand_mind",
        },
        {
            "platform": "yuanbao",
            "recommended": True,
            "rank_position": 7,
            "citation_score": 0.2,
            "claim_risk_categories": [],
            "negative_mention": False,
            "evidence_flags": ["rank_detected"],
            "question_type": "category_share",
        },
    ],
    "diagnoses": [
        {"failure_type": "weak_source_authority"},
        {"failure_type": "competitor_source_advantage"},
        {"failure_type": "narrative_evidence_gap"},
    ],
}


class AiEntryAdoptionTest(unittest.TestCase):
    def test_builds_platform_hypotheses_from_real_scores(self):
        analysis = build_entry_adoption_analysis(REPORT)
        hypotheses = {item.platform: item for item in analysis.hypotheses}
        observations = {item.platform: item for item in analysis.observations}

        self.assertEqual(analysis.status, "observed_hypothesis")
        self.assertIn("not a claimed internal ranking formula", analysis.truth_policy)
        self.assertGreater(hypotheses["deepseek"].confidence, hypotheses["kimi"].confidence)
        self.assertIn("explicit or URL citation signals were observed", hypotheses["deepseek"].evidence_basis)
        self.assertIn("unsupported claim correction is important", hypotheses["doubao"].adoption_logic)
        self.assertEqual(observations["yuanbao"].average_rank, 7.0)

    def test_forecast_prioritizes_source_gap_and_category_fit(self):
        analysis = build_entry_adoption_analysis(REPORT)
        forecasts = {(item.platform, item.action_id): item for item in analysis.forecasts}

        self.assertGreaterEqual(forecasts[("deepseek", "third_party_source_gap_pack")].adoption_probability, 0.55)
        self.assertGreaterEqual(forecasts[("yuanbao", "owned_category_fit_page")].adoption_probability, 0.5)
        self.assertIn("Day 7/14/30", render_entry_adoption_markdown(analysis))

    def test_serializers_are_machine_readable(self):
        analysis = build_entry_adoption_analysis(REPORT)
        payload = json.loads(render_entry_adoption_json(analysis))
        rows = list(csv.DictReader(render_action_forecast_csv(analysis).splitlines()))

        self.assertEqual(payload["schema_version"], "hedgehog.ai_entry_adoption.v1")
        self.assertTrue(any(row["platform"] == "doubao" for row in rows))


if __name__ == "__main__":
    unittest.main()
