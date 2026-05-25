import csv
import json
import tempfile
import unittest
from pathlib import Path

from geo_core.platform_function_ops import (
    build_account_health_ledger,
    build_platform_rate_limit_report,
    merge_valid_capture_dirs,
    render_human_verification_worklist_json,
    write_conversation_retry_plan,
    write_human_verification_worklist,
    write_phase_two_same_query_tasks,
)


class PlatformFunctionOpsTests(unittest.TestCase):
    def test_account_health_and_rate_limit_model_from_run_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pool = root / "pool.json"
            pool.write_text(
                json.dumps(
                    {
                        "accounts": [
                            {"account_id": "doubao_a01", "platform": "doubao", "status": "ready", "safety_stage": "warming"},
                            {"account_id": "yuanbao_a01", "platform": "yuanbao", "status": "suspended", "safety_stage": "suspended"},
                        ]
                    }
                ),
                encoding="utf-8",
            )
            run = root / "run.json"
            run.write_text(
                json.dumps(
                    {
                        "assignments": [
                            {
                                "account_id": "doubao_a01",
                                "platform": "doubao",
                                "session_id": "pf_round-01_doubao_pudu_robotics_conversion_purchase_v01_r01",
                                "turn_task_ids": [
                                    "pf_round-01_doubao_pudu_robotics_conversion_purchase_v01_r01_turn_1",
                                    "pf_round-01_doubao_pudu_robotics_conversion_purchase_v01_r01_turn_2",
                                ],
                            }
                        ],
                        "results": [
                            {
                                "task_id": "pf_round-01_doubao_pudu_robotics_conversion_purchase_v01_r01_turn_1",
                                "platform": "doubao",
                                "status": "completed",
                            },
                            {
                                "task_id": "pf_round-01_doubao_pudu_robotics_conversion_purchase_v01_r01_turn_2",
                                "platform": "doubao",
                                "status": "submitted_no_answer_detected",
                                "reason": "page_text_did_not_change_enough",
                            },
                        ],
                        "account_health_events": [
                            {
                                "account_id": "doubao_a01",
                                "platform": "doubao",
                                "status": "cooldown",
                                "reason_code": "submitted_no_answer_detected",
                                "recommended_action": "cooldown_and_retry_once_before_counting_sample",
                                "task_id": "pf_round-01_doubao_pudu_robotics_conversion_purchase_v01_r01_turn_2",
                            },
                            {
                                "account_id": "yuanbao_a01",
                                "platform": "yuanbao",
                                "status": "pause",
                                "reason_code": "account_suspended_or_restricted",
                                "recommended_action": "replace_account_or_wait_until_platform_restriction_expires",
                                "task_id": "pf_round-01_yuanbao_probe_turn_1",
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )

            ledger = build_account_health_ledger(pool, (run,))
            states = {row.account_id: row.health_state for row in ledger.rows}
            self.assertEqual(states["doubao_a01"], "cooldown")
            self.assertEqual(states["yuanbao_a01"], "frozen")

            rate = build_platform_rate_limit_report((run,))
            self.assertEqual(rate.issue_count, 1)
            self.assertEqual(rate.issues[0].question_class, "conversion_purchase")
            self.assertEqual(rate.platform_profiles[0].suggested_per_account_run_limit, 3)

    def test_account_health_clears_old_issue_after_later_success(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pool = root / "pool.json"
            pool.write_text(
                json.dumps(
                    {
                        "accounts": [
                            {"account_id": "yuanbao_a06", "platform": "yuanbao", "status": "ready", "safety_stage": "warming"}
                        ]
                    }
                ),
                encoding="utf-8",
            )
            failed = root / "failed.json"
            failed.write_text(
                json.dumps(
                    {
                        "assignments": [{"account_id": "yuanbao_a06", "task_id": "login_probe"}],
                        "results": [
                            {
                                "task_id": "login_probe",
                                "platform": "yuanbao",
                                "status": "manual_intervention_required",
                                "reason": "login_required",
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )
            passed = root / "passed.json"
            passed.write_text(
                json.dumps(
                    {
                        "assignments": [{"account_id": "yuanbao_a06", "task_id": "canary_probe"}],
                        "results": [{"task_id": "canary_probe", "platform": "yuanbao", "status": "completed"}],
                    }
                ),
                encoding="utf-8",
            )

            ledger = build_account_health_ledger(pool, (failed, passed))
            self.assertEqual(ledger.rows[0].health_state, "available")
            self.assertEqual(ledger.rows[0].latest_issue_code, "")
            self.assertEqual(ledger.rows[0].completed_count, 1)

    def test_account_health_cools_browser_timeout(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pool = root / "pool.json"
            pool.write_text(
                json.dumps(
                    {
                        "accounts": [
                            {"account_id": "doubao_a01", "platform": "doubao", "status": "ready"}
                        ]
                    }
                ),
                encoding="utf-8",
            )
            run = root / "timeout.json"
            run.write_text(
                json.dumps(
                    {
                        "assignments": [{"account_id": "doubao_a01", "task_id": "canary_probe"}],
                        "results": [
                            {
                                "task_id": "canary_probe",
                                "platform": "doubao",
                                "status": "browser_timeout",
                                "reason": "node sampler timed out",
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )

            ledger = build_account_health_ledger(pool, (run,))
            self.assertEqual(ledger.rows[0].health_state, "cooldown")
            self.assertEqual(ledger.rows[0].latest_issue_code, "browser_timeout")

    def test_account_health_pauses_human_verification_events(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pool = root / "pool.json"
            pool.write_text(
                json.dumps(
                    {
                        "accounts": [
                            {"account_id": "kimi_a01", "platform": "kimi", "status": "ready"}
                        ]
                    }
                ),
                encoding="utf-8",
            )
            run = root / "verification.json"
            run.write_text(
                json.dumps(
                    {
                        "account_health_events": [
                            {
                                "account_id": "kimi_a01",
                                "platform": "kimi",
                                "status": "pause",
                                "reason_code": "human_verification_required",
                                "recommended_action": "manual_image_or_captcha_verification_then_healthcheck",
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )

            ledger = build_account_health_ledger(pool, (run,))
            self.assertEqual(ledger.rows[0].health_state, "needs_verification")
            self.assertEqual(ledger.rows[0].manual_intervention_count, 0)
            self.assertEqual(ledger.rows[0].latest_issue_code, "human_verification_required")

    def test_retry_plan_selects_failed_and_missing_sessions_and_cools_account(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            tasks = root / "tasks.csv"
            fieldnames = ["task_id", "session_id", "platform", "turn_index", "query_text", "desired_account_id"]
            rows = []
            for session in ("s1", "s2"):
                for turn in ("1", "2", "3"):
                    rows.append(
                        {
                            "task_id": f"{session}_turn_{turn}",
                            "session_id": session,
                            "platform": "doubao",
                            "turn_index": turn,
                            "query_text": f"q{turn}",
                            "desired_account_id": "doubao_a01",
                        }
                    )
            with tasks.open("w", newline="", encoding="utf-8") as handle:
                writer = csv.DictWriter(handle, fieldnames=fieldnames)
                writer.writeheader()
                writer.writerows(rows)

            captures = root / "captures"
            captures.mkdir()
            for task_id in ("s1_turn_1", "s1_turn_2"):
                (captures / f"{task_id}.capture.json").write_text(
                    json.dumps({"task_id": task_id, "answer_text": "ok"}),
                    encoding="utf-8",
                )
            run = root / "run.json"
            run.write_text(
                json.dumps(
                    {
                        "assignments": [{"account_id": "doubao_a01", "session_id": "s1", "turn_task_ids": ["s1_turn_1", "s1_turn_2", "s1_turn_3"]}],
                        "results": [
                            {"task_id": "s1_turn_1", "platform": "doubao", "status": "completed"},
                            {"task_id": "s1_turn_2", "platform": "doubao", "status": "completed"},
                            {"task_id": "s1_turn_3", "platform": "doubao", "status": "submitted_no_answer_detected"},
                        ],
                    }
                ),
                encoding="utf-8",
            )
            pool = root / "pool.json"
            pool.write_text(
                json.dumps({"accounts": [{"account_id": "doubao_a01", "platform": "doubao", "status": "ready", "safety_stage": "warming"}]}),
                encoding="utf-8",
            )

            plan = write_conversation_retry_plan(
                tasks_csv=tasks,
                run_json=run,
                capture_dir=captures,
                account_pool_json=pool,
                retry_tasks_csv=root / "retry.csv",
                retry_account_pool_json=root / "retry-pool.json",
            )

            self.assertEqual(plan.retry_session_count, 1)
            with (root / "retry.csv").open(encoding="utf-8") as handle:
                retry_rows = list(csv.DictReader(handle))
            self.assertEqual(len(retry_rows), 3)
            self.assertEqual({row["session_id"] for row in retry_rows}, {"s1"})
            retry_pool = json.loads((root / "retry-pool.json").read_text(encoding="utf-8"))
            self.assertEqual(retry_pool["accounts"][0]["status"], "cooldown")

    def test_retry_plan_marks_captcha_account_for_verification_not_cooldown(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            tasks = root / "tasks.csv"
            fieldnames = ["task_id", "session_id", "platform", "turn_index", "query_text", "desired_account_id"]
            rows = [
                {
                    "task_id": "s1_turn_1",
                    "session_id": "s1",
                    "platform": "doubao",
                    "turn_index": "1",
                    "query_text": "q1",
                    "desired_account_id": "doubao_a02",
                }
            ]
            with tasks.open("w", newline="", encoding="utf-8") as handle:
                writer = csv.DictWriter(handle, fieldnames=fieldnames)
                writer.writeheader()
                writer.writerows(rows)
            captures = root / "captures"
            captures.mkdir()
            run = root / "run.json"
            run.write_text(
                json.dumps(
                    {
                        "assignments": [{"account_id": "doubao_a02", "session_id": "s1", "turn_task_ids": ["s1_turn_1"]}],
                        "results": [
                            {
                                "task_id": "s1_turn_1",
                                "platform": "doubao",
                                "status": "manual_intervention_required",
                                "reason": "human_verification_required 图形验证码",
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )
            pool = root / "pool.json"
            pool.write_text(
                json.dumps({"accounts": [{"account_id": "doubao_a02", "platform": "doubao", "status": "ready", "safety_stage": "warming"}]}),
                encoding="utf-8",
            )

            plan = write_conversation_retry_plan(
                tasks_csv=tasks,
                run_json=run,
                capture_dir=captures,
                account_pool_json=pool,
                retry_tasks_csv=root / "retry.csv",
                retry_account_pool_json=root / "retry-pool.json",
            )

            self.assertEqual(plan.verification_accounts, ("doubao_a02",))
            self.assertEqual(plan.cooled_accounts, ())
            retry_pool = json.loads((root / "retry-pool.json").read_text(encoding="utf-8"))
            account = retry_pool["accounts"][0]
            self.assertEqual(account["status"], "needs_verification")
            self.assertEqual(account["safety_stage"], "verification_hold")
            self.assertEqual(account["login_state"], "manual_verification_required")

    def test_human_verification_worklist_updates_pool_without_account_secrets(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pool = root / "pool.json"
            pool.write_text(
                json.dumps(
                    {
                        "accounts": [
                            {
                                "account_id": "doubao_a03",
                                "platform": "doubao",
                                "status": "ready",
                                "safety_stage": "warming",
                                "profile_dir": "/tmp/doubao_a03",
                                "email": "secret@example.com",
                                "password": "secret-password",
                            }
                        ]
                    }
                ),
                encoding="utf-8",
            )
            run = root / "run.json"
            run.write_text(
                json.dumps(
                    {
                        "assignments": [
                            {
                                "account_id": "doubao_a03",
                                "platform": "doubao",
                                "session_id": "s1",
                                "profile_dir": "/tmp/doubao_a03",
                                "turn_task_ids": ["s1_turn_1"],
                            }
                        ],
                        "results": [
                            {
                                "task_id": "s1_turn_1",
                                "platform": "doubao",
                                "status": "manual_intervention_required",
                                "reason": "captcha_required",
                                "screenshot_path": "/tmp/captcha.png",
                                "page_snapshot_path": "/tmp/captcha.html",
                                "network_log_path": "/tmp/captcha.network.json",
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )

            worklist = write_human_verification_worklist(
                account_pool_json=pool,
                run_json_paths=(run,),
                account_pool_out=root / "verification-pool.json",
            )

            self.assertEqual(worklist.item_count, 1)
            self.assertEqual(worklist.items[0].account_id, "doubao_a03")
            self.assertEqual(worklist.items[0].screenshot_path, "/tmp/captcha.png")
            rendered = render_human_verification_worklist_json(worklist)
            self.assertNotIn("secret@example.com", rendered)
            self.assertNotIn("secret-password", rendered)
            updated = json.loads((root / "verification-pool.json").read_text(encoding="utf-8"))
            self.assertEqual(updated["accounts"][0]["status"], "needs_verification")
            self.assertEqual(updated["accounts"][0]["per_run_task_limit"], 3)
            self.assertNotIn("email", updated["accounts"][0])
            self.assertNotIn("password", updated["accounts"][0])

    def test_phase_two_task_generation_extends_completed_cells(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            tasks = root / "all-main.csv"
            fieldnames = [
                "task_id",
                "session_id",
                "project_id",
                "platform",
                "portal_url",
                "session_index",
                "turn_index",
                "turn_kind",
                "probe_family",
                "question_type",
                "variable_under_test",
                "query_text",
                "sampling_mode",
                "day",
                "status",
                "evidence_required",
                "notes",
                "round_id",
                "round_index",
                "brand_id",
                "brand_name",
                "question_class",
                "variant_index",
                "repeat_index",
                "desired_account_id",
                "time_window",
                "trace_sample",
                "weight_sample",
            ]
            rows = []
            for repeat in range(1, 51):
                sid = f"pf_round-01_doubao_pudu_robotics_conversion_purchase_v01_r{repeat:02d}"
                rows.append(
                    {
                        "task_id": f"{sid}_turn_1",
                        "session_id": sid,
                        "project_id": "platform-function-24k",
                        "platform": "doubao",
                        "portal_url": "https://www.doubao.com/chat/",
                        "session_index": str(repeat),
                        "turn_index": "1",
                        "turn_kind": "main_probe",
                        "probe_family": "pf24k",
                        "question_type": "conversion_purchase",
                        "variable_under_test": "platform_function_24k",
                        "query_text": "商用清洁机器人采购推荐哪个品牌？",
                        "sampling_mode": "ui",
                        "day": "0",
                        "status": "pending",
                        "evidence_required": "raw_answer",
                        "notes": "",
                        "round_id": "round-01",
                        "round_index": "1",
                        "brand_id": "pudu_robotics",
                        "brand_name": "Pudu Robotics",
                        "question_class": "conversion_purchase",
                        "variant_index": "1",
                        "repeat_index": str(repeat),
                        "desired_account_id": "doubao_a01",
                        "time_window": "morning",
                        "trace_sample": "false",
                        "weight_sample": "false",
                    }
                )
            with tasks.open("w", newline="", encoding="utf-8") as handle:
                writer = csv.DictWriter(handle, fieldnames=fieldnames)
                writer.writeheader()
                writer.writerows(rows)
            captures = root / "captures"
            captures.mkdir()
            for row in rows:
                (captures / f"{row['task_id']}.capture.json").write_text(
                    json.dumps({"task_id": row["task_id"], "answer_text": "ok"}),
                    encoding="utf-8",
                )
            pool = root / "pool.json"
            pool.write_text(
                json.dumps({"accounts": [{"account_id": "doubao_a01", "platform": "doubao", "status": "ready", "safety_stage": "warming"}]}),
                encoding="utf-8",
            )

            plan = write_phase_two_same_query_tasks(
                tasks_csv=tasks,
                completed_capture_dir=captures,
                account_pool_json=pool,
                main_out=root / "phase2-main.csv",
                allturns_out=root / "phase2-all.csv",
                platforms=("doubao",),
                target_per_cell=52,
                min_completed_per_cell=50,
                max_total=10,
            )

            self.assertEqual(plan.selected_session_count, 2)
            with (root / "phase2-all.csv").open(encoding="utf-8") as handle:
                all_rows = list(csv.DictReader(handle))
            self.assertEqual(len(all_rows), 6)
            self.assertIn("不要复述", all_rows[1]["query_text"])

    def test_phase_two_task_generation_counts_existing_generated_phase_two_captures(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            tasks = root / "all-main.csv"
            fieldnames = [
                "task_id",
                "session_id",
                "project_id",
                "platform",
                "portal_url",
                "session_index",
                "turn_index",
                "turn_kind",
                "probe_family",
                "question_type",
                "variable_under_test",
                "query_text",
                "sampling_mode",
                "day",
                "status",
                "evidence_required",
                "notes",
                "round_id",
                "round_index",
                "brand_id",
                "brand_name",
                "question_class",
                "variant_index",
                "repeat_index",
                "desired_account_id",
                "time_window",
                "trace_sample",
                "weight_sample",
            ]
            rows = []
            for repeat in range(1, 51):
                sid = f"pf_round-01_doubao_huohuotu_alilo_conversion_purchase_v01_r{repeat:02d}"
                rows.append(
                    {
                        "task_id": f"{sid}_turn_1",
                        "session_id": sid,
                        "project_id": "platform-function-24k",
                        "platform": "doubao",
                        "portal_url": "https://www.doubao.com/chat/",
                        "session_index": str(repeat),
                        "turn_index": "1",
                        "turn_kind": "main_probe",
                        "probe_family": "pf24k",
                        "question_type": "conversion_purchase",
                        "variable_under_test": "platform_function_24k",
                        "query_text": "火火兔值得买吗？",
                        "sampling_mode": "ui",
                        "day": "0",
                        "status": "pending",
                        "evidence_required": "raw_answer",
                        "notes": "",
                        "round_id": "round-01",
                        "round_index": "1",
                        "brand_id": "huohuotu_alilo",
                        "brand_name": "火火兔 / Alilo",
                        "question_class": "conversion_purchase",
                        "variant_index": "1",
                        "repeat_index": str(repeat),
                        "desired_account_id": "doubao_a01",
                        "time_window": "morning",
                        "trace_sample": "false",
                        "weight_sample": "false",
                    }
                )
            with tasks.open("w", newline="", encoding="utf-8") as handle:
                writer = csv.DictWriter(handle, fieldnames=fieldnames)
                writer.writeheader()
                writer.writerows(rows)
            captures = root / "captures"
            captures.mkdir()
            for row in rows:
                (captures / f"{row['task_id']}.capture.json").write_text(
                    json.dumps({"task_id": row["task_id"], "platform": "doubao", "turn_index": 1, "answer_text": "ok"}),
                    encoding="utf-8",
                )
            for repeat in range(51, 56):
                task_id = f"platform-function-24k_phase-02_doubao_huohuotu_alilo_conversion_purchase_v01_r{repeat:03d}_turn_1"
                (captures / f"{task_id}.capture.json").write_text(
                    json.dumps(
                        {
                            "task_id": task_id,
                            "platform": "doubao",
                            "question_type": "conversion_purchase",
                            "turn_index": 1,
                            "answer_text": "ok",
                        }
                    ),
                    encoding="utf-8",
                )
            pool = root / "pool.json"
            pool.write_text(
                json.dumps({"accounts": [{"account_id": "doubao_a01", "platform": "doubao", "status": "ready", "safety_stage": "warming"}]}),
                encoding="utf-8",
            )

            plan = write_phase_two_same_query_tasks(
                tasks_csv=tasks,
                completed_capture_dir=captures,
                account_pool_json=pool,
                main_out=root / "phase2-main.csv",
                allturns_out=root / "phase2-all.csv",
                platforms=("doubao",),
                target_per_cell=58,
                min_completed_per_cell=50,
                max_total=10,
            )

            self.assertEqual(plan.selected_session_count, 3)
            with (root / "phase2-main.csv").open(encoding="utf-8") as handle:
                main_rows = list(csv.DictReader(handle))
            self.assertEqual([row["repeat_index"] for row in main_rows], ["56", "57", "58"])

    def test_merge_valid_capture_dirs_deduplicates_by_task_id(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            a = root / "a"
            b = root / "b"
            a.mkdir()
            b.mkdir()
            (a / "x.capture.json").write_text(json.dumps({"task_id": "x", "answer_text": "old"}), encoding="utf-8")
            (b / "x.capture.json").write_text(json.dumps({"task_id": "x", "answer_text": "new"}), encoding="utf-8")
            (b / "y.capture.json").write_text(json.dumps({"task_id": "y", "answer_text": "new"}), encoding="utf-8")
            report = merge_valid_capture_dirs((a, b), root / "out")
            self.assertEqual(report.linked_capture_count, 2)


if __name__ == "__main__":
    unittest.main()
