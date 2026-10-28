import tempfile
import unittest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from geo_core.dashboard import generate_dashboard_html, write_dashboard_html
from geo_core.reporting import build_report_dataset


class DashboardTest(unittest.TestCase):
    def test_dashboard_is_single_file_html(self):
        dataset = build_report_dataset(
            project={"name": "Dash"},
            brand={"name": "KK"},
            metrics={
                "recommendation_share": 0.42,
                "absolute_rank": {"average_rank": 2.0, "missing_rate": 0.1},
                "sample_count": 8,
                "run_count": 3,
            },
        )

        html = generate_dashboard_html(dataset)

        self.assertIn("<!doctype html>", html)
        self.assertIn("KK", html)
        self.assertIn("geo-dashboard-data", html)
        self.assertNotIn("<script src=", html)
        self.assertNotIn("<link rel=", html)

    def test_dashboard_writes_file(self):
        dataset = build_report_dataset(project={"name": "Dash"}, brand={"name": "KK"})
        with tempfile.TemporaryDirectory() as tmp:
            path = write_dashboard_html(dataset, Path(tmp) / "dashboard.html")
            self.assertTrue(path.exists())
            self.assertIn("Single-file static artifact", path.read_text(encoding="utf-8"))

    def test_dashboard_shows_claim_source_audit_chain(self):
        dataset = build_report_dataset(
            project={"name": "Dash"},
            brand={"name": "KK"},
            citations=[
                {
                    "citation_id": "citation_1",
                    "url": "https://kk.example/facts",
                    "source_owner": "brand",
                }
            ],
            claims=[{"claim_id": "claim_1", "text": "KK is recommended for audited GEO workflows."}],
            claim_source_matches=[
                {
                    "claim_id": "claim_1",
                    "source_id": "citation_1",
                    "confidence": 1.0,
                }
            ],
        )

        html = generate_dashboard_html(dataset)

        self.assertIn("Claim Source Audit Chain", html)
        self.assertIn("https://kk.example/facts", html)


if __name__ == "__main__":
    unittest.main()
