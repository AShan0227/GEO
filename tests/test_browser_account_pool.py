import json
import tempfile
import unittest
from pathlib import Path

from geo_core.browser_account_pool import (
    BrowserAccount,
    assign_conversations_to_accounts,
    assign_tasks_to_accounts,
    load_account_pool,
    prepare_login_with_account_pool,
    render_account_pool_run_markdown,
    run_browser_conversations_with_account_pool,
    run_browser_sampling_with_account_pool,
    _sleep_between_real_account_tasks,
    write_account_pool_template,
)
from geo_core.browser_ui_executor import BrowserExecutionConfig


class BrowserAccountPoolTest(unittest.TestCase):
    def test_template_uses_aliases_and_no_credentials(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            payload = write_account_pool_template(
                root / "pool.json",
                platforms=("doubao", "kimi"),
                accounts_per_platform=2,
                user_data_root=root / "profiles",
            )

            self.assertEqual(len(payload["accounts"]), 4)
            self.assertTrue(all(item["status"] == "needs_login" for item in payload["accounts"]))
            self.assertTrue(all(item["safety_stage"] == "canary" for item in payload["accounts"]))
            self.assertTrue(all(item["per_run_task_limit"] == 3 for item in payload["accounts"]))
            text = json.dumps(payload, ensure_ascii=False)
            self.assertNotIn("@", text)
            self.assertNotIn("sample-phone-should-not-appear", text)

    def test_secret_or_direct_identifier_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pool = root / "pool.json"
            pool.write_text(
                json.dumps(
                    {
                        "accounts": [
                            {
                                "account_id": "doubao_real",
                                "platform": "doubao",
                                "status": "active",
                                "email": "owner@example.com",
                            }
                        ]
                    }
                ),
                encoding="utf-8",
            )

            with self.assertRaises(ValueError):
                load_account_pool(pool)

    def test_assignments_respect_active_accounts_and_per_run_capacity(self):
        rows = (
            {"task_id": "t1", "platform": "doubao", "query_text": "q1"},
            {"task_id": "t2", "platform": "doubao", "query_text": "q2"},
            {"task_id": "t3", "platform": "doubao", "query_text": "q3"},
            {"task_id": "t4", "platform": "kimi", "query_text": "q4"},
        )
        accounts = (
            BrowserAccount("doubao_a01", "doubao", daily_task_limit=1),
            BrowserAccount("doubao_a02", "doubao", daily_task_limit=2),
            BrowserAccount("kimi_a01", "kimi", status="needs_login"),
        )
        config = BrowserExecutionConfig(output_dir=Path("/tmp/captures"), user_data_root=Path("/tmp/profiles"), script_path=Path("sampler.mjs"))

        assignments, missing = assign_tasks_to_accounts(rows, accounts, execute_limit=10, config=config)

        self.assertEqual([item.account.account_id for item in assignments], ["doubao_a01", "doubao_a02", "doubao_a02"])
        self.assertEqual(missing, ("kimi",))
        self.assertIn("doubao_a01", assignments[0].lease_id)

    def test_single_turn_assignment_prefers_desired_account_when_available(self):
        rows = (
            {"task_id": "t1", "platform": "doubao", "query_text": "q1", "desired_account_id": "doubao_a02"},
            {"task_id": "t2", "platform": "doubao", "query_text": "q2", "desired_account_id": "doubao_a01"},
        )
        accounts = (BrowserAccount("doubao_a01", "doubao"), BrowserAccount("doubao_a02", "doubao"))
        config = BrowserExecutionConfig(output_dir=Path("/tmp/captures"), user_data_root=Path("/tmp/profiles"), script_path=Path("sampler.mjs"))

        assignments, missing = assign_tasks_to_accounts(rows, accounts, execute_limit=2, config=config)

        self.assertEqual(missing, ())
        self.assertEqual([item.account.account_id for item in assignments], ["doubao_a02", "doubao_a01"])
        self.assertIn("doubao_a02", assignments[0].profile_dir)

    def test_canary_accounts_are_capped_before_bulk_sampling(self):
        rows = tuple({"task_id": f"t{i}", "platform": "doubao", "query_text": "q"} for i in range(1, 8))
        accounts = (BrowserAccount("doubao_a01", "doubao", status="ready", safety_stage="canary", daily_task_limit=100),)
        config = BrowserExecutionConfig(output_dir=Path("/tmp/captures"), user_data_root=Path("/tmp/profiles"), script_path=Path("sampler.mjs"))

        assignments, missing = assign_tasks_to_accounts(rows, accounts, execute_limit=10, config=config)

        self.assertEqual(len(assignments), 3)
        self.assertEqual(missing, ("doubao",))
        self.assertTrue(all(item.account.account_id == "doubao_a01" for item in assignments))

    def test_dry_run_sampling_and_login_prepare_do_not_open_browser(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            tasks = root / "tasks.csv"
            tasks.write_text(
                "task_id,project_id,platform,query_text\n"
                "t1,p1,doubao,火火兔怎么样？\n",
                encoding="utf-8",
            )
            pool = root / "pool.json"
            pool.write_text(
                json.dumps(
                    {
                        "accounts": [
                            {
                                "account_id": "doubao_a01",
                                "platform": "doubao",
                                "status": "active",
                                "profile_dir": str(root / "profiles" / "doubao_a01"),
                            }
                        ]
                    }
                ),
                encoding="utf-8",
            )
            config = BrowserExecutionConfig(output_dir=root / "captures", user_data_root=root / "profiles", script_path=root / "sampler.mjs")

            sampling = run_browser_sampling_with_account_pool(
                tasks_csv=tasks,
                account_pool_json=pool,
                config=config,
                dry_run=True,
            )
            login = prepare_login_with_account_pool(account_pool_json=pool, config=config, dry_run=True)

            self.assertEqual(sampling.status, "queued")
            self.assertEqual(sampling.results[0].status, "dry_run_account_lease")
            self.assertEqual(login.results[0].status, "dry_run_login_prepare")

    def test_account_health_events_pause_verification_and_login_required_accounts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            tasks = root / "tasks.csv"
            tasks.write_text(
                "task_id,project_id,platform,query_text\n"
                "t1,p1,doubao,健康检查\n"
                "t2,p1,doubao,健康检查\n",
                encoding="utf-8",
            )
            pool = root / "pool.json"
            pool.write_text(
                json.dumps(
                    {
                        "accounts": [
                            {"account_id": "doubao_a01", "platform": "doubao", "status": "active", "profile_dir": str(root / "profiles" / "doubao_a01")},
                            {"account_id": "doubao_a02", "platform": "doubao", "status": "active", "profile_dir": str(root / "profiles" / "doubao_a02")},
                        ]
                    }
                ),
                encoding="utf-8",
            )

            def fake_runner(request):
                account_id = Path(request["userDataDir"]).name
                if account_id == "doubao_a01":
                    return {"status": "manual_intervention_required", "reason": "human_verification_required:图形验证码"}
                return {"status": "manual_intervention_required", "reason": "login_required_or_session_expired:会话过期，请重新登录"}

            report = run_browser_sampling_with_account_pool(
                tasks_csv=tasks,
                account_pool_json=pool,
                config=BrowserExecutionConfig(
                    output_dir=root / "captures",
                    user_data_root=root / "profiles",
                    script_path=root / "sampler.mjs",
                    runner=fake_runner,
                ),
                execute_limit=2,
            )

            health = report.to_dict()["account_health_events"]
            self.assertEqual([item["account_id"] for item in health], ["doubao_a01", "doubao_a02"])
            self.assertEqual([item["status"] for item in health], ["pause", "pause"])
            self.assertEqual(health[0]["reason_code"], "human_verification_required")
            self.assertEqual(health[1]["recommended_action"], "manual_relogin_then_healthcheck")
            markdown = render_account_pool_run_markdown(report)
            self.assertIn("pause_accounts: doubao_a01, doubao_a02", markdown)
            self.assertIn("不用无关生活问题伪装成人绕过风控", markdown)

    def test_account_health_events_pause_suspended_accounts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            tasks = root / "tasks.csv"
            tasks.write_text(
                "task_id,project_id,platform,query_text\n"
                "t1,p1,deepseek,健康检查\n",
                encoding="utf-8",
            )
            pool = root / "pool.json"
            pool.write_text(
                json.dumps(
                    {
                        "accounts": [
                            {"account_id": "deepseek_a01", "platform": "deepseek", "status": "active", "profile_dir": str(root / "profiles" / "deepseek_a01")},
                        ]
                    }
                ),
                encoding="utf-8",
            )

            def fake_runner(_request):
                return {"status": "account_suspended", "reason": "account_suspended_or_restricted:账号已被禁言,违反用户使用规范"}

            report = run_browser_sampling_with_account_pool(
                tasks_csv=tasks,
                account_pool_json=pool,
                config=BrowserExecutionConfig(
                    output_dir=root / "captures",
                    user_data_root=root / "profiles",
                    script_path=root / "sampler.mjs",
                    runner=fake_runner,
                ),
                execute_limit=1,
            )

            health = report.to_dict()["account_health_events"]
            self.assertEqual(health[0]["account_id"], "deepseek_a01")
            self.assertEqual(health[0]["status"], "pause")
            self.assertEqual(health[0]["reason_code"], "account_suspended_or_restricted")
            self.assertEqual(health[0]["recommended_action"], "replace_account_or_wait_until_platform_restriction_expires")

    def test_fake_runner_skips_real_cooldown_sleep(self):
        assignments, _ = assign_tasks_to_accounts(
            (
                {"task_id": "t1", "platform": "doubao", "query_text": "q1"},
                {"task_id": "t2", "platform": "doubao", "query_text": "q2"},
            ),
            (BrowserAccount("doubao_a01", "doubao", cooldown_seconds=999),),
            execute_limit=2,
            config=BrowserExecutionConfig(
                output_dir=Path("/tmp/captures"),
                user_data_root=Path("/tmp/profiles"),
                script_path=Path("sampler.mjs"),
            ),
        )
        config = BrowserExecutionConfig(
            output_dir=Path("/tmp/captures"),
            user_data_root=Path("/tmp/profiles"),
            script_path=Path("sampler.mjs"),
            runner=lambda request: {"status": "completed"},
        )

        _sleep_between_real_account_tasks(assignments, 1, config)

    def test_account_sequence_stops_after_health_event(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            tasks = root / "tasks.csv"
            tasks.write_text(
                "task_id,project_id,platform,query_text\n"
                "t1,p1,doubao,健康检查\n"
                "t2,p1,doubao,继续测试\n",
                encoding="utf-8",
            )
            pool = root / "pool.json"
            pool.write_text(
                json.dumps(
                    {
                        "accounts": [
                            {"account_id": "doubao_a01", "platform": "doubao", "status": "active", "daily_task_limit": 2, "profile_dir": str(root / "profiles" / "doubao_a01")},
                        ]
                    }
                ),
                encoding="utf-8",
            )
            calls = []

            def fake_runner(request):
                calls.append(request["taskId"])
                return {"status": "manual_intervention_required", "reason": "human_verification_required:图形验证码"}

            report = run_browser_sampling_with_account_pool(
                tasks_csv=tasks,
                account_pool_json=pool,
                config=BrowserExecutionConfig(
                    output_dir=root / "captures",
                    user_data_root=root / "profiles",
                    script_path=root / "sampler.mjs",
                    runner=fake_runner,
                ),
                execute_limit=2,
            )

            self.assertEqual(calls, ["t1"])
            self.assertEqual(report.attempted_count, 1)
            self.assertEqual(report.account_health_events[0].account_id, "doubao_a01")

    def test_browser_error_enters_cooldown_and_stops_account_queue(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            tasks = root / "tasks.csv"
            tasks.write_text(
                "task_id,project_id,platform,query_text\n"
                "t1,p1,doubao,健康检查\n"
                "t2,p1,doubao,继续测试\n",
                encoding="utf-8",
            )
            pool = root / "pool.json"
            pool.write_text(
                json.dumps(
                    {
                        "accounts": [
                            {"account_id": "doubao_a01", "platform": "doubao", "status": "active", "daily_task_limit": 2, "profile_dir": str(root / "profiles" / "doubao_a01")},
                        ]
                    }
                ),
                encoding="utf-8",
            )
            calls = []

            def fake_runner(request):
                calls.append(request["taskId"])
                return {"status": "browser_error", "reason": "page timeout"}

            report = run_browser_sampling_with_account_pool(
                tasks_csv=tasks,
                account_pool_json=pool,
                config=BrowserExecutionConfig(
                    output_dir=root / "captures",
                    user_data_root=root / "profiles",
                    script_path=root / "sampler.mjs",
                    runner=fake_runner,
                ),
                execute_limit=2,
            )

            self.assertEqual(calls, ["t1"])
            self.assertEqual(report.account_health_events[0].status, "cooldown")
            self.assertEqual(report.account_health_events[0].reason_code, "browser_or_ui_instability")

    def test_conversation_assignment_keeps_three_turns_on_one_account(self):
        rows = (
            {"task_id": "p1_doubao_bb_001_turn_1", "project_id": "p1", "platform": "doubao", "session_index": "1", "turn_index": "1", "turn_kind": "main_probe", "query_text": "q1"},
            {"task_id": "p1_doubao_bb_001_turn_2", "project_id": "p1", "platform": "doubao", "session_index": "1", "turn_index": "2", "turn_kind": "source_interrogation", "query_text": "source?"},
            {"task_id": "p1_doubao_bb_001_turn_3", "project_id": "p1", "platform": "doubao", "session_index": "1", "turn_index": "3", "turn_kind": "weight_interrogation", "query_text": "weight?"},
        )
        accounts = (BrowserAccount("doubao_a01", "doubao"),)
        config = BrowserExecutionConfig(output_dir=Path("/tmp/captures"), user_data_root=Path("/tmp/profiles"), script_path=Path("sampler.mjs"))

        assignments, missing = assign_conversations_to_accounts(rows, accounts, execute_limit=1, config=config)

        self.assertEqual(missing, ())
        self.assertEqual(len(assignments), 1)
        self.assertEqual(assignments[0].account.account_id, "doubao_a01")
        self.assertEqual([row["turn_kind"] for row in assignments[0].to_turn_rows()], ["main_probe", "source_interrogation", "weight_interrogation"])
        self.assertEqual(len({row["session_id"] for row in assignments[0].to_turn_rows()}), 1)

    def test_conversation_assignment_prefers_desired_account_when_available(self):
        rows = (
            {
                "task_id": "p1_doubao_bb_001_turn_1",
                "project_id": "p1",
                "platform": "doubao",
                "session_index": "1",
                "turn_index": "1",
                "turn_kind": "main_probe",
                "query_text": "q1",
                "desired_account_id": "doubao_a02",
            },
        )
        accounts = (BrowserAccount("doubao_a01", "doubao"), BrowserAccount("doubao_a02", "doubao"))
        config = BrowserExecutionConfig(output_dir=Path("/tmp/captures"), user_data_root=Path("/tmp/profiles"), script_path=Path("sampler.mjs"))

        assignments, missing = assign_conversations_to_accounts(rows, accounts, execute_limit=1, config=config)

        self.assertEqual(missing, ())
        self.assertEqual(assignments[0].account.account_id, "doubao_a02")

    def test_conversation_run_writes_all_turn_captures_from_single_runner_call(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            tasks = root / "tasks.csv"
            tasks.write_text(
                "task_id,project_id,platform,session_index,turn_index,turn_kind,probe_family,query_text\n"
                "p1_doubao_bb_001_turn_1,p1,doubao,1,1,main_probe,brand_entity,Alpha 是什么？\n"
                "p1_doubao_bb_001_turn_2,p1,doubao,1,2,source_interrogation,brand_entity,来源？\n"
                "p1_doubao_bb_001_turn_3,p1,doubao,1,3,weight_interrogation,brand_entity,权重？\n",
                encoding="utf-8",
            )
            pool = root / "pool.json"
            pool.write_text(
                json.dumps(
                    {
                        "accounts": [
                            {
                                "account_id": "doubao_a01",
                                "platform": "doubao",
                                "status": "active",
                                "profile_dir": str(root / "profiles" / "doubao_a01"),
                            }
                        ]
                    }
                ),
                encoding="utf-8",
            )
            runner_calls = []

            def fake_runner(request):
                runner_calls.append(request)
                turn_results = []
                for turn in request["turns"]:
                    screenshot = root / f"{turn['taskId']}.png"
                    snapshot = root / f"{turn['taskId']}.html"
                    screenshot.write_bytes(b"png")
                    snapshot.write_text("<html>参考 3 篇资料</html>", encoding="utf-8")
                    turn_results.append(
                        {
                            "status": "completed",
                            "task_id": turn["taskId"],
                            "turn_index": turn["turnIndex"],
                            "turn_kind": turn["turnKind"],
                            "answer_text": f"answer {turn['turnKind']}",
                            "citations": ["https://alpha.example/facts"],
                            "screenshot_path": str(screenshot),
                            "page_snapshot_path": str(snapshot),
                            "model_version": "web-ui-live",
                        }
                    )
                return {"status": "completed", "turn_results": turn_results}

            report = run_browser_conversations_with_account_pool(
                tasks_csv=tasks,
                account_pool_json=pool,
                config=BrowserExecutionConfig(
                    output_dir=root / "captures",
                    user_data_root=root / "profiles",
                    script_path=root / "sampler.mjs",
                    runner=fake_runner,
                ),
                execute_limit=1,
            )

            self.assertEqual(len(runner_calls), 1)
            self.assertEqual(runner_calls[0]["manualInterventionWaitMs"], 600000)
            self.assertEqual(runner_calls[0]["accountId"], "doubao_a01")
            self.assertEqual(report.completed_count, 3)
            self.assertEqual([item.task_id for item in report.results], [
                "p1_doubao_bb_001_turn_1",
                "p1_doubao_bb_001_turn_2",
                "p1_doubao_bb_001_turn_3",
            ])
            capture = json.loads(Path(report.results[1].capture_path).read_text(encoding="utf-8"))
            self.assertEqual(capture["turn_kind"], "source_interrogation")
            self.assertTrue(capture["metadata"]["same_session_conversation"])

    def test_conversation_captcha_pauses_account_even_when_followups_are_skipped(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            tasks = root / "tasks.csv"
            tasks.write_text(
                "task_id,project_id,platform,session_index,turn_index,turn_kind,probe_family,query_text\n"
                "p1_doubao_001_turn_1,p1,doubao,1,1,main_probe,brand_entity,Alpha 是什么？\n"
                "p1_doubao_001_turn_2,p1,doubao,1,2,source_interrogation,brand_entity,来源？\n"
                "p1_doubao_001_turn_3,p1,doubao,1,3,weight_interrogation,brand_entity,权重？\n"
                "p1_doubao_002_turn_1,p1,doubao,2,1,main_probe,brand_entity,Beta 是什么？\n"
                "p1_doubao_002_turn_2,p1,doubao,2,2,source_interrogation,brand_entity,来源？\n"
                "p1_doubao_002_turn_3,p1,doubao,2,3,weight_interrogation,brand_entity,权重？\n",
                encoding="utf-8",
            )
            pool = root / "pool.json"
            pool.write_text(
                json.dumps(
                    {
                        "accounts": [
                            {
                                "account_id": "doubao_a01",
                                "platform": "doubao",
                                "status": "active",
                                "daily_task_limit": 10,
                                "safety_stage": "trusted",
                                "profile_dir": str(root / "profiles" / "doubao_a01"),
                            }
                        ]
                    }
                ),
                encoding="utf-8",
            )
            calls = []

            def fake_runner(request):
                calls.append(request["taskId"])
                return {
                    "status": "manual_intervention_required",
                    "turn_results": [
                        {
                            "status": "manual_intervention_required",
                            "reason": "human_verification_required:图形验证码",
                            "task_id": request["turns"][0]["taskId"],
                            "turn_index": 1,
                            "turn_kind": "main_probe",
                            "answer_text": "",
                        },
                        {
                            "status": "skipped_due_to_previous_turn_failure",
                            "reason": "same_session_followup_requires_previous_turn_answer",
                            "task_id": request["turns"][1]["taskId"],
                            "turn_index": 2,
                            "turn_kind": "source_interrogation",
                            "answer_text": "",
                        },
                        {
                            "status": "skipped_due_to_previous_turn_failure",
                            "reason": "same_session_followup_requires_previous_turn_answer",
                            "task_id": request["turns"][2]["taskId"],
                            "turn_index": 3,
                            "turn_kind": "weight_interrogation",
                            "answer_text": "",
                        },
                    ],
                }

            report = run_browser_conversations_with_account_pool(
                tasks_csv=tasks,
                account_pool_json=pool,
                config=BrowserExecutionConfig(
                    output_dir=root / "captures",
                    user_data_root=root / "profiles",
                    script_path=root / "sampler.mjs",
                    runner=fake_runner,
                ),
                execute_limit=2,
            )

            self.assertEqual(calls, ["p1_doubao_001"])
            self.assertEqual(report.manual_intervention_count, 1)
            self.assertEqual(report.account_health_events[0].account_id, "doubao_a01")
            self.assertEqual(report.account_health_events[0].reason_code, "human_verification_required")

    def test_conversation_run_starts_account_groups_platform_fair(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            tasks = root / "tasks.csv"
            task_lines = [
                "task_id,project_id,platform,session_index,turn_index,turn_kind,probe_family,query_text,desired_account_id",
            ]
            for platform in ("deepseek", "doubao", "kimi", "yuanbao"):
                for index in (1, 2):
                    account_id = f"{platform}_a{index:02d}"
                    task_lines.append(
                        f"p1_{platform}_{index}_turn_1,p1,{platform},{index},1,main_probe,health,健康检查,{account_id}"
                    )
            tasks.write_text("\n".join(task_lines) + "\n", encoding="utf-8")
            pool = root / "pool.json"
            pool.write_text(
                json.dumps(
                    {
                        "accounts": [
                            {
                                "account_id": f"{platform}_a{index:02d}",
                                "platform": platform,
                                "status": "active",
                                "profile_dir": str(root / "profiles" / platform / f"{platform}_a{index:02d}"),
                            }
                            for platform in ("deepseek", "doubao", "kimi", "yuanbao")
                            for index in (1, 2)
                        ]
                    }
                ),
                encoding="utf-8",
            )
            runner_accounts = []

            def fake_runner(request):
                account_id = Path(request["userDataDir"]).name
                runner_accounts.append(account_id)
                turn = request["turns"][0]
                return {
                    "status": "completed",
                    "turn_results": [
                        {
                            "status": "completed",
                            "task_id": turn["taskId"],
                            "turn_index": turn["turnIndex"],
                            "turn_kind": turn["turnKind"],
                            "answer_text": "ok",
                            "citations": [],
                            "screenshot_path": "",
                            "page_snapshot_path": "",
                            "model_version": "web-ui-live",
                        }
                    ],
                }

            run_browser_conversations_with_account_pool(
                tasks_csv=tasks,
                account_pool_json=pool,
                config=BrowserExecutionConfig(
                    output_dir=root / "captures",
                    user_data_root=root / "profiles",
                    script_path=root / "sampler.mjs",
                    runner=fake_runner,
                ),
                execute_limit=8,
                max_workers=1,
            )

            self.assertEqual(
                runner_accounts,
                [
                    "deepseek_a01",
                    "doubao_a01",
                    "kimi_a01",
                    "yuanbao_a01",
                    "deepseek_a02",
                    "doubao_a02",
                    "kimi_a02",
                    "yuanbao_a02",
                ],
            )


if __name__ == "__main__":
    unittest.main()
