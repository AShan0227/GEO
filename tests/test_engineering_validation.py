import json
import tempfile
import unittest
from pathlib import Path

from geo_core.engineering_validation import (
    build_300_validation_tasks,
    build_benchmark_catalog,
    build_open_source_comparisons,
    generate_1000_iteration_markdown,
    generate_engineering_validation_markdown,
    run_1000_iteration_campaign,
    run_300_validation_campaign,
    write_1000_iteration_report,
    write_engineering_validation_report,
)


class EngineeringValidationTest(unittest.TestCase):
    def test_builds_300_specified_tasks(self):
        tasks = build_300_validation_tasks()

        self.assertEqual(len(tasks), 300)
        self.assertEqual(tasks[0].task_id, "EVT-001")
        self.assertEqual(tasks[-1].task_id, "EVT-300")
        self.assertEqual(len({task.category_id for task in tasks}), 20)
        self.assertTrue(any(task.benchmark_ids for task in tasks))
        self.assertTrue(any(task.source_project_ids for task in tasks))

    def test_benchmarks_and_open_source_catalog_are_available_without_clones(self):
        benchmarks = build_benchmark_catalog()
        with tempfile.TemporaryDirectory() as tmp:
            projects = build_open_source_comparisons(Path(tmp))

        self.assertGreaterEqual(len(benchmarks), 8)
        self.assertTrue(any(item.benchmark_id == "geo_bench" for item in benchmarks))
        self.assertEqual(len(projects), 4)
        self.assertTrue(all(project.scan_status in {"missing_local_clone", "scanned"} for project in projects))

    def test_campaign_runs_grouped_validation_and_writes_reports(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            report = run_300_validation_campaign(task_count=40, group_size=10, external_root=root / "external")
            json_path, markdown_path = write_engineering_validation_report(
                report,
                json_out=root / "validation.json",
                markdown_out=root / "validation.md",
            )

            self.assertEqual(report.schema_version, "geo.engineering_validation.v1")
            self.assertEqual(report.task_count, 40)
            self.assertEqual(len(report.groups), 4)
            self.assertEqual(report.summary["fail_count"], 0)
            self.assertGreaterEqual(report.summary["non_blocking_pass_rate"], 1.0)
            payload = json.loads(json_path.read_text(encoding="utf-8"))
            markdown = markdown_path.read_text(encoding="utf-8")
            self.assertEqual(payload["schema_version"], "geo.engineering_validation.v1")
            self.assertIn("GEO 300 条工程验证报告", markdown)
            self.assertEqual(generate_engineering_validation_markdown(report), markdown)

    def test_1000_iteration_campaign_runs_batches_and_carries_state(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            report = run_1000_iteration_campaign(
                total_rounds=20,
                batch_rounds=10,
                simulation_group_size=5,
                validation_tasks_per_batch=10,
                validation_group_size=10,
                external_root=root / "external",
            )
            json_path, markdown_path = write_1000_iteration_report(
                report,
                json_out=root / "stress.json",
                markdown_out=root / "stress.md",
            )

            self.assertEqual(report.schema_version, "geo.iteration_stress_campaign.v1")
            self.assertEqual(report.total_simulation_rounds, 20)
            self.assertEqual(len(report.batches), 2)
            self.assertEqual(report.summary["validation_fail_count"], 0)
            self.assertEqual(report.batches[1].optimizer_state_before, report.batches[0].optimizer_state_after)
            payload = json.loads(json_path.read_text(encoding="utf-8"))
            markdown = markdown_path.read_text(encoding="utf-8")
            self.assertEqual(payload["schema_version"], "geo.iteration_stress_campaign.v1")
            self.assertIn("GEO 1000 轮迭代压力验收报告", markdown)
            self.assertEqual(generate_1000_iteration_markdown(report), markdown)


if __name__ == "__main__":
    unittest.main()
