import json
import http.client
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.parse import urlparse
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from geo_saas_app import create_server


class SaasAppTest(unittest.TestCase):
    def test_health_intake_projects_and_demo_report_endpoints(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with RunningServer(root) as base_url:
                health = get_json(f"{base_url}/api/health")
                self.assertEqual(health["status"], "ok")
                self.assertFalse(health["database_exists"])

                schema = get_json(f"{base_url}/api/intake/schema")
                self.assertEqual(schema["schema_version"], "geo.customer_intake.v1")
                self.assertTrue(any(field["required"] for field in schema["fields"]))

                sop = get_json(f"{base_url}/api/project-sop")
                self.assertEqual(sop["schema_version"], "geo.customer_project_sop.v1")
                self.assertTrue(any(step["step_id"] == "day0_baseline" for step in sop["steps"]))

                intelligence = get_json(f"{base_url}/api/intelligence/requirements")
                self.assertEqual(intelligence["schema_version"], "geo.sampling_intelligence.v1")
                self.assertTrue(any(channel["channel_id"] == "ai_sampling" for channel in intelligence["channels"]))
                self.assertTrue(
                    any(item["requirement_id"] == "ai_platform_accounts" for item in intelligence["operator_requirements"])
                )

                free_sources = get_json(f"{base_url}/api/data-sources/free")
                self.assertEqual(free_sources["schema_version"], "geo.free_public_data_sources.v1")
                self.assertTrue(any(source["source_id"] == "common_crawl" for source in free_sources["sources"]))

                connectors = get_json(f"{base_url}/api/customer-connectors/requirements")
                self.assertEqual(connectors["schema_version"], "geo.customer_connectors.v1")
                self.assertTrue(any(connector["connector_id"] == "search_console" for connector in connectors["connectors"]))

                ai_entry = get_json(f"{base_url}/api/ai-entry/requirements")
                self.assertEqual(ai_entry["schema_version"], "geo.ai_entry_access.v1")
                self.assertTrue(any(platform["platform_id"] == "chatgpt" for platform in ai_entry["platforms"]))

                production = get_json(f"{base_url}/api/production/readiness")
                self.assertEqual(production["plan"]["schema_version"], "geo.production_saas.v1")
                self.assertEqual(production["readiness"]["schema_version"], "geo.production_saas_readiness.v1")

                evaluation = get_json(f"{base_url}/api/evaluation/framework")
                self.assertEqual(evaluation["schema_version"], "hedgehog.systematic_evaluation_framework.v1")
                self.assertTrue(any(metric["metric_id"] == "speed_to_impact" for metric in evaluation["metrics"]))

                execution_pack = get_json(f"{base_url}/api/real-execution/huohuotu")
                self.assertEqual(execution_pack["schema_version"], "hedgehog.real_execution_pack.v1")
                self.assertIn("yuanbao", execution_pack["domestic_platforms"])
                self.assertGreater(execution_pack["sampling_cell_count"], 100)

                tasks = get_json(f"{base_url}/api/real-execution/huohuotu/day0-tasks")
                self.assertEqual(tasks["schema_version"], "hedgehog.day0_sampling_tasks_api.v1")
                self.assertIn(tasks["status"], {"ready", "missing"})
                if tasks["status"] == "ready":
                    self.assertGreater(tasks["task_count"], 0)

                real_run = get_json(f"{base_url}/api/real-execution/huohuotu/latest-run")
                self.assertEqual(real_run["schema_version"], "hedgehog.real_project_run_api.v1")
                self.assertIn(real_run["status"], {"ready", "missing"})

                workspaces = get_json(f"{base_url}/api/workspaces")
                self.assertEqual(workspaces["workspaces"][0]["workspace_id"], "local")
                self.assertEqual(workspaces["workspaces"][0]["project_count"], 0)

                demo = post_json(f"{base_url}/api/demo/run")
                self.assertEqual(demo["status"], "completed")
                self.assertGreater(demo["run_count"], 0)
                self.assertGreater(demo["sample_count"], 0)
                self.assertEqual(demo["saas"]["summary"]["workspace_count"], 1)
                self.assertGreaterEqual(demo["saas"]["summary"]["action_count"], 3)
                self.assertTrue(Path(demo["artifacts"]["json"]).exists())
                self.assertTrue(Path(demo["artifacts"]["markdown"]).exists())

                projects = get_json(f"{base_url}/api/projects")
                self.assertEqual(len(projects["projects"]), 1)
                self.assertEqual(projects["projects"][0]["name"], "刺猬 (Hedgehog) SaaS Demo")
                self.assertEqual(projects["projects"][0]["brand"]["name"], "Demo Brand")
                self.assertEqual(projects["saas_projects"][0]["project_id"], "saas_project_demo")

                saas = get_json(f"{base_url}/api/saas/summary")["saas"]
                self.assertEqual(saas["workspaces"][0]["workspace_id"], "ws_demo")
                self.assertEqual(saas["projects"][0]["brand_name"], "Demo Brand")
                self.assertTrue(saas["intake_responses"])
                self.assertEqual(saas["summary"]["secret_count"], 1)
                self.assertEqual(saas["summary"]["scheduled_job_count"], 1)
                self.assertEqual(saas["summary"]["capture_count"], 1)
                self.assertEqual(saas["summary"]["billing_account_count"], 1)

                actions = get_json(f"{base_url}/api/actions")["actions"]
                approvals = get_json(f"{base_url}/api/approvals")["approvals"]
                audit = get_json(f"{base_url}/api/audit")["audit"]
                self.assertGreaterEqual(len(actions), 3)
                self.assertEqual(approvals[0]["status"], "pending")
                self.assertTrue(any(item["event_type"] == "demo.seeded" for item in audit))

                report = get_json(f"{base_url}/api/reports/latest")
                self.assertEqual(report["report"]["schema_version"], "geo.report.v1")
                self.assertIn("刺猬 (Hedgehog) SaaS Demo GEO Report", report["markdown"])
                self.assertGreater(report["report"]["metrics"]["sample_count"], 0)

                login = post_json(
                    f"{base_url}/api/auth/login",
                    {"email": "ops@example.com", "password": "demo-password-change-me"},
                )
                self.assertEqual(login["schema_version"], "geo.auth_session.v1")
                self.assertTrue(login["token"])

    def test_home_page_exposes_dashboard_sections(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with RunningServer(root) as base_url:
                post_json(f"{base_url}/api/demo/run")
                html = get_text(f"{base_url}/")

                self.assertIn("<!doctype html>", html)
                self.assertIn("刺猬 (Hedgehog) SaaS Demo", html)
                self.assertIn("Recommendation Share", html)
                self.assertIn("Task Entry", html)
                self.assertIn("Action Queue", html)
                self.assertIn("Approvals", html)
                self.assertIn("Audit Log", html)
                self.assertIn("geo-saas-data", html)
                self.assertNotIn("<script src=", html)
                self.assertNotIn("<link rel=", html)

    def test_unknown_endpoint_returns_404_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with RunningServer(root) as base_url:
                status, payload = request_json(f"{base_url}/api/missing")
                self.assertEqual(status, 404)
                self.assertEqual(payload["error"], "not_found")


class RunningServer:
    def __init__(self, root: Path):
        self.root = root
        self.server = create_server(
            "127.0.0.1",
            0,
            db_path=root / "geo.sqlite3",
            report_dir=root / "reports",
        )
        self.thread = threading.Thread(target=lambda: self.server.serve_forever(poll_interval=0.01), daemon=True)

    def __enter__(self):
        self.thread.start()
        host, port = self.server.server_address
        return f"http://{host}:{port}"

    def __exit__(self, exc_type, exc, tb):
        self.server.shutdown()
        self.thread.join(timeout=5)
        self.server.server_close()


def get_json(url: str):
    status, payload = request_json(url)
    if status >= 400:
        raise AssertionError(f"unexpected HTTP {status}: {payload}")
    return payload


def post_json(url: str, payload: dict | None = None):
    body = json.dumps(payload or {}).encode("utf-8")
    status, payload = request_json(url, method="POST", body=body)
    if status >= 400:
        raise AssertionError(f"unexpected HTTP {status}: {payload}")
    return payload


def get_text(url: str) -> str:
    status, body = request_text(url)
    if status >= 400:
        raise AssertionError(f"unexpected HTTP {status}: {body}")
    return body


def request_json(url: str, *, method: str = "GET", body: bytes | None = None):
    status, text = request_text(url, method=method, body=body, headers={"Content-Type": "application/json"})
    return status, json.loads(text)


def request_text(url: str, *, method: str = "GET", body: bytes | None = None, headers: dict[str, str] | None = None):
    parsed = urlparse(url)
    conn = http.client.HTTPConnection(parsed.hostname, parsed.port, timeout=5)
    try:
        path = parsed.path or "/"
        if parsed.query:
            path = f"{path}?{parsed.query}"
        conn.request(method, path, body=body, headers=headers or {})
        response = conn.getresponse()
        payload = response.read().decode("utf-8")
        return response.status, payload
    finally:
        conn.close()


if __name__ == "__main__":
    unittest.main()
