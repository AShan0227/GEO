import json
import tempfile
import unittest
from pathlib import Path

from geo_core.browser_ui_executor import (
    BrowserExecutionConfig,
    prepare_browser_login,
    render_browser_sampling_json,
    run_browser_sampling_from_csv,
    select_browser_sampling_tasks,
)


class BrowserUiExecutorTest(unittest.TestCase):
    def test_selects_supported_platform_tasks(self):
        rows = (
            {"task_id": "t1", "platform": "doubao", "query_text": "q1"},
            {"task_id": "t2", "platform": "unknown", "query_text": "q2"},
            {"task_id": "t3", "platform": "kimi", "query_text": "q3"},
        )

        selected = select_browser_sampling_tasks(rows, execute_limit=2, platforms=("doubao", "kimi"))

        self.assertEqual([row["task_id"] for row in selected], ["t1", "t3"])

    def test_runner_writes_real_capture_record_with_snapshot_metadata(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            tasks_csv = root / "tasks.csv"
            tasks_csv.write_text(
                "task_id,campaign_id,project_id,brand,round_index,conversation_index,platform,query_family,variable_under_test,collection_mode,query_text,hypothesis,account_strategy,status\n"
                "task_1,camp,p1,Alpha,1,1,doubao,brand_entity,entity,target_ai_ui_or_api,Alpha 是什么？,hypothesis,account,queued\n",
                encoding="utf-8",
            )

            def fake_runner(request):
                self.assertEqual(request["manualInterventionWaitMs"], 600000)
                screenshot = root / "shot.png"
                snapshot = root / "page.html"
                screenshot.write_bytes(b"png")
                snapshot.write_text("<html>answer</html>", encoding="utf-8")
                return {
                    "status": "completed",
                    "answer_text": f"answer for {request['queryText']}",
                    "citations": ["https://alpha.example/facts"],
                    "screenshot_path": str(screenshot),
                    "page_snapshot_path": str(snapshot),
                    "model_version": "web-ui-live",
                }

            report = run_browser_sampling_from_csv(
                tasks_csv=tasks_csv,
                config=BrowserExecutionConfig(
                    output_dir=root / "captures",
                    user_data_root=root / "profiles",
                    script_path=root / "sampler.mjs",
                    manual_intervention_wait_ms=600000,
                    runner=fake_runner,
                ),
                execute_limit=1,
            )
            payload = json.loads(render_browser_sampling_json(report))
            capture_path = Path(report.results[0].capture_path)
            capture = json.loads(capture_path.read_text(encoding="utf-8"))

            self.assertEqual(payload["schema_version"], "hedgehog.browser_sampling_run.v1")
            self.assertEqual(report.completed_count, 1)
            self.assertEqual(capture["capture_mode"], "web_or_app_ui")
            self.assertEqual(capture["citations"], ["https://alpha.example/facts"])
            self.assertTrue(capture["screenshot_path"])

    def test_dry_run_does_not_attempt_browser(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            tasks_csv = root / "tasks.csv"
            tasks_csv.write_text(
                "task_id,project_id,platform,query_text\n"
                "task_1,p1,deepseek,Alpha 是什么？\n",
                encoding="utf-8",
            )

            report = run_browser_sampling_from_csv(
                tasks_csv=tasks_csv,
                config=BrowserExecutionConfig(
                    output_dir=root / "captures",
                    user_data_root=root / "profiles",
                    script_path=root / "sampler.mjs",
                ),
                execute_limit=1,
                dry_run=True,
            )

            self.assertTrue(report.dry_run)
            self.assertEqual(report.attempted_count, 0)
            self.assertEqual(report.results[0].status, "dry_run_selected")

    def test_login_prepare_uses_platform_profile_without_capture_record(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            def fake_runner(request):
                self.assertTrue(request["loginOnly"])
                self.assertEqual(request["platform"], "deepseek")
                self.assertIn("deepseek", request["userDataDir"])
                screenshot = root / "login.png"
                snapshot = root / "login.html"
                screenshot.write_bytes(b"png")
                snapshot.write_text("<html>logged in</html>", encoding="utf-8")
                return {
                    "status": "login_prepare_completed",
                    "screenshot_path": str(screenshot),
                    "page_snapshot_path": str(snapshot),
                    "citations": [],
                }

            report = prepare_browser_login(
                platforms=("deepseek",),
                config=BrowserExecutionConfig(
                    output_dir=root / "captures",
                    user_data_root=root / "profiles",
                    script_path=root / "sampler.mjs",
                    runner=fake_runner,
                ),
                login_wait_ms=1000,
            )

            self.assertEqual(report.status, "completed")
            self.assertEqual(report.completed_count, 1)
            self.assertEqual(report.results[0].status, "login_prepare_completed")
            self.assertEqual(report.results[0].capture_path, "")


if __name__ == "__main__":
    unittest.main()
