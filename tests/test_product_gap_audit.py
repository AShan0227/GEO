import json
import tempfile
import unittest
from pathlib import Path

from geo_core.product_gap_audit import (
    audit_product_design_coverage,
    render_product_gap_audit_json,
    render_product_gap_audit_markdown,
)


class ProductGapAuditTest(unittest.TestCase):
    def test_audit_flags_blackbox_and_governance_gap(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "governance").mkdir()
            (root / "governance" / "registry.json").write_text(
                json.dumps({"feature_contracts": [{"feature_id": "ai_ranking_lab"}]}),
                encoding="utf-8",
            )
            (root / "geo_core").mkdir()
            (root / "geo_core" / "real_project_runner.py").write_text("# no memory integration", encoding="utf-8")

            audit = audit_product_design_coverage(repo_root=root, real_run_payload={"capture_count": 2, "answer_scores": []})
            gaps = {item.capability_id: item for item in audit.gaps}

            self.assertEqual(audit.status, "blocked_for_claimed_full_product")
            self.assertEqual(gaps["blackbox_repeated_probe"].status, "missing")
            self.assertEqual(gaps["governance_contract_for_new_modules"].status, "missing")
            self.assertEqual(gaps["content_experiment_library"].status, "missing")
            self.assertGreater(audit.summary["p0_open"], 0)

    def test_content_experiment_library_is_tracked_as_planned_capability(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "governance").mkdir()
            (root / "governance" / "registry.json").write_text(
                json.dumps(
                    {
                        "feature_contracts": [{"feature_id": "content_experiment_library"}],
                        "implementation_contracts": [
                            {
                                "feature_id": "content_experiment_library",
                                "planned_files": ["geo_core/content_experiment.py"],
                                "test_files": ["tests/test_content_experiment.py"],
                            }
                        ],
                        "requirements": [
                            {
                                "requirement_id": "req_content_experiment_library",
                                "feature_ids": ["content_experiment_library"],
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )
            (root / "geo_core").mkdir()
            (root / "geo_core" / "real_project_runner.py").write_text("", encoding="utf-8")
            (root / "docs").mkdir()
            (root / "docs" / "FINAL_DEVELOPMENT_FLOW.md").write_text(
                "规模化发布不是北极星\nContentExperimentJob\n", encoding="utf-8"
            )
            (root / "docs" / "COMMERCIALIZATION_PLAYBOOK.md").write_text(
                "内容动作和 AI 反馈的实验数据库\n", encoding="utf-8"
            )

            audit = audit_product_design_coverage(repo_root=root, real_run_payload={})
            gaps = {item.capability_id: item for item in audit.gaps}

            self.assertEqual(gaps["content_experiment_library"].status, "partial")
            self.assertEqual(gaps["content_experiment_library"].gap_type, "not_built")
            self.assertIn("geo_core/content_experiment.py", "; ".join(gaps["content_experiment_library"].current_evidence))

    def test_content_experiment_library_is_covered_when_runtime_and_tests_exist(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "governance").mkdir()
            (root / "governance" / "registry.json").write_text(
                json.dumps(
                    {
                        "feature_contracts": [{"feature_id": "content_experiment_library"}],
                        "implementation_contracts": [
                            {
                                "feature_id": "content_experiment_library",
                                "implementation_status": "implemented",
                                "planned_files": ["geo_core/content_experiment.py"],
                                "test_files": ["tests/test_content_experiment.py"],
                            }
                        ],
                        "requirements": [
                            {
                                "requirement_id": "req_content_experiment_library",
                                "feature_ids": ["content_experiment_library"],
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )
            (root / "geo_core").mkdir()
            (root / "geo_core" / "real_project_runner.py").write_text("", encoding="utf-8")
            (root / "geo_core" / "content_experiment.py").write_text("# implemented", encoding="utf-8")
            (root / "tests").mkdir()
            (root / "tests" / "test_content_experiment.py").write_text("# covered", encoding="utf-8")
            (root / "docs").mkdir()
            (root / "docs" / "FINAL_DEVELOPMENT_FLOW.md").write_text(
                "规模化发布不是北极星\nContentExperimentJob\n", encoding="utf-8"
            )
            (root / "docs" / "COMMERCIALIZATION_PLAYBOOK.md").write_text(
                "内容动作和 AI 反馈的实验数据库\n", encoding="utf-8"
            )

            audit = audit_product_design_coverage(repo_root=root, real_run_payload={})
            gaps = {item.capability_id: item for item in audit.gaps}

            self.assertEqual(gaps["content_experiment_library"].status, "covered")
            self.assertEqual(gaps["content_experiment_library"].gap_type, "not_in_main_path")

    def test_renderers_are_stable(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "governance").mkdir()
            (root / "governance" / "registry.json").write_text(
                json.dumps({"feature_contracts": []}),
                encoding="utf-8",
            )
            (root / "geo_core").mkdir()
            (root / "geo_core" / "real_project_runner.py").write_text("", encoding="utf-8")

            audit = audit_product_design_coverage(repo_root=root, real_run_payload={})
            payload = json.loads(render_product_gap_audit_json(audit))
            markdown = render_product_gap_audit_markdown(audit)

            self.assertEqual(payload["schema_version"], "hedgehog.product_gap_audit.v1")
            self.assertIn("刺猬产品方案差距审计", markdown)
            self.assertTrue(payload["gaps"])


if __name__ == "__main__":
    unittest.main()
