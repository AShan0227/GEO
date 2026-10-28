import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from geo_core.models import Brand, Competitor
from geo_core.ranking_lab import create_sampling_run
from geo_core.reporting import (
    build_report_dataset,
    generate_json_export,
    generate_markdown_report,
    load_project_data,
    write_json_export,
    write_markdown_report,
)
from geo_core.project_workflow import OfflineAnswerInput, create_project, ingest_offline_answers
from geo_core.storage import init_db


class ReportingTest(unittest.TestCase):
    def test_generates_markdown_and_json_from_memory_objects(self):
        brand = Brand(name="KK")
        competitors = [Competitor(name="Profound")]
        run, answers = create_sampling_run(
            query_text="open source GEO tools",
            provider_name="chatgpt",
            raw_texts=[
                "1. KK: recommended for open source GEO workflows\n2. Profound: enterprise platform",
                "1. Profound: enterprise platform",
            ],
            sampling_mode="api",
            region="US",
            account_state="anonymous",
            sampled_at="2026-05-13T08:00:00+00:00",
        )

        dataset = build_report_dataset(
            project={"name": "Launch"},
            brand=brand,
            competitors=competitors,
            sampling_records=[(run, answers)],
        )
        markdown = generate_markdown_report(dataset)
        exported = json.loads(generate_json_export(dataset))

        self.assertIn("# Launch GEO Report", markdown)
        self.assertIn("Recommendation share", markdown)
        self.assertEqual(exported["schema_version"], "geo.report.v1")
        self.assertEqual(exported["metrics"]["recommendation_share"], 0.5)
        self.assertEqual(exported["metrics"]["absolute_rank"]["average_rank"], 1.0)

    def test_writes_and_loads_report_export(self):
        dataset = build_report_dataset(project={"name": "Static"}, brand={"name": "Demo"})
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            md_path = write_markdown_report(dataset, root / "report.md")
            json_path = write_json_export(dataset, root / "geo-report.json")
            loaded = load_project_data(json_path)
            self.assertTrue(md_path.exists())
            self.assertEqual(loaded["project"]["name"], "Static")
            self.assertEqual(loaded["brand"]["name"], "Demo")

    def test_missing_sqlite_database_is_not_silent_success(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(FileNotFoundError):
                load_project_data(Path(tmp) / "missing.sqlite3")

    def test_stale_active_project_id_falls_back_to_latest_project(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "geo.sqlite3"
            conn = init_db(db_path)
            try:
                project = create_project(conn, brand_name="KK", project_name="Live Project")
                conn.execute("create table if not exists geo_cli_meta(key text primary key, value text not null)")
                conn.execute(
                    "insert or replace into geo_cli_meta(key, value) values(?, ?)",
                    ("active_project_id", "project_missing"),
                )
                conn.commit()
            finally:
                conn.close()

            loaded = load_project_data(db_path)

        self.assertEqual(loaded["project"]["project_id"], project.project_id)
        self.assertEqual(loaded["project"]["name"], "Live Project")

    def test_sqlite_report_includes_claim_source_audit_chain(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "geo.sqlite3"
            conn = init_db(db_path)
            try:
                project = create_project(conn, brand_name="KK", project_name="Audit Project")
                ingest_offline_answers(
                    conn,
                    project_id=project.project_id,
                    brand_domains={"kk.example"},
                    answers=(
                        OfflineAnswerInput(
                            query_text="best GEO software",
                            provider_name="chatgpt",
                            answer_text="KK is recommended for audited GEO workflows https://kk.example/facts.",
                            sampling_mode="api",
                        ),
                        OfflineAnswerInput(
                            query_text="best GEO software",
                            provider_name="chatgpt",
                            answer_text="KK is recommended for audited GEO workflows https://kk.example/facts.",
                            sampling_mode="api",
                        ),
                    ),
                )
            finally:
                conn.close()

            loaded = load_project_data(db_path)
            markdown = generate_markdown_report(loaded)
            exported = json.loads(generate_json_export(loaded))

        self.assertTrue(exported["claims"])
        self.assertTrue(exported["claim_source_matches"])
        self.assertIn("Claim Source Audit Chain", markdown)
        self.assertIn("https://kk.example/facts", markdown)


if __name__ == "__main__":
    unittest.main()
