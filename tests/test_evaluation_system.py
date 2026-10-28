import json
import tempfile
import unittest
from pathlib import Path

from geo_core.evaluation_system import (
    DOMESTIC_AI_PLATFORM_PRIORITIES,
    EvaluationCycleSnapshot,
    build_day0_sampling_tasks,
    build_domestic_real_execution_pack,
    build_systematic_evaluation_framework,
    compare_cycles,
    evaluate_cycle,
    write_day0_sampling_tasks,
    write_evaluation_framework,
    write_real_execution_pack,
)


class EvaluationSystemTest(unittest.TestCase):
    def test_framework_encodes_north_star_black_box_and_speed_logic(self):
        framework = build_systematic_evaluation_framework()
        payload = framework.to_dict()

        self.assertEqual(payload["schema_version"], "hedgehog.systematic_evaluation_framework.v1")
        self.assertIn("AI recommendation share lift", payload["north_star"])
        self.assertIn("absolute AI rank lift", payload["north_star"])
        self.assertAlmostEqual(sum(payload["brand_weight_model"].values()), 1.0)
        self.assertTrue(any(item["metric_id"] == "speed_to_impact" for item in payload["metrics"]))
        self.assertTrue(any(item["signal_id"] == "source_proximity" for item in payload["black_box_signals"]))
        self.assertTrue(any(item["improves_ranking_directly"] for item in payload["phases"]))

    def test_cycle_evaluation_and_comparison_drive_iteration_actions(self):
        baseline = evaluate_cycle(
            EvaluationCycleSnapshot(
                project_id="seed-001",
                cycle_id="day0",
                day=0,
                phase="day0_baseline",
                metrics={
                    "recommendation_share": 0.20,
                    "absolute_rank_score": 0.15,
                    "narrative_quality": 0.55,
                    "citation_quality": 0.20,
                    "evidence_confidence": 0.80,
                    "sampling_reproducibility": 0.90,
                },
                evidence_refs=("raw_answer", "citation", "screenshot"),
            )
        )
        retest = evaluate_cycle(
            EvaluationCycleSnapshot(
                project_id="seed-001",
                cycle_id="day7",
                day=7,
                phase="retest",
                metrics={
                    "recommendation_share": 0.35,
                    "absolute_rank_score": 0.28,
                    "narrative_quality": 0.70,
                    "citation_quality": 0.32,
                    "evidence_confidence": 0.82,
                    "sampling_reproducibility": 0.88,
                },
                evidence_refs=("raw_answer", "citation", "screenshot"),
                action_ids=("faq_repair", "schema_repair"),
            )
        )

        comparison = compare_cycles(baseline, retest)

        self.assertTrue(comparison.impact_detected)
        self.assertGreater(comparison.north_star_lift, 0)
        self.assertGreater(comparison.speed_score, 0)
        self.assertIn(comparison.attribution_level, {"observed", "mechanism_supported"})
        json.dumps(comparison.to_dict(), ensure_ascii=False)

    def test_domestic_real_execution_pack_is_brand_first_and_all_domestic_entry_ready(self):
        pack = build_domestic_real_execution_pack(
            project_id="seed-001-huohuotu",
            brand="火火兔 / Alilo",
            core_product="火火兔 V12 早教学习机",
            competitors=("牛听听", "学而思智能", "斑马"),
        )
        payload = pack.to_dict()

        self.assertEqual(payload["schema_version"], "hedgehog.real_execution_pack.v1")
        self.assertEqual(len(payload["domestic_platforms"]), len(DOMESTIC_AI_PLATFORM_PRIORITIES))
        self.assertIn("yuanbao", payload["domestic_platforms"])
        self.assertIn("doubao", payload["domestic_platforms"])
        self.assertIn("kimi", payload["domestic_platforms"])
        self.assertIn("deepseek", payload["domestic_platforms"])
        self.assertGreater(payload["sampling_cell_count"], 100)
        self.assertIn("品牌排序提升", payload["query_plan"]["business_goals"])
        self.assertTrue(any("火火兔 / Alilo" in item["text"] for item in payload["query_plan"]["top_queries"]))
        self.assertIn("CMS access", payload["blockers_not_needed_for_start"])

    def test_day0_sampling_tasks_cover_each_domestic_platform_with_repeated_rounds(self):
        pack = build_domestic_real_execution_pack(
            project_id="seed-001-huohuotu",
            brand="火火兔 / Alilo",
            core_product="火火兔 V12 早教学习机",
            competitors=("牛听听", "学而思智能", "斑马"),
        )

        tasks = build_day0_sampling_tasks(pack, queries_per_platform=2, rounds_per_query=3)

        self.assertEqual(len(tasks), len(DOMESTIC_AI_PLATFORM_PRIORITIES) * 2 * 3)
        self.assertEqual({task.day for task in tasks}, {0})
        self.assertEqual({task.sampling_mode for task in tasks}, {"ui"})
        self.assertTrue(all(task.portal_url.startswith("https://") for task in tasks))
        self.assertTrue(any(task.platform == "yuanbao" for task in tasks))
        self.assertTrue(any(task.round_index == 3 for task in tasks))

    def test_writers_create_json_and_markdown_artifacts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            framework_json, framework_md = write_evaluation_framework(
                json_out=root / "framework.json",
                markdown_out=root / "framework.md",
            )
            pack = build_domestic_real_execution_pack(
                project_id="seed-001-huohuotu",
                brand="火火兔 / Alilo",
                core_product="火火兔 V12 早教学习机",
                competitors=("牛听听",),
            )
            pack_json, pack_md = write_real_execution_pack(
                pack,
                json_out=root / "pack.json",
                markdown_out=root / "pack.md",
            )

            self.assertEqual(json.loads(framework_json.read_text(encoding="utf-8"))["schema_version"], "hedgehog.systematic_evaluation_framework.v1")
            self.assertIn("刺猬系统评估", framework_md.read_text(encoding="utf-8"))
            self.assertEqual(json.loads(pack_json.read_text(encoding="utf-8"))["schema_version"], "hedgehog.real_execution_pack.v1")
            self.assertIn("真实执行包", pack_md.read_text(encoding="utf-8"))

    def test_day0_task_writer_creates_operator_csv_and_markdown(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pack = build_domestic_real_execution_pack(
                project_id="seed-001-huohuotu",
                brand="火火兔 / Alilo",
                core_product="火火兔 V12 早教学习机",
                competitors=("牛听听",),
            )

            csv_path, md_path, tasks = write_day0_sampling_tasks(
                pack,
                csv_out=root / "tasks.csv",
                markdown_out=root / "tasks.md",
                queries_per_platform=1,
                rounds_per_query=2,
            )

            self.assertEqual(len(tasks), len(DOMESTIC_AI_PLATFORM_PRIORITIES) * 2)
            self.assertIn("task_id,project_id,platform", csv_path.read_text(encoding="utf-8").splitlines()[0])
            self.assertIn("Day 0 国内 AI 采样任务表", md_path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
