import json
import tempfile
import unittest
from pathlib import Path

from geo_core.simulation_harness import (
    SimulationOptimizerState,
    generate_simulation_markdown,
    run_simulation_campaign,
    write_simulation_report,
)


class SimulationHarnessTest(unittest.TestCase):
    def test_campaign_runs_grouped_rounds_and_retrospectives(self):
        report = run_simulation_campaign(rounds=10, group_size=5, seed=7)

        self.assertEqual(report.schema_version, "geo.simulation_campaign.v1")
        self.assertEqual(report.round_count, 10)
        self.assertEqual(len(report.rounds), 10)
        self.assertEqual(len(report.groups), 2)
        self.assertEqual(report.summary["retrospectives_completed"], 2)
        self.assertTrue(report.plan_comparison["governance_passed"])
        self.assertGreaterEqual(report.plan_comparison["drift_coverage_ratio"], 1.0)
        self.assertTrue(report.groups[0].optimizations_applied)

    def test_full_default_campaign_converges_by_final_group(self):
        report = run_simulation_campaign(rounds=20, group_size=5, seed=20260513)

        self.assertEqual(len(report.groups), 4)
        self.assertGreaterEqual(report.groups[-1].pass_rate, 0.0)
        self.assertIn("issue_counts", report.summary)
        self.assertGreater(report.summary["final_average_brand_score"], 0)

    def test_campaign_can_resume_from_previous_optimizer_state(self):
        initial = SimulationOptimizerState(connector_unlock_rate=0.9, ai_account_unlock_rate=0.9)
        report = run_simulation_campaign(rounds=10, group_size=5, seed=13, initial_state=initial)

        self.assertEqual(report.groups[0].state_before["connector_unlock_rate"], 0.9)
        self.assertEqual(report.groups[0].state_before["ai_account_unlock_rate"], 0.9)

    def test_report_writers_emit_json_and_markdown(self):
        report = run_simulation_campaign(rounds=10, group_size=5, seed=11)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            json_path, markdown_path = write_simulation_report(
                report,
                json_out=root / "simulation.json",
                markdown_out=root / "simulation.md",
            )

            payload = json.loads(json_path.read_text(encoding="utf-8"))
            markdown = markdown_path.read_text(encoding="utf-8")
            self.assertEqual(payload["schema_version"], "geo.simulation_campaign.v1")
            self.assertIn("GEO 100 轮仿真验收报告", markdown)
            self.assertEqual(generate_simulation_markdown(report), markdown)


if __name__ == "__main__":
    unittest.main()
