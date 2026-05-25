import unittest

from governance.check_governance import GovernanceChecker
from governance.semantic_rules import check_semantic_rules


class GovernanceSemanticGatesTest(unittest.TestCase):
    def test_semantic_rules_pass_for_current_implemented_features(self):
        registry = {
            "implementation_contracts": [
                {"feature_id": "query_strategy", "implementation_status": "implemented"},
                {"feature_id": "product_identity_hedgehog", "implementation_status": "implemented"},
                {"feature_id": "sensitive_data_hygiene", "implementation_status": "implemented"},
                {"feature_id": "brand_score_engine", "implementation_status": "implemented"},
                {"feature_id": "systematic_evaluation_loop", "implementation_status": "implemented"},
                {"feature_id": "platform_preference_learning", "implementation_status": "implemented"},
                {"feature_id": "action_catalog", "implementation_status": "implemented"},
                {"feature_id": "action_weight_engine", "implementation_status": "implemented"},
                {"feature_id": "failure_diagnosis_engine", "implementation_status": "implemented"},
                {"feature_id": "content_methodology", "implementation_status": "implemented"},
                {"feature_id": "execution_planner", "implementation_status": "implemented"},
                {"feature_id": "ai_native_surface_builder", "implementation_status": "implemented"},
                {"feature_id": "sqlite_storage", "implementation_status": "implemented"},
                {"feature_id": "project_workflow", "implementation_status": "implemented"},
                {"feature_id": "reporting", "implementation_status": "implemented"},
                {"feature_id": "dashboard", "implementation_status": "implemented"},
                {"feature_id": "customer_project_sop", "implementation_status": "implemented"},
                {"feature_id": "source_reliability", "implementation_status": "implemented"},
                {"feature_id": "ai_source_interrogation", "implementation_status": "implemented"},
                {"feature_id": "sampling_intelligence", "implementation_status": "implemented"},
                {"feature_id": "research_collector_free_first", "implementation_status": "implemented"},
                {"feature_id": "free_public_data_sources", "implementation_status": "implemented"},
                {"feature_id": "customer_connectors", "implementation_status": "implemented"},
                {"feature_id": "ai_entry_access", "implementation_status": "implemented"},
                {"feature_id": "production_saas_infrastructure", "implementation_status": "implemented"},
                {"feature_id": "auto_execution_engine", "implementation_status": "implemented"},
                {"feature_id": "simulation_harness_100_rounds", "implementation_status": "implemented"},
                {"feature_id": "engineering_validation_300_tasks", "implementation_status": "implemented"},
                {"feature_id": "iteration_stress_1000_rounds", "implementation_status": "implemented"},
                {"feature_id": "pre_real_stress_500_rounds", "implementation_status": "implemented"},
                {"feature_id": "real_validation_readiness", "implementation_status": "implemented"},
                {"feature_id": "drift_monitor", "implementation_status": "implemented"},
                {"feature_id": "governance_harness", "implementation_status": "implemented"},
            ]
        }

        self.assertEqual(check_semantic_rules(registry, repo_root=__import__("pathlib").Path(__file__).resolve().parent.parent), [])

    def test_semantic_rule_fails_when_required_terms_are_missing(self):
        registry = {
            "implementation_contracts": [
                {"feature_id": "query_strategy", "implementation_status": "implemented"},
            ]
        }
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "geo_core").mkdir()
            (root / "geo_core" / "query_strategy.py").write_text("brand_mind = True\n", encoding="utf-8")

            errors = check_semantic_rules(registry, repo_root=root)

        self.assertTrue(errors)
        self.assertIn("SamplingProtocol", errors[0])

    def test_governance_checker_runs_semantic_gate(self):
        registry = {
            "north_star_metrics": [
                {"id": "ai_recommendation_share_lift", "definition": "x", "owner": "x"},
                {"id": "absolute_ai_rank_lift", "definition": "x", "owner": "x"},
                {"id": "ai_narrative_quality_guardrail", "definition": "x", "owner": "x"},
            ],
            "requirements": [],
            "feature_contracts": [],
            "implementation_contracts": [
                {
                    "feature_id": "query_strategy",
                    "release_phase": "release",
                    "required_for_release": False,
                    "implementation_status": "implemented",
                    "planned_files": ["geo_core/query_strategy.py"],
                    "test_files": ["tests/test_query_strategy.py"],
                    "test_plan": ["x"],
                    "acceptance_gate": "x",
                }
            ],
            "metric_contracts": [
                {
                    "metric_id": metric_id,
                    "definition": "x",
                    "formula": "x",
                    "input_data": ["x"],
                    "confidence_method": ["x"],
                    "exclusions": [],
                    "version": "v1",
                }
                for metric_id in (
                    "recommendation_share",
                    "absolute_rank",
                    "narrative_quality",
                    "citation_score",
                    "action_priority",
                    "diagnosis_confidence",
                )
            ],
            "evidence_contract": {
                "allowed_evidence_types": [
                    "raw_answer",
                    "citation",
                    "crawl_result",
                    "schema_check",
                    "bot_log",
                    "claim_match",
                    "competitor_comparison",
                    "sampling_run",
                    "surface_asset",
                    "content_artifact",
                    "retest_result",
                ],
                "must_have_for_deterministic_output": ["x"],
                "attribution_levels": ["observed", "mechanism_supported", "causal_likely"],
            },
            "review_gates": [
                {"gate_id": gate_id, "questions": ["x"], "failure_rule": "x"}
                for gate_id in (
                    "north_star_alignment",
                    "plan_traceability",
                    "evidence_integrity",
                    "metric_explainability",
                    "test_coverage",
                    "customer_language_safety",
                )
            ],
            "drift_rules": [
                {"rule_id": rule_id, "failure_message": "x"}
                for rule_id in (
                    "no_content_volume_metric",
                    "no_unbacked_diagnosis",
                    "no_unversioned_metric",
                    "no_causal_language_without_attribution",
                    "no_feature_without_north_star",
                )
            ],
        }
        checker = GovernanceChecker(registry)
        checker.check_semantic_gates()

        self.assertEqual(checker.errors, [])


if __name__ == "__main__":
    unittest.main()
