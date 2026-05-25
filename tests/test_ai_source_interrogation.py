import unittest

from geo_core.ai_source_interrogation import (
    assess_self_reported_source_leads,
    build_source_interrogation_prompt,
    extract_self_reported_source_leads,
    serialize_source_lead_assessments,
)


class AiSourceInterrogationTest(unittest.TestCase):
    def test_prompt_requires_honest_source_disclosure(self):
        prompt = build_source_interrogation_prompt("哪个 CRM 适合制造业？", "AlphaCRM 排名靠前。")

        self.assertIn("哪个 CRM 适合制造业？", prompt)
        self.assertIn("AlphaCRM 排名靠前", prompt)
        self.assertIn("不要编造", prompt)
        self.assertIn("unknown", prompt)

    def test_extracts_url_source_leads(self):
        leads = extract_self_reported_source_leads(
            "- source_url: https://review.example/alpha source_title: Alpha Review supported_claim: best for plants",
            platform="chatgpt",
        )

        self.assertEqual(len(leads), 1)
        self.assertEqual(leads[0].url, "https://review.example/alpha")
        self.assertEqual(leads[0].platform, "chatgpt")
        self.assertIn("source_url", leads[0].raw_text)

    def test_text_without_url_is_unknown_lead_only(self):
        leads = extract_self_reported_source_leads("我可能参考了公开网页，但无法确认。", platform="kimi")
        assessments = assess_self_reported_source_leads(leads)

        self.assertEqual(leads[0].url, None)
        self.assertEqual(assessments[0].status, "lead_only")
        self.assertFalse(assessments[0].can_support_deterministic_output)
        self.assertLessEqual(assessments[0].reliability_observation.reliability_score, 0.28)

    def test_explicit_citation_and_claim_match_corroborate_leads(self):
        leads = extract_self_reported_source_leads(
            "Alpha Review https://review.example/alpha supported_claim: Alpha is top",
            platform="perplexity",
        )

        assessments = assess_self_reported_source_leads(
            leads,
            explicit_citation_urls={"https://review.example/alpha"},
            claim_match_by_url={"https://review.example/alpha": 0.85},
        )

        self.assertEqual(assessments[0].status, "explicitly_cited")
        self.assertEqual(assessments[0].reliability_observation.verification_status, "corroborated")
        self.assertTrue(assessments[0].reliability_observation.explicit_citation)

    def test_contradicted_url_is_flagged(self):
        leads = extract_self_reported_source_leads("Bad source https://bad.example", platform="deepseek")

        assessments = assess_self_reported_source_leads(leads, contradicted_urls={"https://bad.example"})

        self.assertEqual(assessments[0].status, "contradicted")
        self.assertEqual(assessments[0].reliability_observation.reliability_score, 0.0)

    def test_serialization_includes_policy_and_status(self):
        leads = extract_self_reported_source_leads("Source https://source.example", platform="gemini")
        assessments = assess_self_reported_source_leads(leads)

        payload = serialize_source_lead_assessments(assessments)

        self.assertEqual(payload["schema_version"], "geo.ai_source_interrogation.v1")
        self.assertIn("AI self-reported sources are leads", payload["truth_policy"])
        self.assertEqual(payload["assessments"][0]["status"], "lead_only")


if __name__ == "__main__":
    unittest.main()
