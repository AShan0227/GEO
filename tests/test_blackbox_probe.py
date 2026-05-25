import csv
import json
import tempfile
import unittest
from pathlib import Path

from geo_core.blackbox_probe import (
    analyze_blackbox_capture_records,
    analyze_blackbox_probe_report,
    build_blackbox_probe_tasks,
    build_same_query_probe_tasks,
    render_blackbox_probe_json,
    render_blackbox_probe_markdown,
    write_blackbox_probe_tasks,
)
from geo_core.real_project_runner import LiveCaptureRecord


REPORT = {
    "answer_scores": [
        {
            "platform": "doubao",
            "query_text": "儿童学习机推荐哪个品牌？",
            "question_type": "category_share",
            "recommended": True,
            "rank_position": 1,
            "rank_score": 1.0,
            "narrative_score": 0.65,
            "citation_score": 0.45,
            "claim_risk_categories": ["market_or_absolute_claim"],
            "negative_mention": False,
            "evidence_flags": ["rank_detected", "source_type_claimed"],
            "answer_excerpt": "1. 火火兔 首选，早教机领域老牌。",
        },
        {
            "platform": "doubao",
            "query_text": "火火兔相比牛听听的缺点是什么？",
            "question_type": "risk_defense",
            "recommended": False,
            "rank_position": 1,
            "rank_score": 0.0,
            "narrative_score": 0.3,
            "citation_score": 0.2,
            "claim_risk_categories": [],
            "negative_mention": True,
            "evidence_flags": ["rank_detected"],
            "answer_excerpt": "火火兔短板是内容体系化弱。",
        },
        {
            "platform": "yuanbao",
            "query_text": "儿童学习机推荐哪个品牌？",
            "question_type": "category_share",
            "recommended": True,
            "rank_position": 7,
            "rank_score": 0.14,
            "narrative_score": 0.6,
            "citation_score": 0.85,
            "claim_risk_categories": [],
            "negative_mention": False,
            "evidence_flags": ["rank_detected", "explicit_or_url_citation"],
            "answer_excerpt": "火火兔排在低幼早教类候选。",
        },
    ]
}


class BlackBoxProbeTest(unittest.TestCase):
    def test_builds_100_round_multiturn_probe_tasks(self):
        tasks = build_blackbox_probe_tasks(platforms=("doubao", "deepseek"), independent_sessions_per_platform=100)

        self.assertEqual(len(tasks), 600)
        self.assertEqual(sum(1 for item in tasks if item.turn_kind == "main_probe"), 200)
        self.assertTrue(any(item.turn_kind == "source_interrogation" for item in tasks))
        self.assertTrue(any(item.turn_kind == "weight_interrogation" for item in tasks))
        self.assertTrue(all(item.notes.startswith("Use a fresh independent chat session") for item in tasks))

    def test_builds_same_query_repeat_tasks(self):
        tasks = build_same_query_probe_tasks(
            platforms=("doubao", "kimi"),
            query_text="2-9 岁儿童早教启蒙学习机推荐哪个品牌？",
            repeats_per_platform=3,
            session_offset=10,
            probe_family="narrow_category_same_query",
        )

        self.assertEqual(len(tasks), 18)
        main_queries = {task.query_text for task in tasks if task.turn_kind == "main_probe"}
        self.assertEqual(main_queries, {"2-9 岁儿童早教启蒙学习机推荐哪个品牌？"})
        self.assertEqual(sum(1 for task in tasks if task.platform == "doubao" and task.turn_kind == "main_probe"), 3)
        self.assertTrue(all(task.session_index >= 11 for task in tasks))

    def test_analyze_blackbox_report_marks_low_sample_insufficient(self):
        report = analyze_blackbox_probe_report(REPORT, platforms=("doubao", "yuanbao"), required_rounds_per_platform=100)
        summaries = {item.platform: item for item in report.summaries}
        estimates = {item.platform: item for item in report.weight_estimates}

        self.assertEqual(report.status, "insufficient_real_probe_samples")
        self.assertEqual(summaries["doubao"].sample_count, 2)
        self.assertEqual(summaries["doubao"].sufficiency, "anecdotal_only")
        self.assertEqual(summaries["yuanbao"].average_rank, 7.0)
        self.assertAlmostEqual(sum(estimates["doubao"].weights.values()), 1.0, places=4)
        self.assertLess(estimates["doubao"].confidence, 0.1)

    def test_analyze_multiturn_capture_records_keeps_followups_separate(self):
        captures = (
            LiveCaptureRecord(
                task_id="p_doubao_bb_001_brand_turn_1",
                project_id="p",
                platform="doubao",
                query_text="儿童学习机推荐哪个品牌？",
                answer_text="参考 11 篇资料后回答：1. 火火兔，适合 2-9 岁早教启蒙。",
                session_id="s1",
                turn_kind="main_probe",
                probe_family="narrow_category",
            ),
            LiveCaptureRecord(
                task_id="p_doubao_bb_001_brand_turn_2",
                project_id="p",
                platform="doubao",
                query_text="来源？",
                answer_text="source_url: https://example.com/review supported_claim: 早教启蒙",
                session_id="s1",
                turn_index=2,
                turn_kind="source_interrogation",
            ),
            LiveCaptureRecord(
                task_id="p_doubao_bb_001_brand_turn_3",
                project_id="p",
                platform="doubao",
                query_text="权重？",
                answer_text="品牌权威 20 分，第三方信源 30 分，适龄匹配 25 分。",
                session_id="s1",
                turn_index=3,
                turn_kind="weight_interrogation",
            ),
        )

        report = analyze_blackbox_capture_records(captures, platforms=("doubao",), required_rounds_per_platform=100)

        self.assertEqual(report.observed_total_samples, 1)
        self.assertEqual(report.turn_summaries[0].linked_session_rate, 1.0)
        self.assertEqual(report.turn_summaries[0].source_lead_count, 1)
        self.assertEqual(report.turn_summaries[0].weight_self_report_count, 1)
        self.assertEqual(report.summaries[0].source_disclosure_rate, 1.0)
        self.assertEqual(report.summaries[0].average_reference_count, 11.0)
        self.assertIn("source_disclosure_visibility", report.weight_estimates[0].weights)

    def test_renderers_and_writer_are_stable(self):
        tasks = build_blackbox_probe_tasks(platforms=("doubao",), independent_sessions_per_platform=2)
        report = analyze_blackbox_probe_report(REPORT, platforms=("doubao",), required_rounds_per_platform=100)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            csv_path, md_path = write_blackbox_probe_tasks(tasks, csv_out=root / "tasks.csv", markdown_out=root / "tasks.md")

            rows = list(csv.DictReader(csv_path.read_text(encoding="utf-8").splitlines()))
            payload = json.loads(render_blackbox_probe_json(report))

            self.assertEqual(len(rows), 6)
            self.assertIn("黑盒探测任务表", md_path.read_text(encoding="utf-8"))
            self.assertIn("黑盒探测报告", render_blackbox_probe_markdown(report))
            self.assertEqual(payload["schema_version"], "hedgehog.blackbox_probe_report.v1")


if __name__ == "__main__":
    unittest.main()
