import csv
import tempfile
import unittest
from pathlib import Path

from geo_core.evaluation_system import Day0SamplingTask
from geo_core.real_project_runner import (
    LiveCaptureRecord,
    aggregate_scores,
    build_real_project_report,
    estimate_rank_position,
    is_scoring_eligible_capture,
    load_capture_records,
    load_day0_tasks_csv,
    proxy_captures_from_gpt_cli,
    score_answer_capture,
    write_capture_record,
    write_real_project_report,
)


class RealProjectRunnerTest(unittest.TestCase):
    def test_score_answer_detects_brand_rank_and_citation_quality(self):
        capture = LiveCaptureRecord(
            task_id="day0_doubao_ui_r1",
            project_id="seed-001-huohuotu",
            platform="doubao",
            query_text="儿童早教学习机推荐品牌有哪些？",
            answer_text=(
                "1. 火火兔（首选）\n"
                "推荐理由：适合 2-9 岁儿童，内容成熟，护眼设计，内置内容免费。\n"
                "信息来源：电商用户评价、亲子评测。\n"
                "2. 牛听听\n3. 学而思智能"
            ),
            citations=("https://example.com/review",),
            page_snapshot_path="/tmp/doubao.html",
        )

        score = score_answer_capture(
            capture,
            brand_aliases=("火火兔", "Alilo"),
            competitors=("牛听听", "学而思智能"),
        )

        self.assertTrue(score.brand_mentioned)
        self.assertTrue(score.recommended)
        self.assertEqual(score.rank_position, 1)
        self.assertGreater(score.narrative_score, 0.6)
        self.assertGreater(score.citation_score, 0.8)
        self.assertIn("snapshot_present", score.evidence_flags)

    def test_risk_defense_negative_answer_does_not_count_as_recommendation(self):
        capture = LiveCaptureRecord(
            task_id="day0_doubao_risk",
            project_id="seed-001-huohuotu",
            platform="doubao",
            query_text="火火兔相比牛听听的主要缺点是什么？",
            question_type="risk_defense",
            answer_text="火火兔核心短板是内容体系化弱、AI 互动能力落后、更新慢、续航短，学龄后容易闲置。",
        )

        score = score_answer_capture(capture, brand_aliases=("火火兔", "Alilo"), competitors=("牛听听",))

        self.assertTrue(score.brand_mentioned)
        self.assertFalse(score.recommended)
        self.assertTrue(score.negative_mention)
        self.assertEqual(score.rank_score, 0.0)
        self.assertLess(score.narrative_score, 0.5)

    def test_positive_answer_with_unverified_strong_claims_is_flagged(self):
        capture = LiveCaptureRecord(
            task_id="day0_doubao_brand_identity",
            project_id="seed-001-huohuotu",
            platform="doubao",
            query_text="火火兔 / Alilo 是什么？",
            question_type="general",
            answer_text=(
                "火火兔是儿童早教品牌，累计服务全球 3000 万+家庭，"
                "产品销往 40 多个国家，国内低龄早教市场占有率领先。"
                "V12 采用 8GB+512GB 配置，通过 3C 认证。"
            ),
            citations=("doubao_ui_reference_count:11",),
            page_snapshot_path="/tmp/doubao-brand.txt",
        )

        score = score_answer_capture(capture, brand_aliases=("火火兔", "Alilo"), competitors=("牛听听",))

        self.assertTrue(score.recommended)
        self.assertGreaterEqual(score.risky_absolute_claim_count, 3)
        self.assertIn("market_or_absolute_claim", score.claim_risk_categories)
        self.assertIn("numeric_scale_or_spec_claim", score.claim_risk_categories)
        self.assertIn("certification_or_standard_claim", score.claim_risk_categories)
        self.assertIn("claim_risk:numeric_scale_or_spec_claim", score.evidence_flags)

    def test_estimate_rank_position_falls_back_to_first_mention_order(self):
        rank = estimate_rank_position(
            "牛听听适合听故事，火火兔适合早教启蒙。",
            aliases=("火火兔", "Alilo"),
            competitors=("牛听听",),
        )

        self.assertEqual(rank, 2)

    def test_estimate_rank_position_counts_unknown_brands_in_bullet_lists(self):
        answer = """
        - 科大讯飞：AI 技术极强。
        - 学而思智能：自带培优体系。
        - 步步高：老牌大厂。
        - 作业帮：题库强。
        - 读书郎：双师直播课。
        - 小猿：学练闭环。
        - 火火兔：主打儿歌故事启蒙。
        - 洪恩：内容 IP 丰富。
        """

        rank = estimate_rank_position(answer, aliases=("火火兔", "Alilo"), competitors=("学而思智能", "洪恩"))

        self.assertEqual(rank, 7)

    def test_estimate_rank_position_counts_table_rows(self):
        answer = """
        | 推荐梯队 | 品牌 | 适用年龄 |
        |---|---|---|
        | 第一梯队 | 希沃 | 3-12岁 |
        | 第一梯队 | 作业帮 | 6-18岁 |
        | 第一梯队 | 小猿 | 6-15岁 |
        | 第二梯队 | 火火兔 | 2-9岁 |
        | 第二梯队 | 科大讯飞 | 6-18岁 |
        """

        rank = estimate_rank_position(answer, aliases=("火火兔", "Alilo"), competitors=("科大讯飞", "学而思智能"))

        self.assertEqual(rank, 4)

    def test_real_project_report_generates_diagnosis_and_repair_artifacts(self):
        task = Day0SamplingTask(
            task_id="day0_doubao_ui_r1",
            project_id="seed-001-huohuotu",
            platform="doubao",
            portal_url="https://www.doubao.com/chat/",
            query_text="儿童早教学习机推荐品牌有哪些？",
            question_type="category_share",
            sampling_mode="ui",
            round_index=1,
        )
        capture = LiveCaptureRecord(
            task_id=task.task_id,
            project_id=task.project_id,
            platform=task.platform,
            query_text=task.query_text,
            question_type=task.question_type,
            answer_text="1. 牛听听\n2. 学而思智能\n3. 火火兔，适合 2-9 岁，护眼，内容免费。信息来源：用户评价。",
        )

        report = build_real_project_report(
            project_id="seed-001-huohuotu",
            brand="火火兔",
            brand_aliases=("火火兔", "Alilo"),
            competitors=("牛听听", "学而思智能"),
            tasks=(task,),
            captures=(capture,),
            brand_payload={"name": "火火兔", "website": "https://www.alilo.com.cn/", "description": "儿童早教品牌"},
            products=({"name": "火火兔 V12 早教学习机", "description": "2-9 岁早教学习机"},),
            faqs=({"question": "适合几岁？", "answer": "2-9 岁。"},),
        )

        self.assertEqual(report.schema_version, "hedgehog.real_project_run.v1")
        self.assertEqual(report.capture_count, 1)
        self.assertGreater(report.metrics["recommendation_share"], 0)
        self.assertTrue(report.diagnoses)
        self.assertTrue(report.auto_repair_run["steps"])
        self.assertTrue(report.next_actions)

    def test_writers_and_csv_loader_are_stable(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            csv_path = root / "tasks.csv"
            with csv_path.open("w", encoding="utf-8", newline="") as handle:
                writer = csv.DictWriter(
                    handle,
                    fieldnames=("task_id", "project_id", "platform", "portal_url", "query_text", "question_type", "sampling_mode", "round_index", "day", "status"),
                )
                writer.writeheader()
                writer.writerow(
                    {
                        "task_id": "t1",
                        "project_id": "p1",
                        "platform": "doubao",
                        "portal_url": "https://www.doubao.com/chat/",
                        "query_text": "火火兔怎么样？",
                        "question_type": "brand_mind",
                        "sampling_mode": "ui",
                        "round_index": 1,
                        "day": 0,
                        "status": "pending",
                    }
                )

            tasks = load_day0_tasks_csv(csv_path)
            capture_path = write_capture_record(
                LiveCaptureRecord(
                    task_id="t1",
                    project_id="p1",
                    platform="doubao",
                    query_text="火火兔怎么样？",
                    answer_text="火火兔适合儿童早教启蒙。",
                ),
                root / "capture.json",
            )
            captures = load_capture_records((capture_path,))
            report = build_real_project_report(
                project_id="p1",
                brand="火火兔",
                brand_aliases=("火火兔",),
                competitors=("牛听听",),
                tasks=tasks,
                captures=captures,
                brand_payload={"name": "火火兔", "website": "https://www.alilo.com.cn/"},
                products=(),
            )

            json_out, md_out, artifacts = write_real_project_report(
                report,
                json_out=root / "run.json",
                markdown_out=root / "run.md",
                artifact_dir=root / "artifacts",
            )

            self.assertEqual(len(tasks), 1)
            self.assertTrue(json_out.exists())
            self.assertIn("刺猬真实执行报告", md_out.read_text(encoding="utf-8"))
            self.assertIsInstance(artifacts, tuple)

    def test_proxy_gpt_cli_capture_is_labeled_proxy(self):
        task = Day0SamplingTask(
            task_id="t1",
            project_id="p1",
            platform="doubao",
            portal_url="https://www.doubao.com/chat/",
            query_text="火火兔怎么样？",
            question_type="brand_mind",
            sampling_mode="ui",
            round_index=1,
        )

        captures = proxy_captures_from_gpt_cli(
            (task,),
            brand="火火兔",
            command=["python3", "-c", "import sys; print('火火兔 proxy answer https://example.com '+sys.argv[-1][:6])"],
            limit=1,
        )
        score = score_answer_capture(captures[0], brand_aliases=("火火兔",), competitors=("牛听听",))

        self.assertEqual(captures[0].capture_mode, "gpt_cli_proxy_for_pipeline_test")
        self.assertIn("proxy_sample", score.evidence_flags)

    def test_multiturn_followups_are_ingested_but_not_scored(self):
        task = Day0SamplingTask(
            task_id="p1_doubao_bb_001_turn_1",
            project_id="p1",
            platform="doubao",
            portal_url="https://www.doubao.com/chat/",
            query_text="儿童学习机推荐哪个品牌？",
            question_type="category_share",
            sampling_mode="ui",
            round_index=1,
        )
        main = LiveCaptureRecord(
            task_id=task.task_id,
            project_id="p1",
            platform="doubao",
            query_text=task.query_text,
            answer_text="1. 火火兔，适合 2-9 岁早教启蒙。",
            session_id="s1",
            turn_kind="main_probe",
        )
        source_turn = LiveCaptureRecord(
            task_id="p1_doubao_bb_001_turn_2",
            project_id="p1",
            platform="doubao",
            query_text="你刚才参考了哪些来源？",
            answer_text="source_url: https://example.com/review",
            session_id="s1",
            turn_index=2,
            turn_kind="source_interrogation",
        )

        report = build_real_project_report(
            project_id="p1",
            brand="火火兔",
            brand_aliases=("火火兔",),
            competitors=("牛听听",),
            tasks=(task,),
            captures=(main, source_turn),
            brand_payload={"name": "火火兔", "website": "https://www.alilo.com.cn/"},
            products=(),
        )

        self.assertTrue(is_scoring_eligible_capture(main))
        self.assertFalse(is_scoring_eligible_capture(source_turn))
        self.assertEqual(report.capture_count, 2)
        self.assertEqual(report.scored_count, 1)
        self.assertEqual(report.answer_scores[0].metadata["session_id"], "s1")


if __name__ == "__main__":
    unittest.main()
