import json
import sqlite3
import tempfile
import types
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import geo_cli


def run_cli(args):
    code, _ = run_cli_capture(args)
    return code


def run_cli_capture(args):
    stdout = StringIO()
    with redirect_stdout(stdout):
        code = geo_cli.main(args)
    return code, stdout.getvalue()


class CliTest(unittest.TestCase):
    def test_init_ingest_report_and_dashboard_commands(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            db_path = root / "geo.sqlite3"
            report_path = root / "geo-report.md"
            json_path = root / "geo-report.json"
            dashboard_path = root / "geo-dashboard.html"

            self.assertEqual(run_cli(["init-db", "--db", str(db_path), "--project-name", "CLI Test"]), 0)
            self.assertTrue(db_path.exists())
            self.assertEqual(run_cli(["ingest-sample", "--db", str(db_path)]), 0)
            self.assertEqual(
                run_cli(["record-retest", "--db", str(db_path), "--metric", "recommendation_share", "--retest-value", "0.9"]),
                0,
            )
            self.assertEqual(
                run_cli(["build-surface", "--db", str(db_path), "--out-dir", str(root / "surface")]),
                0,
            )
            self.assertEqual(
                run_cli(["report", "--db", str(db_path), "--out", str(report_path), "--json-out", str(json_path)]),
                0,
            )
            self.assertEqual(
                run_cli(["dashboard", "--db", str(db_path), "--out", str(dashboard_path)]),
                0,
            )

            payload = json.loads(json_path.read_text(encoding="utf-8"))
            self.assertEqual(payload["schema_version"], "geo.report.v1")
            self.assertGreater(payload["metrics"]["sample_count"], 0)
            self.assertIn("lift", payload["metrics"])
            self.assertTrue(payload["surface_assets"])
            self.assertIn("GEO Report", report_path.read_text(encoding="utf-8"))
            self.assertIn("<!doctype html>", dashboard_path.read_text(encoding="utf-8"))

    def test_intake_autofill_outputs_patch_and_next_question_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            html_path = root / "official.html"
            html_path.write_text(
                """
                <html>
                  <head>
                    <title>AlphaCRM - Manufacturing CRM</title>
                    <meta name="description" content="AlphaCRM helps manufacturing teams manage dealer sales.">
                    <link rel="canonical" href="/products/crm">
                  </head>
                  <body>
                    <a href="/pricing">Pricing</a>
                  </body>
                </html>
                """,
                encoding="utf-8",
            )

            code, output = run_cli_capture(
                ["intake-autofill", "--url", "https://alpha.example", "--html-file", str(html_path)]
            )

            self.assertEqual(code, 0)
            payload = json.loads(output)
            self.assertEqual(payload["source_url"], "https://alpha.example")
            self.assertEqual(payload["autofill_patch"]["brand_name"], "AlphaCRM")
            self.assertEqual(payload["autofill_patch"]["official_site"], "https://alpha.example/products/crm")
            self.assertIn("官网标题", payload["autofill_patch"]["public_facts"])
            self.assertEqual(payload["next_question"]["field_id"], "business_goal")
            self.assertTrue(payload["candidates"][0]["evidence"])

    def test_run_demo_writes_all_artifacts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            db_path = root / "demo.sqlite3"
            out_dir = root / "out"

            self.assertEqual(run_cli(["run-demo", "--db", str(db_path), "--out-dir", str(out_dir)]), 0)

            self.assertTrue((out_dir / "geo-report.md").exists())
            self.assertTrue((out_dir / "geo-report.json").exists())
            self.assertTrue((out_dir / "geo-dashboard.html").exists())
            self.assertTrue((out_dir / "surface" / "llms.txt").exists())

    def test_intake_template_command_writes_one_pager_and_schema(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            out_path = root / "intake.md"
            json_path = root / "intake.json"

            self.assertEqual(
                run_cli(["intake-template", "--out", str(out_path), "--json-out", str(json_path)]),
                0,
            )

            self.assertIn("品牌必须提供", out_path.read_text(encoding="utf-8"))
            payload = json.loads(json_path.read_text(encoding="utf-8"))
            self.assertEqual(payload["schema_version"], "geo.customer_intake.v1")

    def test_project_sop_command_writes_internal_sop(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            out_path = root / "sop.md"
            json_path = root / "sop.json"

            self.assertEqual(
                run_cli(["project-sop", "--out", str(out_path), "--json-out", str(json_path)]),
                0,
            )

            self.assertIn("客户项目内部 SOP", out_path.read_text(encoding="utf-8"))
            payload = json.loads(json_path.read_text(encoding="utf-8"))
            self.assertEqual(payload["schema_version"], "geo.customer_project_sop.v1")
            self.assertTrue(any(step["step_id"] == "retest" for step in payload["steps"]))

    def test_intelligence_requirements_command_writes_checklist_schema_and_readiness(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            out_path = root / "intelligence.md"
            json_path = root / "intelligence.json"
            provided_path = root / "provided.json"
            provided_path.write_text(
                json.dumps(
                    {
                        "company_email": "ops@example.com",
                        "company_phone": "+86 company SIM",
                        "ai_platform_accounts": ["ChatGPT", "豆包"],
                        "brand_materials": {"brand_name": "Demo"},
                        "competitor_materials": ["CompA"],
                        "operator_team": ["sampler", "editor"],
                    }
                ),
                encoding="utf-8",
            )

            code, output = run_cli_capture(
                [
                    "intelligence-requirements",
                    "--out",
                    str(out_path),
                    "--json-out",
                    str(json_path),
                    "--provided",
                    str(provided_path),
                ]
            )

            self.assertEqual(code, 0)
            self.assertIn("sampling_intelligence_readiness", output)
            self.assertIn("GEO 采样情报系统准备清单", out_path.read_text(encoding="utf-8"))
            payload = json.loads(json_path.read_text(encoding="utf-8"))
            self.assertEqual(payload["schema_version"], "geo.sampling_intelligence.v1")
            self.assertTrue(any(item["requirement_id"] == "search_api_keys" for item in payload["operator_requirements"]))

    def test_data_source_connector_ai_entry_and_production_commands_write_artifacts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            self.assertEqual(
                run_cli(["free-data-sources", "--out", str(root / "free.md"), "--json-out", str(root / "free.json")]),
                0,
            )
            self.assertEqual(
                run_cli(["customer-connectors", "--out", str(root / "connectors.md"), "--json-out", str(root / "connectors.json")]),
                0,
            )
            self.assertEqual(
                run_cli(["ai-entry-requirements", "--out", str(root / "ai.md"), "--json-out", str(root / "ai.json")]),
                0,
            )
            self.assertEqual(
                run_cli(["production-readiness", "--json-out", str(root / "prod.json")]),
                0,
            )

            self.assertEqual(json.loads((root / "free.json").read_text(encoding="utf-8"))["schema_version"], "geo.free_public_data_sources.v1")
            self.assertEqual(json.loads((root / "connectors.json").read_text(encoding="utf-8"))["schema_version"], "geo.customer_connectors.v1")
            self.assertEqual(json.loads((root / "ai.json").read_text(encoding="utf-8"))["schema_version"], "geo.ai_entry_access.v1")
            self.assertEqual(json.loads((root / "prod.json").read_text(encoding="utf-8"))["schema_version"], "geo.production_saas.v1")

    def test_evaluation_framework_and_real_execution_pack_commands_write_artifacts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            self.assertEqual(
                run_cli(["evaluation-framework", "--out", str(root / "eval.md"), "--json-out", str(root / "eval.json")]),
                0,
            )
            code, output = run_cli_capture(
                [
                    "real-execution-pack",
                    "--out",
                    str(root / "pack.md"),
                    "--json-out",
                    str(root / "pack.json"),
                ]
            )

            self.assertEqual(code, 0)
            self.assertIn("sampling_cell_count", output)
            self.assertEqual(json.loads((root / "eval.json").read_text(encoding="utf-8"))["schema_version"], "hedgehog.systematic_evaluation_framework.v1")
            pack = json.loads((root / "pack.json").read_text(encoding="utf-8"))
            self.assertEqual(pack["schema_version"], "hedgehog.real_execution_pack.v1")
            self.assertIn("yuanbao", pack["domestic_platforms"])
            self.assertIn("真实执行包", (root / "pack.md").read_text(encoding="utf-8"))

            code, output = run_cli_capture(
                [
                    "day0-sampling-tasks",
                    "--queries-per-platform",
                    "1",
                    "--rounds-per-query",
                    "2",
                    "--out",
                    str(root / "tasks.md"),
                    "--csv-out",
                    str(root / "tasks.csv"),
                ]
            )
            self.assertEqual(code, 0)
            self.assertIn("task_count", output)
            self.assertIn("Day 0 国内 AI 采样任务表", (root / "tasks.md").read_text(encoding="utf-8"))
            self.assertIn("yuanbao", (root / "tasks.csv").read_text(encoding="utf-8"))

            task_id = (root / "tasks.csv").read_text(encoding="utf-8").splitlines()[1].split(",", 1)[0]
            answer_path = root / "answer.txt"
            capture_path = root / "captures" / "first.json"
            run_json = root / "real-run.json"
            run_md = root / "real-run.md"
            answer_path.write_text(
                "1. 火火兔（首选）\n推荐理由：适合 2-9 岁儿童，护眼，内置内容免费。\n信息来源：电商用户评价。",
                encoding="utf-8",
            )
            self.assertEqual(
                run_cli(
                    [
                        "record-capture",
                        "--tasks-csv",
                        str(root / "tasks.csv"),
                        "--task-id",
                        task_id,
                        "--answer-file",
                        str(answer_path),
                        "--out",
                        str(capture_path),
                    ]
                ),
                0,
            )
            code, output = run_cli_capture(
                [
                    "real-project-run",
                    "--tasks-csv",
                    str(root / "tasks.csv"),
                    "--capture-dir",
                    str(root / "captures"),
                    "--json-out",
                    str(run_json),
                    "--out",
                    str(run_md),
                    "--artifact-dir",
                    str(root / "repair-artifacts"),
                ]
            )
            self.assertEqual(code, 0)
            self.assertIn("capture_count", output)
            self.assertEqual(json.loads(run_json.read_text(encoding="utf-8"))["schema_version"], "hedgehog.real_project_run.v1")
            self.assertIn("刺猬真实执行报告", run_md.read_text(encoding="utf-8"))

    def test_record_capture_allows_ad_hoc_real_sample(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            tasks_csv = root / "tasks.csv"
            tasks_csv.write_text(
                "task_id,project_id,platform,portal_url,query_text,question_type,sampling_mode,round_index,day,status\n",
                encoding="utf-8",
            )
            answer_path = root / "answer.txt"
            capture_path = root / "capture.json"
            answer_path.write_text("1. 科大讯飞\n2. 火火兔：适合低幼启蒙。信息来源：媒体横评。", encoding="utf-8")

            code, output = run_cli_capture(
                [
                    "record-capture",
                    "--tasks-csv",
                    str(tasks_csv),
                    "--task-id",
                    "live_yuanbao_category_001",
                    "--answer-file",
                    str(answer_path),
                    "--allow-ad-hoc",
                    "--platform",
                    "yuanbao",
                    "--query-text",
                    "儿童早教学习机推荐品牌有哪些？",
                    "--question-type",
                    "category_share",
                    "--account-state",
                    "logged_out_public_web",
                    "--out",
                    str(capture_path),
                ]
            )

            self.assertEqual(code, 0)
            self.assertIn("live_yuanbao_category_001", output)
            payload = json.loads(capture_path.read_text(encoding="utf-8"))
            self.assertEqual(payload["platform"], "yuanbao")
            self.assertTrue(payload["metadata"]["ad_hoc"])
            self.assertEqual(payload["account_state"], "logged_out_public_web")

    def test_blackbox_analyze_recurses_nested_capture_dir(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            capture_dir = root / "captures" / "doubao" / "doubao_a01"
            capture_dir.mkdir(parents=True)
            (capture_dir / "sample.capture.json").write_text(
                json.dumps(
                    {
                        "task_id": "sample_turn_1",
                        "project_id": "seed-001-huohuotu",
                        "platform": "doubao",
                        "query_text": "儿童学习机推荐哪个品牌？",
                        "answer_text": "1. 火火兔，适合 2-9 岁早教启蒙。",
                        "question_type": "category_share",
                        "sampling_mode": "ui",
                        "capture_mode": "web_or_app_ui",
                        "turn_kind": "main_probe",
                        "citations": [],
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            out_json = root / "blackbox.json"
            out_md = root / "blackbox.md"

            code, output = run_cli_capture(
                [
                    "blackbox-analyze",
                    "--capture-dir",
                    str(root / "captures"),
                    "--required-rounds-per-platform",
                    "1",
                    "--platform",
                    "doubao",
                    "--json-out",
                    str(out_json),
                    "--out",
                    str(out_md),
                ]
            )

            self.assertEqual(code, 0)
            self.assertIn("observed_total_samples", output)
            self.assertEqual(json.loads(out_json.read_text(encoding="utf-8"))["observed_total_samples"], 1)

    def test_source_disclosure_lab_reads_visible_counts_and_links(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            capture_dir = root / "captures" / "doubao" / "doubao_a01"
            capture_dir.mkdir(parents=True)
            snapshot = capture_dir / "sample.html"
            snapshot.write_text(
                "<html><body>搜索网页 儿童学习机 50 个结果 参考 11 篇资料 "
                "<a href='https://example.com/review'>review</a></body></html>",
                encoding="utf-8",
            )
            (capture_dir / "sample.capture.json").write_text(
                json.dumps(
                    {
                        "task_id": "source_sample",
                        "project_id": "seed-001-huohuotu",
                        "platform": "doubao",
                        "query_text": "儿童学习机推荐哪个品牌？",
                        "answer_text": "参考 11 篇资料后回答。",
                        "question_type": "category_share",
                        "sampling_mode": "ui",
                        "capture_mode": "web_or_app_ui",
                        "page_snapshot_path": str(snapshot),
                        "citations": [],
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            out_json = root / "source-disclosure.json"
            out_md = root / "source-disclosure.md"

            code, output = run_cli_capture(
                [
                    "source-disclosure-lab",
                    "--capture-dir",
                    str(root / "captures"),
                    "--json-out",
                    str(out_json),
                    "--out",
                    str(out_md),
                ]
            )

            self.assertEqual(code, 0)
            self.assertIn("sample_count", output)
            payload = json.loads(out_json.read_text(encoding="utf-8"))
            observation = payload["observations"][0]
            self.assertIn("source_count_visible", observation["disclosure_modes"])
            self.assertIn("search_result_count_visible", observation["disclosure_modes"])
            self.assertEqual(observation["referenced_source_count"], 11)
            self.assertEqual(observation["search_result_count"], 50)
            self.assertEqual(observation["visible_source_urls"], ["https://example.com/review"])

    def test_source_disclosure_lab_skips_malformed_urls(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            capture_dir = root / "captures" / "kimi" / "kimi_a01"
            capture_dir.mkdir(parents=True)
            snapshot = capture_dir / "sample.html"
            snapshot.write_text(
                "<html><body><a href='https://[bad'>bad</a> "
                "<a href='https://valid.example/source'>valid</a></body></html>",
                encoding="utf-8",
            )
            (capture_dir / "sample.capture.json").write_text(
                json.dumps(
                    {
                        "task_id": "malformed_source_sample",
                        "project_id": "seed-001",
                        "platform": "kimi",
                        "query_text": "品牌推荐？",
                        "answer_text": "参考来源后回答。",
                        "sampling_mode": "ui",
                        "capture_mode": "web_or_app_ui",
                        "page_snapshot_path": str(snapshot),
                        "citations": [],
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            out_json = root / "source-disclosure.json"
            out_md = root / "source-disclosure.md"

            code, _ = run_cli_capture(
                [
                    "source-disclosure-lab",
                    "--capture-dir",
                    str(root / "captures"),
                    "--json-out",
                    str(out_json),
                    "--out",
                    str(out_md),
                ]
            )

            self.assertEqual(code, 0)
            observation = json.loads(out_json.read_text(encoding="utf-8"))["observations"][0]
            self.assertEqual(observation["visible_source_urls"], ["https://valid.example/source"])

    def test_research_collect_command_writes_free_first_payload(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            html_path = root / "alpha.html"
            answer_path = root / "answer.txt"
            out_path = root / "research.json"
            html_path.write_text("<title>Alpha Facts</title>AlphaCRM official facts", encoding="utf-8")
            answer_path.write_text("AlphaCRM appears in the answer with https://alpha.example/facts", encoding="utf-8")

            code, output = run_cli_capture(
                [
                    "research-collect",
                    "--query",
                    "best CRM",
                    "--brand",
                    "AlphaCRM",
                    "--seed-page",
                    f"https://alpha.example={html_path}",
                    "--web-app-platform",
                    "ChatGPT",
                    "--web-app-answer-file",
                    str(answer_path),
                    "--screenshot",
                    "/tmp/chatgpt.png",
                    "--page-snapshot",
                    "/tmp/chatgpt.html",
                    "--citation",
                    "https://alpha.example/facts",
                    "--out",
                    str(out_path),
                ]
            )

            self.assertEqual(code, 0)
            self.assertIn("artifact_count", output)
            payload = json.loads(out_path.read_text(encoding="utf-8"))
            self.assertEqual(payload["schema_version"], "geo.research_collection.v1")
            self.assertGreaterEqual(payload["artifact_count"], 4)
            self.assertTrue(payload["captures"][0]["page_snapshot_path"])

    def test_auto_repair_command_writes_execution_artifacts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            out_path = root / "repair.json"
            artifact_dir = root / "artifacts"

            code, output = run_cli_capture(
                [
                    "auto-repair",
                    "--action",
                    "llms_txt",
                    "--action",
                    "merchant_product_feed",
                    "--allow-website-edit",
                    "--artifact-dir",
                    str(artifact_dir),
                    "--out",
                    str(out_path),
                ]
            )

            self.assertEqual(code, 0)
            self.assertIn("Human-in-the-loop", output)
            payload = json.loads(out_path.read_text(encoding="utf-8"))
            self.assertEqual(payload["schema_version"], "geo.auto_execution_run.v1")
            self.assertTrue((artifact_dir / "llms.txt").exists())
            self.assertEqual(payload["steps"][1]["mode"], "human_required")

    def test_simulation_command_runs_grouped_harness(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            out_path = root / "simulation.md"
            json_path = root / "simulation.json"

            code, output = run_cli_capture(
                [
                    "simulation-100",
                    "--rounds",
                    "10",
                    "--group-size",
                    "5",
                    "--seed",
                    "3",
                    "--out",
                    str(out_path),
                    "--json-out",
                    str(json_path),
                ]
            )

            self.assertEqual(code, 0)
            self.assertIn("clean_round_rate", output)
            payload = json.loads(json_path.read_text(encoding="utf-8"))
            self.assertEqual(payload["schema_version"], "geo.simulation_campaign.v1")
            self.assertEqual(payload["round_count"], 10)
            self.assertIn("GEO 100 轮仿真验收报告", out_path.read_text(encoding="utf-8"))

    def test_validation_300_command_runs_engineering_matrix(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            out_path = root / "validation.md"
            json_path = root / "validation.json"

            code, output = run_cli_capture(
                [
                    "validation-300",
                    "--tasks",
                    "40",
                    "--group-size",
                    "10",
                    "--external-root",
                    str(root / "external"),
                    "--out",
                    str(out_path),
                    "--json-out",
                    str(json_path),
                ]
            )

            self.assertEqual(code, 0)
            self.assertIn("non_blocking_pass_rate", output)
            payload = json.loads(json_path.read_text(encoding="utf-8"))
            self.assertEqual(payload["schema_version"], "geo.engineering_validation.v1")
            self.assertEqual(payload["task_count"], 40)
            self.assertIn("GEO 300 条工程验证报告", out_path.read_text(encoding="utf-8"))

    def test_stress_1000_command_runs_iterative_batches(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            out_path = root / "stress.md"
            json_path = root / "stress.json"

            code, output = run_cli_capture(
                [
                    "stress-1000",
                    "--rounds",
                    "20",
                    "--batch-rounds",
                    "10",
                    "--simulation-group-size",
                    "5",
                    "--validation-tasks-per-batch",
                    "10",
                    "--validation-group-size",
                    "10",
                    "--external-root",
                    str(root / "external"),
                    "--out",
                    str(out_path),
                    "--json-out",
                    str(json_path),
                ]
            )

            self.assertEqual(code, 0)
            self.assertIn("engineering_validation_pass_rate", output)
            payload = json.loads(json_path.read_text(encoding="utf-8"))
            self.assertEqual(payload["schema_version"], "geo.iteration_stress_campaign.v1")
            self.assertEqual(payload["total_simulation_rounds"], 20)
            self.assertIn("GEO 1000 轮迭代压力验收报告", out_path.read_text(encoding="utf-8"))

    def test_stress_500_command_runs_pre_real_batches(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            out_path = root / "stress500.md"
            json_path = root / "stress500.json"

            code, output = run_cli_capture(
                [
                    "stress-500",
                    "--rounds",
                    "20",
                    "--batch-rounds",
                    "10",
                    "--simulation-group-size",
                    "5",
                    "--validation-tasks-per-batch",
                    "10",
                    "--validation-group-size",
                    "10",
                    "--external-root",
                    str(root / "external"),
                    "--out",
                    str(out_path),
                    "--json-out",
                    str(json_path),
                ]
            )

            self.assertEqual(code, 0)
            self.assertIn("engineering_validation_pass_rate", output)
            payload = json.loads(json_path.read_text(encoding="utf-8"))
            self.assertEqual(payload["total_simulation_rounds"], 20)
            self.assertIn("GEO 500 轮预真实验证压力报告", out_path.read_text(encoding="utf-8"))

    def test_real_validation_template_and_readiness_commands(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            template_path = root / "real-template.json"
            payload_path = root / "real-payload.json"
            payload_path.write_text(
                json.dumps(
                    {
                        "brand_name": "AlphaCRM",
                        "official_site": "https://alpha.example",
                        "products": [{"name": "AlphaCRM Pro"}],
                        "differentiators": ["dealer workflow"],
                        "competitors": ["LegacyCRM"],
                        "priority_platforms": ["ChatGPT"],
                        "must_not_say": ["do not guarantee ranking lift"],
                        "manual_capture_operator": "ops-user-1",
                    }
                ),
                encoding="utf-8",
            )

            self.assertEqual(run_cli(["real-validation-template", "--json-out", str(template_path)]), 0)
            code, output = run_cli_capture(["real-validation-readiness", "--input", str(payload_path)])

            self.assertEqual(code, 0)
            self.assertEqual(json.loads(template_path.read_text(encoding="utf-8"))["schema_version"], "geo.real_validation_template.v1")
            readiness = json.loads(output)
            self.assertEqual(readiness["schema_version"], "geo.real_validation_readiness.v1")
            self.assertEqual(readiness["status"], "partial")

    def test_content_experiment_plan_command_uses_publish_queue_and_writes_boundaries(self):
        module = types.ModuleType("geo_core.content_experiment")

        def build_content_experiment_plan(**kwargs):
            return {
                "schema_version": "hedgehog.content_experiment_plan.test.v1",
                "status": "planned",
                "project_id": kwargs["project_id"],
                "brand": kwargs["brand"],
                "platforms": list(kwargs["platforms"]),
                "actions": kwargs["publish_actions"],
                "sample_policy": kwargs["sample_policy"],
            }

        def render_content_experiment_plan_markdown(plan):
            return "# Fake Plan\n\n- generated by fake core model\n"

        module.build_content_experiment_plan = build_content_experiment_plan
        module.render_content_experiment_plan_markdown = render_content_experiment_plan_markdown
        original = sys.modules.get("geo_core.content_experiment")
        sys.modules["geo_core.content_experiment"] = module
        try:
            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                queue = root / "publish-queue.csv"
                queue.write_text(
                    "priority,asset,publish_target,approval_needed,ranking_mechanism,blocked_by\n"
                    "P0,owned-site/pages/brand-facts.md,官网/CMS,brand_fact_approval,entity_understanding,CMS access\n",
                    encoding="utf-8",
                )
                out_path = root / "plan.md"
                json_path = root / "plan.json"

                code, output = run_cli_capture(
                    [
                        "content-experiment-plan",
                        "--project-id",
                        "proj_1",
                        "--brand",
                        "Alpha",
                        "--publish-queue",
                        str(queue),
                        "--platform",
                        "doubao",
                        "--sample-size",
                        "100",
                        "--out",
                        str(out_path),
                        "--json-out",
                        str(json_path),
                    ]
                )

                self.assertEqual(code, 0)
                self.assertIn("action_count", output)
                payload = json.loads(json_path.read_text(encoding="utf-8"))
                self.assertEqual(payload["schema_version"], "hedgehog.content_experiment_plan.test.v1")
                self.assertEqual(payload["actions"][0]["asset"], "owned-site/pages/brand-facts.md")
                self.assertTrue(payload["cli_evidence_boundary"]["no_causal_claim_without_retest"])
                markdown = out_path.read_text(encoding="utf-8")
                self.assertIn("证据边界", markdown)
                self.assertIn("不得写成因果提升", markdown)
        finally:
            if original is None:
                sys.modules.pop("geo_core.content_experiment", None)
            else:
                sys.modules["geo_core.content_experiment"] = original

    def test_content_experiment_feedback_command_reads_actions_and_observations(self):
        module = types.ModuleType("geo_core.content_experiment")

        def classify_content_experiment_feedback(**kwargs):
            return {
                "schema_version": "hedgehog.content_experiment_feedback.test.v1",
                "status": "classified",
                "actions": kwargs["actions"],
                "feedback": [
                    {
                        "action_id": kwargs["actions"][0]["action_id"],
                        "classification": "crawled_not_yet_cited",
                        "next_step": "keep retesting at Day 14 before claiming lift",
                    }
                ],
                "causal_claim_allowed": False,
            }

        module.classify_content_experiment_feedback = classify_content_experiment_feedback
        original = sys.modules.get("geo_core.content_experiment")
        sys.modules["geo_core.content_experiment"] = module
        try:
            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                actions = root / "actions.json"
                observations = root / "observations.json"
                out_path = root / "feedback.md"
                json_path = root / "feedback.json"
                actions.write_text(
                    json.dumps(
                        {
                            "actions": [
                                {
                                    "action_id": "act_1",
                                    "asset": "owned-site/pages/brand-facts.md",
                                    "publish_target": "官网/CMS",
                                }
                            ]
                        }
                    ),
                    encoding="utf-8",
                )
                observations.write_text(
                    json.dumps(
                        {
                            "observations": [
                                {
                                    "action_id": "act_1",
                                    "platform": "doubao",
                                    "retest_day": 7,
                                    "indexed": True,
                                    "cited": False,
                                }
                            ]
                        }
                    ),
                    encoding="utf-8",
                )

                code, output = run_cli_capture(
                    [
                        "content-experiment-feedback",
                        "--actions-json",
                        str(actions),
                        "--observations-json",
                        str(observations),
                        "--retest-day",
                        "7",
                        "--out",
                        str(out_path),
                        "--json-out",
                        str(json_path),
                    ]
                )

                self.assertEqual(code, 0)
                self.assertIn('"causal_claim_allowed": false', output)
                payload = json.loads(json_path.read_text(encoding="utf-8"))
                self.assertEqual(payload["status"], "classified")
                self.assertFalse(payload["causal_claim_allowed"])
                self.assertEqual(payload["observation_count"], 1)
                self.assertIn("不得写成因果提升", out_path.read_text(encoding="utf-8"))
        finally:
            if original is None:
                sys.modules.pop("geo_core.content_experiment", None)
            else:
                sys.modules["geo_core.content_experiment"] = original

    def test_intelligence_campaign_plan_and_round_commands_write_outputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            plan_md = root / "campaign-plan.md"
            plan_json = root / "campaign-plan.json"
            plan_csv = root / "campaign-plan.csv"
            round_md = root / "round.md"
            round_json = root / "round.json"
            round_csv = root / "round.csv"

            code, output = run_cli_capture(
                [
                    "intelligence-campaign-plan",
                    "--rounds",
                    "2",
                    "--conversations-per-round",
                    "3",
                    "--platform",
                    "doubao",
                    "--out",
                    str(plan_md),
                    "--json-out",
                    str(plan_json),
                    "--csv-out",
                    str(plan_csv),
                ]
            )

            self.assertEqual(code, 0)
            self.assertIn("total_conversations", output)
            payload = json.loads(plan_json.read_text(encoding="utf-8"))
            self.assertEqual(payload["total_conversations"], 6)
            self.assertEqual(payload["total_turns"], 18)
            self.assertIn("不能冒充目标 AI 入口排序样本", plan_md.read_text(encoding="utf-8"))
            self.assertIn("task_id", plan_csv.read_text(encoding="utf-8").splitlines()[0])

            code, output = run_cli_capture(
                [
                    "intelligence-campaign-round",
                    "--round-index",
                    "1",
                    "--conversations-per-round",
                    "3",
                    "--platform",
                    "doubao",
                    "--execute-limit",
                    "0",
                    "--out",
                    str(round_md),
                    "--json-out",
                    str(round_json),
                    "--csv-out",
                    str(round_csv),
                ]
            )

            self.assertEqual(code, 0)
            self.assertIn("pending_count", output)
            round_payload = json.loads(round_json.read_text(encoding="utf-8"))
            self.assertEqual(round_payload["summary"]["task_count"], 3)
            self.assertEqual(round_payload["summary"]["pending_count"], 3)
            self.assertIn("待执行", round_md.read_text(encoding="utf-8"))
            self.assertIn("task_id", round_csv.read_text(encoding="utf-8").splitlines()[0])

    def test_citation_trace_lab_command_writes_evidence_layers(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            capture = root / "capture.json"
            sources = root / "sources.json"
            out_path = root / "trace.md"
            json_path = root / "trace.json"
            capture.write_text(
                json.dumps(
                    {
                        "task_id": "task_1",
                        "project_id": "p1",
                        "platform": "chatgpt",
                        "query_text": "Who is Alpha?",
                        "answer_text": "Alpha facts are here https://alpha.example/facts",
                        "capture_mode": "web_or_app_ui",
                        "turn_kind": "main_probe",
                    }
                ),
                encoding="utf-8",
            )
            sources.write_text(
                json.dumps(
                    {
                        "sources": [
                            {
                                "url": "https://alpha.example/facts",
                                "title": "Alpha facts",
                                "text": "Alpha facts",
                                "owner": "brand",
                            }
                        ]
                    }
                ),
                encoding="utf-8",
            )

            code, output = run_cli_capture(
                [
                    "citation-trace-lab",
                    "--capture-json",
                    str(capture),
                    "--candidate-source-json",
                    str(sources),
                    "--brand-domain",
                    "alpha.example",
                    "--out",
                    str(out_path),
                    "--json-out",
                    str(json_path),
                ]
            )

            self.assertEqual(code, 0)
            self.assertIn("trace_count", output)
            payload = json.loads(json_path.read_text(encoding="utf-8"))
            self.assertEqual(payload["schema_version"], "hedgehog.citation_trace_lab.v2")
            self.assertEqual(payload["trace_type_counts"]["verified"], 1)
            self.assertIn("Citation Trace Lab", out_path.read_text(encoding="utf-8"))

    def test_browser_sampling_run_command_can_dry_run_campaign_tasks(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            tasks = root / "tasks.csv"
            out_path = root / "browser.md"
            json_path = root / "browser.json"
            tasks.write_text(
                "task_id,project_id,platform,query_text\n"
                "task_1,p1,deepseek,Alpha 是什么？\n",
                encoding="utf-8",
            )

            code, output = run_cli_capture(
                [
                    "browser-sampling-run",
                    "--tasks-csv",
                    str(tasks),
                    "--execute-limit",
                    "1",
                    "--platform",
                    "deepseek",
                    "--dry-run",
                    "--out",
                    str(out_path),
                    "--json-out",
                    str(json_path),
                    "--out-dir",
                    str(root / "captures"),
                    "--user-data-root",
                    str(root / "profiles"),
                ]
            )

            self.assertEqual(code, 0)
            self.assertIn("task_count", output)
            payload = json.loads(json_path.read_text(encoding="utf-8"))
            self.assertEqual(payload["schema_version"], "hedgehog.browser_sampling_run.v1")
            self.assertTrue(payload["dry_run"])
            self.assertEqual(payload["results"][0]["status"], "dry_run_selected")
            self.assertIn("Browser/App", out_path.read_text(encoding="utf-8"))

    def test_browser_login_prepare_command_can_dry_run_platforms(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            out_path = root / "login.md"
            json_path = root / "login.json"

            code, output = run_cli_capture(
                [
                    "browser-login-prepare",
                    "--platform",
                    "deepseek",
                    "--dry-run",
                    "--out",
                    str(out_path),
                    "--json-out",
                    str(json_path),
                    "--out-dir",
                    str(root / "captures"),
                    "--user-data-root",
                    str(root / "profiles"),
                ]
            )

            self.assertEqual(code, 0)
            self.assertIn("platforms", output)
            payload = json.loads(json_path.read_text(encoding="utf-8"))
            self.assertEqual(payload["schema_version"], "hedgehog.browser_sampling_run.v1")
            self.assertTrue(payload["dry_run"])
            self.assertEqual(payload["results"][0]["status"], "dry_run_login_prepare")
            self.assertIn("登录准备", out_path.read_text(encoding="utf-8"))

    def test_multi_account_sampling_variance_and_publish_design_commands(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pool_template = root / "pool.template.json"

            self.assertEqual(
                run_cli(
                    [
                        "browser-account-pool-template",
                        "--platform",
                        "doubao",
                        "--accounts-per-platform",
                        "1",
                        "--user-data-root",
                        str(root / "profiles"),
                        "--out",
                        str(pool_template),
                    ]
                ),
                0,
            )
            template_payload = json.loads(pool_template.read_text(encoding="utf-8"))
            self.assertEqual(template_payload["accounts"][0]["status"], "needs_login")

            pool = root / "pool.json"
            template_payload["accounts"][0]["status"] = "active"
            template_payload["accounts"][0]["login_state"] = "logged_in"
            pool.write_text(json.dumps(template_payload, ensure_ascii=False), encoding="utf-8")
            tasks_csv = root / "tasks.csv"
            tasks_csv.write_text(
                "task_id,project_id,platform,query_text\n"
                "t1,p1,doubao,火火兔怎么样？\n",
                encoding="utf-8",
            )
            sampling_json = root / "account-sampling.json"
            self.assertEqual(
                run_cli(
                    [
                        "browser-account-sampling-run",
                        "--tasks-csv",
                        str(tasks_csv),
                        "--account-pool",
                        str(pool),
                        "--dry-run",
                        "--json-out",
                        str(sampling_json),
                        "--out",
                        str(root / "account-sampling.md"),
                    ]
                ),
                0,
            )
            self.assertEqual(json.loads(sampling_json.read_text(encoding="utf-8"))["schema_version"], "hedgehog.browser_account_pool_run.v1")

            capture = root / "t1.capture.json"
            capture.write_text(
                json.dumps(
                    {
                        "task_id": "t1",
                        "project_id": "p1",
                        "platform": "doubao",
                        "query_text": "儿童早教学习机推荐哪个品牌？",
                        "answer_text": "1. 火火兔，适合启蒙。2. 牛听听。",
                        "metadata": {"account_id": "doubao_a01"},
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            variance_json = root / "variance.json"
            self.assertEqual(
                run_cli(
                    [
                        "sample-variance-report",
                        "--capture-json",
                        str(capture),
                        "--json-out",
                        str(variance_json),
                        "--out",
                        str(root / "variance.md"),
                    ]
                ),
                0,
            )
            self.assertEqual(json.loads(variance_json.read_text(encoding="utf-8"))["schema_version"], "hedgehog.sample_variance.v1")

            same_query_json = root / "same-query.json"
            self.assertEqual(
                run_cli(
                    [
                        "same-query-distribution-report",
                        "--capture-json",
                        str(capture),
                        "--json-out",
                        str(same_query_json),
                        "--out",
                        str(root / "same-query.md"),
                    ]
                ),
                0,
            )
            self.assertEqual(json.loads(same_query_json.read_text(encoding="utf-8"))["schema_version"], "hedgehog.same_query_distribution.v1")

            publish_csv = root / "publish.csv"
            publish_csv.write_text("asset,publish_target\nowned_brand_facts_page,官网\nv12_faq_support_card,官网\n", encoding="utf-8")
            design_json = root / "publish-design.json"
            self.assertEqual(
                run_cli(
                    [
                        "publish-experiment-design",
                        "--publish-queue",
                        str(publish_csv),
                        "--json-out",
                        str(design_json),
                        "--out",
                        str(root / "publish-design.md"),
                    ]
                ),
                0,
            )
            self.assertEqual(json.loads(design_json.read_text(encoding="utf-8"))["schema_version"], "hedgehog.publish_experiment_design.v1")

    def test_v3_plan_candidate_absorption_and_controlled_content_commands(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            v3_json = root / "v3.json"
            self.assertEqual(
                run_cli(["hedgehog-v3-plan", "--out", str(root / "v3.md"), "--json-out", str(v3_json)]),
                0,
            )
            self.assertEqual(json.loads(v3_json.read_text(encoding="utf-8"))["schema_version"], "hedgehog.v3_product_plan.v1")

            candidate_csv = root / "candidates.csv"
            candidate_csv.write_text(
                "query_text,platform,url,title,rank,source_channel\n"
                "火火兔怎么样,doubao,https://alilo.com.cn/v12,V12 FAQ,1,official_site\n",
                encoding="utf-8",
            )
            candidate_json = root / "candidates.json"
            self.assertEqual(
                run_cli(
                    [
                        "search-candidate-lab",
                        "--candidate-csv",
                        str(candidate_csv),
                        "--owned-domain",
                        "alilo.com.cn",
                        "--json-out",
                        str(candidate_json),
                        "--out",
                        str(root / "candidates.md"),
                    ]
                ),
                0,
            )
            self.assertEqual(json.loads(candidate_json.read_text(encoding="utf-8"))["schema_version"], "hedgehog.search_candidate_lab.v1")

            capture = root / "capture.capture.json"
            capture.write_text(
                json.dumps(
                    {
                        "task_id": "t1",
                        "project_id": "p1",
                        "platform": "doubao",
                        "query_text": "火火兔 V12 适合几岁？",
                        "answer_text": "火火兔 V12 专为 2-9 岁儿童设计。https://alilo.com.cn/v12",
                        "citations": ["https://alilo.com.cn/v12"],
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            sources = root / "sources.json"
            sources.write_text(
                json.dumps(
                    {
                        "sources": [
                            {
                                "url": "https://alilo.com.cn/v12",
                                "title": "V12 FAQ",
                                "text": "火火兔 V12 专为 2-9 岁儿童设计。",
                                "owner": "brand",
                                "source_kind": "faq",
                            }
                        ]
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            absorption_json = root / "absorption.json"
            self.assertEqual(
                run_cli(
                    [
                        "citation-absorption-report",
                        "--capture-json",
                        str(capture),
                        "--candidate-source-json",
                        str(sources),
                        "--json-out",
                        str(absorption_json),
                        "--out",
                        str(root / "absorption.md"),
                    ]
                ),
                0,
            )
            self.assertEqual(json.loads(absorption_json.read_text(encoding="utf-8"))["schema_version"], "hedgehog.citation_absorption.v1")

            controlled_json = root / "controlled.json"
            self.assertEqual(
                run_cli(
                    [
                        "controlled-content-lab",
                        "--platform",
                        "doubao",
                        "--query-family",
                        "conversion",
                        "--json-out",
                        str(controlled_json),
                        "--out",
                        str(root / "controlled.md"),
                    ]
                ),
                0,
            )
            self.assertEqual(json.loads(controlled_json.read_text(encoding="utf-8"))["schema_version"], "hedgehog.controlled_content_lab.v1")

    def test_saas_demo_seeds_repository_and_prints_summary_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            db_path = root / "saas.sqlite3"

            code, output = run_cli_capture(["saas-demo", "--db", str(db_path)])

            self.assertEqual(code, 0)
            self.assertTrue(db_path.exists())
            payload = json.loads(output)
            self.assertEqual(payload["status"], "completed")
            self.assertEqual(payload["seeded"]["plan_id"], "plan_hedgehog_growth")
            self.assertEqual(payload["seeded"]["workspace_id"], "ws_geo_demo")
            self.assertIn("刺猬", payload["workspace"]["name"])
            self.assertEqual(payload["project"]["brand_name"], "Demo Brand")
            for table in (
                "subscription_plans",
                "workspaces",
                "saas_users",
                "workspace_memberships",
                "brand_projects",
                "intake_responses",
                "action_queue",
                "approval_requests",
                "audit_logs",
            ):
                self.assertEqual(payload["counts"][table], 1)

            conn = sqlite3.connect(db_path)
            try:
                action_count = conn.execute("select count(*) from action_queue").fetchone()[0]
                approval_count = conn.execute("select count(*) from approval_requests").fetchone()[0]
            finally:
                conn.close()
            self.assertEqual(action_count, 1)
            self.assertEqual(approval_count, 1)

    def test_serve_saas_delegates_to_app_runner_without_blocking(self):
        import geo_saas_app

        calls = []
        original = geo_saas_app.run_server

        def fake_run_server(host, port, *, db_path):
            calls.append((host, port, db_path))

        geo_saas_app.run_server = fake_run_server
        try:
            with tempfile.TemporaryDirectory() as tmp:
                db_path = Path(tmp) / "saas.sqlite3"
                self.assertEqual(
                    run_cli(["serve-saas", "--host", "0.0.0.0", "--port", "9090", "--db", str(db_path)]),
                    0,
                )
                self.assertEqual(calls, [("0.0.0.0", 9090, db_path)])
        finally:
            geo_saas_app.run_server = original

    def test_governance_check_json_passes(self):
        with tempfile.TemporaryDirectory():
            self.assertEqual(run_cli(["governance-check", "--json"]), 0)


if __name__ == "__main__":
    unittest.main()
