import unittest

from geo_core.failure_diagnosis import diagnose_failure, diagnose_site_adoption, map_diagnosis_to_actions
from geo_core.models import EvidenceBundle, EvidenceSpan
from geo_core.site_adoption_audit import audit_site


class FailureDiagnosisTest(unittest.TestCase):
    def test_no_evidence_returns_uncertain(self):
        audit = audit_site(base_url="https://alpha.example")
        diagnoses = diagnose_site_adoption(audit, None)

        self.assertEqual(diagnoses[0].failure_type, "uncertain")

    def test_evidence_backed_diagnosis(self):
        evidence = EvidenceBundle(
            evidence_types=["crawl_result"],
            source_ids=["crawl_1"],
            spans=[EvidenceSpan("blocked", 0, 7)],
            confidence=0.9,
        )
        audit = audit_site(base_url="https://alpha.example", robots_txt="User-agent: GPTBot\nDisallow: /\n")
        diagnoses = diagnose_site_adoption(audit, evidence)

        self.assertTrue(any(d.failure_type == "crawl_failure" for d in diagnoses))
        self.assertTrue(all(d.evidence for d in diagnoses))

    def test_general_no_evidence_returns_uncertain(self):
        diagnoses = diagnose_failure(None)

        self.assertEqual(1, len(diagnoses))
        self.assertEqual("uncertain", diagnoses[0].failure_type)
        self.assertFalse(diagnoses[0].deterministic)
        self.assertEqual(0.0, diagnoses[0].confidence)

    def test_general_diagnosis_binds_evidence_and_action_mapping(self):
        evidence = EvidenceBundle(
            evidence_types=["schema_check"],
            source_ids=["schema_1"],
            spans=[EvidenceSpan("missing Product schema", 0, 22)],
            confidence=0.9,
            metadata={"coverage": 0.4},
        )

        diagnosis = diagnose_failure(evidence)[0]

        self.assertEqual("structured_data_gap", diagnosis.failure_type)
        self.assertTrue(diagnosis.deterministic)
        self.assertIs(evidence, diagnosis.evidence)
        self.assertGreater(diagnosis.confidence, 0)
        self.assertIn("fix_schema", map_diagnosis_to_actions(diagnosis))

    def test_general_diagnosis_covers_final_plan_taxonomy(self):
        evidence = EvidenceBundle(
            evidence_types=[
                "crawl_result",
                "bot_log",
                "schema_check",
                "claim_match",
                "content_artifact",
                "citation",
                "competitor_comparison",
                "raw_answer",
            ],
            source_ids=["run_1", "schema_1", "citation_1"],
            spans=[EvidenceSpan("taxonomy evidence", 0, 17)],
            confidence=0.9,
            metadata={
                "blocked": True,
                "coverage": 0.4,
                "brand_alias_conflict": True,
                "missing_case_studies": 1,
                "third_party_source_count": 1,
                "competitor_third_party_source_count": 4,
                "competitor_citation_delta": 2,
                "query_intent_mismatch": True,
                "negative_mention_rate": 0.35,
                "stale_updated_at_days": 365,
                "platform_preference_gap": True,
                "risky_claims": 2,
                "unsupported_claims": 1,
                "brand_missing": True,
            },
        )

        failure_types = {diagnosis.failure_type for diagnosis in diagnose_failure(evidence)}

        expected = {
            "crawler_access_blocked",
            "structured_data_gap",
            "entity_confusion",
            "evidence_gap",
            "weak_source_authority",
            "competitor_source_advantage",
            "content_intent_mismatch",
            "reputation_pollution",
            "freshness_gap",
            "platform_preference_mismatch",
            "compliance_risk",
            "narrative_evidence_gap",
            "low_ai_recommendation_visibility",
        }
        self.assertTrue(expected.issubset(failure_types))
        self.assertIn("legal_review", map_diagnosis_to_actions(next(d for d in diagnose_failure(evidence) if d.failure_type == "compliance_risk")))


if __name__ == "__main__":
    unittest.main()
