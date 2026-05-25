import unittest

from geo_core.content_methodology import ContentSignals, score_content_methodology


class ContentMethodologyTest(unittest.TestCase):
    def test_strong_content_scores_high_and_low_risk(self):
        result = score_content_methodology(
            ContentSignals(
                real_experience=True,
                clear_conclusion=True,
                verifiable_data_points=4,
                case_count=2,
                has_comparison_table=True,
                has_faq=True,
                parameter_count=6,
                has_pricing=True,
                third_party_proof_count=3,
                updated_at="2026-05-01",
                heading_levels=3,
                max_paragraph_words=65,
            ),
            today="2026-05-13",
        )

        self.assertGreater(result.citation_readiness, 0.85)
        self.assertLess(result.review_risk, 0.15)
        self.assertEqual((), result.human_required_fields)
        self.assertEqual((), result.machine_tasks)

    def test_weak_content_scores_low_and_requests_human_and_machine_work(self):
        result = score_content_methodology(
            {
                "real_experience": False,
                "clear_conclusion": False,
                "verifiable_data_points": 0,
                "case_count": 0,
                "has_comparison_table": False,
                "has_faq": False,
                "parameter_count": 1,
                "has_pricing": False,
                "third_party_proof_count": 0,
                "updated_at": "2023-01-01",
                "heading_levels": 1,
                "max_paragraph_words": 180,
                "compliance_risk_terms": ["guaranteed cure"],
            },
            today="2026-05-13",
        )

        self.assertLess(result.citation_readiness, 0.35)
        self.assertGreater(result.review_risk, 0.65)
        self.assertIn("real_experience", result.human_required_fields)
        self.assertIn("verifiable_data", result.human_required_fields)
        self.assertIn("third_party_proof", result.human_required_fields)
        self.assertIn("compliance_review", result.human_required_fields)
        self.assertIn("build_comparison_table", result.machine_tasks)
        self.assertIn("add_faq_section", result.machine_tasks)
        self.assertIn("split_long_paragraphs", result.machine_tasks)

    def test_synonym_inputs_are_supported(self):
        result = score_content_methodology(
            {
                "firsthand_experience": True,
                "explicit_conclusion": True,
                "data_points": ["retention 72%", "NPS 51"],
                "cases": ["case A"],
                "comparison_table": True,
                "faq": True,
                "parameters": ["size", "weight", "battery"],
                "price": True,
                "third_party_sources": ["press", "directory"],
                "last_updated": "2026/04/01",
                "has_heading_hierarchy": True,
                "short_paragraphs": True,
            },
            today="2026-05-13",
        )

        self.assertGreater(result.citation_readiness_score, 0.65)
        self.assertLess(result.review_risk, 0.35)


if __name__ == "__main__":
    unittest.main()
