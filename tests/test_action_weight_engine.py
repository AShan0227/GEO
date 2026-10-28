import unittest

from geo_core.action_weight_engine import (
    action_candidates_for_diagnoses,
    compute_action_priority,
    validate_action_candidate,
)
from geo_core.failure_diagnosis import diagnose_failure
from geo_core.models import ActionCandidate, EvidenceBundle, EvidenceSpan


class ActionWeightEngineTest(unittest.TestCase):
    def test_action_requires_evidence_and_retest(self):
        evidence = EvidenceBundle(
            evidence_types=["schema_check"],
            source_ids=["schema_1"],
            spans=[EvidenceSpan("missing FAQ schema", 0, 18)],
            confidence=0.8,
        )
        action = ActionCandidate(
            action_id="a1",
            action_type="add_faq_schema",
            target_metric="recommendation_share",
            failure_type="extractability_failure",
            expected_mechanism="AI can extract direct answers from FAQ schema.",
            evidence=evidence,
            retest_after_days=14,
            p_effect=0.6,
            expected_lift=0.2,
            query_brand_value=0.9,
            evidence_confidence=0.8,
            cost=0.2,
            risk=0.1,
            time_delay=0.3,
            brand_value=1.4,
            business_value=1.2,
            compliance_risk=0.2,
        )
        priority = compute_action_priority(action)

        self.assertGreater(priority.score, 0)
        self.assertIn("expected_lift", priority.explanation)
        self.assertIn("brand_value", priority.explanation)
        self.assertIn("business_value", priority.explanation)
        self.assertIn("compliance_risk", priority.explanation)
        self.assertAlmostEqual(
            priority.explanation["expected_value"],
            0.6 * 0.2 * 0.9 * 1.4 * 1.2 * 0.8,
        )

    def test_action_candidate_rejects_missing_retest_plan(self):
        evidence = EvidenceBundle(
            evidence_types=["raw_answer"],
            source_ids=["answer_1"],
            spans=[EvidenceSpan("brand missing", 0, 13)],
            confidence=0.8,
        )

        with self.assertRaises(ValueError):
            ActionCandidate(
                action_id="bad",
                action_type="improve_recommendation_evidence",
                target_metric="recommendation_share",
                failure_type="low_ai_recommendation_visibility",
                expected_mechanism="Publish citable recommendation evidence.",
                evidence=evidence,
                retest_after_days=0,
                p_effect=0.4,
                expected_lift=0.05,
                query_brand_value=1.0,
                evidence_confidence=0.8,
                cost=1.0,
                risk=0.2,
                time_delay=1.0,
            )

    def test_diagnosis_actions_bind_failure_metric_evidence_and_retest_plan(self):
        evidence = EvidenceBundle(
            evidence_types=["raw_answer"],
            source_ids=["answer_1"],
            spans=[EvidenceSpan("brand missing", 0, 13)],
            confidence=0.9,
            metadata={"brand_missing": True},
        )
        diagnosis = diagnose_failure(evidence)[0]

        actions = action_candidates_for_diagnoses(
            [diagnosis],
            query_brand_value=1.5,
            brand_value=1.3,
            business_value=1.2,
        )

        self.assertEqual(1, len(actions))
        action = actions[0]
        validate_action_candidate(action)
        self.assertEqual("low_ai_recommendation_visibility", action.failure_type)
        self.assertEqual("recommendation_share", action.target_metric)
        self.assertIs(evidence, action.evidence)
        self.assertGreater(action.retest_after_days, 0)
        self.assertEqual("not_evaluated_until_retest", action.effectiveness_status)
        self.assertEqual(1.3, action.brand_value)
        self.assertEqual(1.2, action.business_value)


if __name__ == "__main__":
    unittest.main()
