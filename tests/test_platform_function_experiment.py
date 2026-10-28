import csv
import json
import tempfile
import unittest
from pathlib import Path

from geo_core.platform_function_experiment import (
    assess_platform_function_phase_one_gate,
    build_platform_function_phase_two_plan,
    build_platform_function_task_rows,
    build_query_blueprints,
    completed_task_ids_from_capture_dir,
    remap_desired_accounts,
    select_cell_deepening_tranche,
    select_stratified_main_tranche,
    summarize_platform_function_tasks,
    write_valid_capture_index,
    write_platform_function_experiment_files,
)


class PlatformFunctionExperimentTest(unittest.TestCase):
    def test_generates_balanced_24k_task_rows(self):
        rows = build_platform_function_task_rows()
        summary = summarize_platform_function_tasks(rows)

        self.assertEqual(summary.schema_version, "hedgehog.platform_function_24k_tasks.v1")
        self.assertEqual(summary.main_sample_count, 24000)
        self.assertEqual(summary.round_count, 12)
        self.assertEqual(set(summary.main_samples_by_platform.values()), {6000})
        self.assertEqual(set(summary.main_samples_by_brand.values()), {6000})
        self.assertEqual(set(summary.main_samples_by_question_class.values()), {4000})
        self.assertEqual(set(summary.main_samples_per_round.values()), {2000})
        self.assertEqual(summary.account_targets_by_platform["doubao"]["doubao_a01"], 720)
        self.assertEqual(summary.account_targets_by_platform["doubao"]["doubao_a09"], 600)

    def test_query_blueprints_cover_four_brands_six_classes_five_variants(self):
        blueprints = build_query_blueprints()
        self.assertEqual(len(blueprints), 4 * 6 * 5)
        self.assertEqual(len({item.brand_id for item in blueprints}), 4)
        self.assertEqual(len({item.question_class for item in blueprints}), 6)
        self.assertTrue(any(item.brand_id == "techtcm_wenzhen" and "疗效承诺" in item.guardrail for item in blueprints))

    def test_writes_round_files_and_summary(self):
        rows = build_platform_function_task_rows(platforms=("doubao",), repeats_per_cell=1, round_count=1)
        with tempfile.TemporaryDirectory() as tmp:
            paths = write_platform_function_experiment_files(rows, out_dir=Path(tmp))

            self.assertTrue(paths["all_tasks_csv"].exists())
            self.assertTrue(paths["summary_json"].exists())
            payload = json.loads(paths["summary_json"].read_text(encoding="utf-8"))
            self.assertEqual(payload["main_sample_count"], 120)

            with paths["all_main_csv"].open("r", encoding="utf-8", newline="") as handle:
                main_rows = tuple(csv.DictReader(handle))
            self.assertEqual(len(main_rows), 120)
            self.assertIn("desired_account_id", main_rows[0])

    def test_stratified_tranche_avoids_csv_order_bias(self):
        rows = build_platform_function_task_rows(platforms=("doubao",), repeats_per_cell=2, round_count=1)
        dict_rows = [row.to_dict() for row in rows]
        selected, plan = select_stratified_main_tranche(
            dict_rows,
            platforms=("doubao",),
            per_platform_limit=120,
        )

        self.assertEqual(len(selected), 120)
        self.assertEqual(plan.selected_by_platform, {"doubao": 120})
        self.assertEqual(set(plan.selected_by_brand.values()), {30})
        self.assertEqual(set(plan.selected_by_question_class.values()), {20})
        self.assertEqual(set(plan.selected_by_variant.values()), {24})

    def test_stratified_tranche_skips_completed_task_ids(self):
        rows = build_platform_function_task_rows(platforms=("doubao",), repeats_per_cell=2, round_count=1)
        dict_rows = [row.to_dict() for row in rows if row.turn_index == 1]
        completed = [dict_rows[0]["task_id"]]
        selected, _ = select_stratified_main_tranche(
            dict_rows,
            completed_task_ids=completed,
            platforms=("doubao",),
            per_platform_limit=1,
        )

        self.assertEqual(len(selected), 1)
        self.assertNotEqual(selected[0]["task_id"], completed[0])

    def test_cell_deepening_tranche_targets_high_value_cells(self):
        rows = build_platform_function_task_rows(platforms=("doubao",), repeats_per_cell=5, round_count=1)
        dict_rows = [row.to_dict() for row in rows]
        selected, plan = select_cell_deepening_tranche(
            dict_rows,
            platforms=("doubao",),
            brand_ids=("huohuotu_alilo",),
            question_classes=("brand_ranking",),
            variant_indexes=(1,),
            target_per_cell=3,
            max_total=10,
        )

        self.assertEqual(len(selected), 3)
        self.assertEqual(plan.selected_by_platform, {"doubao": 3})
        self.assertEqual(plan.selected_by_brand, {"huohuotu_alilo": 3})
        self.assertEqual(plan.selected_by_question_class, {"brand_ranking": 3})
        self.assertEqual(set(row["variant_index"] for row in selected), {"1"})

    def test_cell_deepening_tranche_fills_cells_closest_to_target_first(self):
        rows = build_platform_function_task_rows(platforms=("doubao",), repeats_per_cell=5, round_count=1)
        dict_rows = [row.to_dict() for row in rows]
        near_target_rows = [
            row
            for row in dict_rows
            if str(row["turn_index"]) == "1"
            and row["brand_id"] == "techtcm_wenzhen"
            and row["question_class"] == "risk_negative"
            and str(row["variant_index"]) == "5"
        ]
        completed = [row["task_id"] for row in near_target_rows[:2]]

        selected, _ = select_cell_deepening_tranche(
            dict_rows,
            completed_task_ids=completed,
            platforms=("doubao",),
            target_per_cell=3,
            max_total=1,
        )

        self.assertEqual(len(selected), 1)
        self.assertEqual(selected[0]["brand_id"], "techtcm_wenzhen")
        self.assertEqual(selected[0]["question_class"], "risk_negative")
        self.assertEqual(selected[0]["variant_index"], "5")

    def test_cell_deepening_tranche_excludes_platforms_without_usable_accounts(self):
        rows = build_platform_function_task_rows(platforms=("doubao", "kimi"), repeats_per_cell=2, round_count=1)
        dict_rows = [row.to_dict() for row in rows]

        selected, plan = select_cell_deepening_tranche(
            dict_rows,
            target_per_cell=1,
            max_total=20,
            available_account_ids_by_platform={"kimi": ("kimi_a01",)},
        )

        self.assertEqual(plan.selected_by_platform, {"kimi": 20})
        self.assertEqual({row["platform"] for row in selected}, {"kimi"})
        self.assertEqual({row["desired_account_id"] for row in selected}, {"kimi_a01"})

    def test_cell_deepening_tranche_reports_capacity_limited_targets(self):
        rows = build_platform_function_task_rows(platforms=("kimi",), repeats_per_cell=2, round_count=1)
        dict_rows = [row.to_dict() for row in rows]

        _, plan = select_cell_deepening_tranche(
            dict_rows,
            platforms=("kimi",),
            target_per_cell=5,
            max_total=4,
        )

        self.assertGreater(plan.capacity_limited_cell_count, 0)
        self.assertLessEqual(plan.max_available_per_selected_cell, 2)

    def test_completed_task_ids_ignore_empty_failure_captures(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "ok.capture.json").write_text(json.dumps({"task_id": "ok", "answer_text": "有效回答"}), encoding="utf-8")
            (root / "bad.capture.json").write_text(json.dumps({"task_id": "bad", "answer_text": ""}), encoding="utf-8")

            self.assertEqual(completed_task_ids_from_capture_dir(root), ("ok",))

    def test_account_remap_uses_current_usable_pool(self):
        rows = (
            {"task_id": "t1", "platform": "doubao", "desired_account_id": "doubao_a01"},
            {"task_id": "t2", "platform": "doubao", "desired_account_id": "doubao_a02"},
            {"task_id": "t3", "platform": "yuanbao", "desired_account_id": "yuanbao_a01"},
        )

        remapped = remap_desired_accounts(
            rows,
            available_account_ids_by_platform={
                "doubao": ("doubao_a04", "doubao_a05"),
                "yuanbao": ("yuanbao_a02",),
            },
        )

        self.assertEqual([row["desired_account_id"] for row in remapped], ["doubao_a04", "doubao_a05", "yuanbao_a02"])

    def test_valid_capture_index_deduplicates_retry_captures(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            run1 = root / "run1.json"
            run2 = root / "run2.json"
            run1.write_text(json.dumps({"results": [{"task_id": "t1", "platform": "doubao", "status": "manual_intervention_required"}]}), encoding="utf-8")
            run2.write_text(json.dumps({"results": [{"task_id": "t1", "platform": "doubao", "status": "completed"}]}), encoding="utf-8")
            first = root / "captures" / "doubao" / "a04" / "t1.capture.json"
            second = root / "captures" / "doubao" / "a05" / "t1.capture.json"
            first.parent.mkdir(parents=True)
            second.parent.mkdir(parents=True)
            first.write_text(json.dumps({"task_id": "t1", "answer_text": "old"}), encoding="utf-8")
            second.write_text(json.dumps({"task_id": "t1", "answer_text": "new"}), encoding="utf-8")

            index = write_valid_capture_index(
                run_json_paths=(run1, run2),
                capture_dir=root / "captures",
                out_dir=root / "valid",
                manifest_json=root / "manifest.json",
            )

            self.assertEqual(index.completed_task_count, 1)
            self.assertEqual(index.linked_capture_count, 1)
            self.assertEqual(index.duplicate_completed_capture_count, 1)

    def test_phase_one_gate_blocks_until_all_required_platforms_complete(self):
        rows = build_platform_function_task_rows(platforms=("doubao", "kimi"), repeats_per_cell=1, round_count=1)
        main_rows = [row.to_dict() for row in rows if row.turn_index == 1 and row.platform == "kimi"]

        gate = assess_platform_function_phase_one_gate(
            [row.to_dict() for row in rows],
            completed_task_ids=[row["task_id"] for row in main_rows],
            min_samples_per_cell=1,
            required_platforms=("doubao", "kimi"),
        )

        self.assertEqual(gate.status, "blocked_until_phase_one_complete")
        self.assertEqual(gate.missing_by_platform["doubao"], 120)
        self.assertTrue(any("doubao" in reason for reason in gate.blocking_reasons))

    def test_phase_two_plan_uses_enough_quantity_after_gate_passes(self):
        rows = build_platform_function_task_rows(platforms=("deepseek",), repeats_per_cell=1, round_count=1)
        dict_rows = [row.to_dict() for row in rows]
        completed = [row["task_id"] for row in dict_rows if row["turn_index"] == 1]

        plan = build_platform_function_phase_two_plan(
            dict_rows,
            completed_task_ids=completed,
            min_samples_per_cell=1,
            required_platforms=("deepseek",),
        )

        self.assertEqual(plan.status, "ready")
        self.assertEqual(plan.selected_cell_count, 120)
        self.assertGreater(plan.recommended_main_samples, 10000)
        self.assertEqual(plan.selected_by_platform["deepseek"], plan.recommended_main_samples)
        self.assertGreater(plan.selected_by_question_class["risk_negative"], 0)


if __name__ == "__main__":
    unittest.main()
