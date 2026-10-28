import json
import tempfile
import unittest
from pathlib import Path

from geo_core.citation_lab import (
    analyze_citations,
    build_citation_trace_lab,
    citation_score,
    extract_claims,
    extract_explicit_citations,
    match_claims_to_sources,
    render_citation_trace_lab_json,
    render_citation_trace_lab_markdown,
)
from geo_core.models import RawAnswer, SourceSnapshot
from geo_core.real_project_runner import LiveCaptureRecord


class CitationLabTest(unittest.TestCase):
    def test_extract_markdown_and_plain_urls(self):
        answer = RawAnswer(run_id="run_1", text="参考 [报告](https://example.com/report) 和 https://news.example.com/a")
        citations = extract_explicit_citations(answer)

        self.assertEqual(len(citations), 2)
        self.assertTrue(all(c.explicit for c in citations))

    def test_claim_match_can_be_inferred(self):
        answer = RawAnswer(run_id="run_1", text="AlphaCRM 适合制造业团队使用。")
        claims = extract_claims(answer)
        matches = match_claims_to_sources(claims, {"source_1": "AlphaCRM 适合制造业团队使用，并提供案例。"}, inferred=True)

        self.assertTrue(matches)
        self.assertTrue(matches[0].inferred)
        self.assertEqual(matches[0].attribution_level, "inferred")
        self.assertEqual(matches[0].certainty, "uncertain")
        self.assertGreater(citation_score([], matches), 0)

    def test_explicit_url_citation_keeps_url_span_and_owner(self):
        answer = RawAnswer(
            run_id="run_1",
            text="KK is a strong option according to [the fact sheet](https://kk.example/facts).",
        )

        citations = extract_explicit_citations(answer, brand_domains={"kk.example"})

        self.assertEqual(len(citations), 1)
        citation = citations[0]
        self.assertEqual(citation.url, "https://kk.example/facts")
        self.assertEqual(citation.title, "the fact sheet")
        self.assertEqual(citation.source_owner, "brand")
        self.assertEqual(citation.attribution_level, "observed")
        self.assertEqual(citation.certainty, "certain")
        self.assertEqual(answer.text[citation.evidence.start : citation.evidence.end], citation.url)

    def test_claim_evidence_span_and_explicit_claim_match(self):
        answer = RawAnswer(
            run_id="run_1",
            text="KK is recommended for AI-readable pages https://kk.example/facts. CompetitorX is broader.",
        )

        analysis = analyze_citations(answer, brand_domains={"kk.example"})

        self.assertEqual(len(analysis.claims), 2)
        first_claim = analysis.claims[0]
        self.assertEqual(answer.text[first_claim.evidence.start : first_claim.evidence.end], first_claim.text)
        explicit_matches = [match for match in analysis.claim_source_matches if not match.inferred]
        self.assertEqual(len(explicit_matches), 1)
        self.assertEqual(explicit_matches[0].claim_id, first_claim.claim_id)
        self.assertEqual(explicit_matches[0].certainty, "certain")

    def test_implicit_citation_is_inferred_and_uncertain(self):
        answer = RawAnswer(
            run_id="run_1",
            text="KK publishes AI-readable product pages with canonical claims and updated dates.",
        )
        source = SourceSnapshot(
            url="https://kk.example/ai-summary",
            title="KK AI summary",
            text="AI-readable product pages include canonical claims and updated dates.",
            owner="brand",
        )

        analysis = analyze_citations(answer, candidate_sources=[source])

        implicit_citations = [citation for citation in analysis.citations if not citation.explicit]
        inferred_matches = [match for match in analysis.claim_source_matches if match.inferred]
        self.assertEqual(len(implicit_citations), 1)
        self.assertEqual(implicit_citations[0].attribution_level, "inferred")
        self.assertEqual(implicit_citations[0].certainty, "uncertain")
        self.assertTrue(inferred_matches)
        self.assertEqual(inferred_matches[0].attribution_level, "inferred")
        self.assertEqual(inferred_matches[0].certainty, "uncertain")

    def test_citation_trace_lab_separates_visible_self_reported_inferred_and_verified(self):
        source = SourceSnapshot(
            url="https://kk.example/facts",
            title="KK facts",
            text="KK publishes AI-readable product pages with canonical claims and updated dates.",
            owner="brand",
        )
        captures = [
            {
                "platform": "chatgpt",
                "query_text": "Who is KK?",
                "answer_text": "KK is useful. https://kk.example/facts",
                "capture_mode": "web_or_app_ui",
                "turn_kind": "main_probe",
            },
            {
                "platform": "chatgpt",
                "query_text": "sources?",
                "answer_text": "I used https://kk.example/facts",
                "capture_mode": "web_or_app_ui",
                "turn_kind": "source_interrogation",
            },
            {
                "platform": "kimi",
                "query_text": "What pages does KK publish?",
                "answer_text": "KK publishes AI-readable product pages with canonical claims and updated dates.",
                "capture_mode": "web_or_app_ui",
                "turn_kind": "main_probe",
            },
        ]

        report = build_citation_trace_lab(captures, candidate_sources=[source], brand_domains={"kk.example"})
        payload = json.loads(render_citation_trace_lab_json(report))
        markdown = render_citation_trace_lab_markdown(report)

        self.assertEqual(payload["schema_version"], "hedgehog.citation_trace_lab.v2")
        self.assertIn("verified", payload["trace_type_counts"])
        self.assertIn("self_reported", payload["trace_type_counts"])
        self.assertIn("inferred", payload["trace_type_counts"])
        self.assertGreaterEqual(payload["platform_weight_eligible_count"], 1)
        self.assertEqual(payload["evidence_priority"], ["verified", "visible", "inferred", "self_reported"])
        self.assertTrue(payload["platform_source_matrix"])
        self.assertIn("account_counts", payload)
        self.assertIn("Citation Trace Lab", markdown)

    def test_source_followup_visible_links_are_not_weight_eligible(self):
        captures = [
            {
                "platform": "doubao",
                "query_text": "Who is KK?",
                "answer_text": "KK is useful. https://kk.example/facts",
                "capture_mode": "web_or_app_ui",
                "turn_kind": "main_probe",
            },
            {
                "platform": "doubao",
                "query_text": "sources?",
                "answer_text": "source_url: https://kk.example/facts",
                "capture_mode": "web_or_app_ui",
                "turn_kind": "source_interrogation",
            },
        ]

        report = build_citation_trace_lab(captures, brand_domains={"kk.example"})
        payload = json.loads(render_citation_trace_lab_json(report))
        eligible = [trace for trace in payload["traces"] if trace["can_update_platform_weight"]]

        self.assertEqual(len(eligible), 1)
        self.assertEqual(eligible[0]["turn_kind"], "main_probe")

    def test_citation_trace_uses_source_disclosure_snapshot_urls(self):
        with tempfile.TemporaryDirectory() as tmp:
            snapshot = Path(tmp) / "doubao.html"
            snapshot.write_text(
                '<html><body><a href="https://review.example/facts">facts</a></body></html>',
                encoding="utf-8",
            )
            capture = LiveCaptureRecord(
                task_id="t1",
                project_id="p1",
                platform="doubao",
                query_text="Who is KK?",
                answer_text="KK is useful.",
                capture_mode="web_or_app_ui",
                turn_kind="main_probe",
                page_snapshot_path=str(snapshot),
                metadata={"account_id": "doubao_a01"},
            )

            report = build_citation_trace_lab([capture])
            payload = json.loads(render_citation_trace_lab_json(report))
            urls = {trace["url"] for trace in payload["traces"]}

            self.assertIn("https://review.example/facts", urls)
            self.assertEqual(payload["platform_counts"]["doubao"], 1)
            self.assertEqual(payload["platform_weight_eligible_count"], 1)


if __name__ == "__main__":
    unittest.main()
