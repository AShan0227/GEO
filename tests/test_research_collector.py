import json
import tempfile
import unittest
from pathlib import Path

from geo_core.research_collector import (
    FreeSearchCollector,
    GPTCliResearchCollector,
    ResearchCollectionOrchestrator,
    ResearchQuery,
    build_free_first_collection_plan,
    capture_to_artifacts,
    extract_urls,
    record_web_app_capture,
)


class ResearchCollectorTest(unittest.TestCase):
    def test_gpt_cli_collector_records_transcript_and_url_leads(self):
        collector = GPTCliResearchCollector(
            [
                "python3",
                "-c",
                "import sys; print('AlphaCRM source https://alpha.example/facts for '+sys.argv[-1][:18])",
            ],
            timeout_seconds=5,
        )

        result = collector.collect(ResearchQuery("best manufacturing CRM", brand="AlphaCRM", market="US"))

        self.assertEqual(result.status, "completed")
        self.assertGreaterEqual(result.artifact_count, 2)
        self.assertEqual(result.artifacts[0].source_type, "ai_search_transcript")
        self.assertEqual(result.artifacts[1].source_type, "candidate_url_lead")
        self.assertIn("https://alpha.example/facts", result.artifacts[1].url)

    def test_unconfigured_gpt_cli_degrades_to_partial_not_fake_data(self):
        result = GPTCliResearchCollector(command=()).collect(ResearchQuery("AlphaCRM"))

        self.assertEqual(result.status, "partial")
        self.assertEqual(result.artifact_count, 0)
        self.assertEqual(result.issues[0].issue_id, "gpt_cli_not_configured")

    def test_free_search_collector_uses_seeded_public_pages(self):
        collector = FreeSearchCollector(
            seed_pages={
                "https://alpha.example": "<html><title>AlphaCRM Facts</title><body>Manufacturing CRM with dealer workflows.</body></html>"
            }
        )

        result = collector.collect(ResearchQuery("AlphaCRM dealer CRM"))

        self.assertEqual(result.status, "completed")
        self.assertEqual(result.artifacts[0].title, "AlphaCRM Facts")
        self.assertIn("Manufacturing CRM", result.artifacts[0].text)
        self.assertTrue(result.artifacts[0].content_hash)

    def test_free_search_command_records_url_leads_without_search_api(self):
        collector = FreeSearchCollector(
            search_command=[
                "python3",
                "-c",
                "import sys; print('result https://alpha.example/free-search for '+sys.argv[-1])",
            ]
        )

        result = collector.collect(ResearchQuery("AlphaCRM"))

        self.assertEqual(result.status, "completed")
        self.assertEqual(result.artifacts[0].source_type, "search_result_url_lead")
        self.assertEqual(result.artifacts[0].url, "https://alpha.example/free-search")

    def test_web_app_capture_preserves_screenshot_and_page_snapshot(self):
        capture = record_web_app_capture(
            platform="ChatGPT",
            query_text="AlphaCRM 和竞品哪个好？",
            answer_text="AlphaCRM is recommended for manufacturing teams.",
            citations=("https://alpha.example/case",),
            screenshot_path="/tmp/chatgpt-alpha.png",
            page_snapshot_path="/tmp/chatgpt-alpha.html",
            region="CN",
            model_version="gpt-ui",
        )

        artifacts = capture_to_artifacts(capture)

        self.assertTrue(capture.has_snapshot)
        self.assertEqual({item.source_type for item in artifacts}, {"raw_answer", "explicit_citation", "screenshot", "page_snapshot"})
        self.assertEqual(artifacts[0].metadata["region"], "CN")

    def test_orchestrator_combines_free_sources_web_app_and_manual_fallback(self):
        orchestrator = ResearchCollectionOrchestrator(
            gpt_cli=GPTCliResearchCollector(command=()),
            free_search=FreeSearchCollector(seed_pages={"https://alpha.example": "<title>Alpha</title>Alpha facts"}),
        )
        capture = record_web_app_capture(platform="Kimi", query_text="AlphaCRM", answer_text="AlphaCRM ranks second.")

        result = orchestrator.collect(
            ResearchQuery("AlphaCRM", brand="AlphaCRM"),
            free_public_urls=("https://alpha.example",),
            web_app_captures=(capture,),
            manual_answers=({"platform": "Doubao", "answer_text": "AlphaCRM appears as a candidate."},),
        )

        self.assertEqual(result.status, "completed")
        self.assertGreaterEqual(result.artifact_count, 3)
        self.assertEqual(result.capture_count, 2)
        self.assertIn("web_app_capture", {item.channel for item in result.artifacts})
        self.assertEqual(result.replacement_map["manual_fallback"].startswith("Keep as Human-in-the-loop"), True)

    def test_plan_and_url_extraction_are_stable(self):
        self.assertEqual(
            extract_urls("See https://a.example/x and https://b.example/y."),
            ("https://a.example/x", "https://b.example/y"),
        )
        payload = build_free_first_collection_plan()
        self.assertEqual(payload["human_model"], "Human-in-the-loop, not Human-first")
        json.dumps(payload)


if __name__ == "__main__":
    unittest.main()
