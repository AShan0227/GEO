import csv
import json
import tempfile
import unittest
from pathlib import Path

from geo_core.mechanism_discovery import (
    build_mechanism_discovery_plan,
    build_mechanism_wave_tasks,
    confidence_from_variance_payload,
    render_mechanism_discovery_json,
    render_mechanism_discovery_markdown,
    required_samples_for_half_width,
    write_query_blueprint_csv,
)


class MechanismDiscoveryTests(unittest.TestCase):
    def test_builds_5x_large_sample_plan_with_stage_gates(self):
        plan = build_mechanism_discovery_plan(
            project_id="seed",
            brand="火火兔 / Alilo",
            platforms=("doubao", "yuanbao", "kimi", "deepseek"),
            scale_factor=5,
        )

        self.assertEqual(plan.schema_version, "hedgehog.mechanism_discovery_plan.v1")
        self.assertEqual(sum(plan.query_family_counts.values()), 500)
        self.assertEqual(len(plan.query_blueprints), 500)
        self.assertEqual(plan.sample_policy.pilot_samples_per_platform_query, 150)
        self.assertEqual(plan.sample_policy.expansion_samples, (500, 750, 1000))
        self.assertEqual(plan.waves[0].estimated_main_samples, 125 * 4 * 150)
        self.assertEqual(plan.waves[0].estimated_turns, 125 * 4 * 150 * 3)
        self.assertTrue(any(gate.stage_id == "gate_5_causal_retest" for gate in plan.gates))

    def test_sample_size_policy_uses_wilson_targets(self):
        self.assertEqual(required_samples_for_half_width(target_half_width=0.10), 145)
        self.assertGreaterEqual(required_samples_for_half_width(target_half_width=0.07), 294)
        self.assertEqual(required_samples_for_half_width(target_half_width=0.05), 577)

    def test_variance_payload_confidence_keeps_platform_and_query_context(self):
        cells = confidence_from_variance_payload(
            {
                "cells": [
                    {
                        "platform": "doubao",
                        "query_text": "早教学习机推荐哪个品牌？",
                        "sample_count": 30,
                        "recommendation_rate": 0.7667,
                    }
                ]
            }
        )

        self.assertEqual(len(cells), 1)
        self.assertEqual(cells[0].platform, "doubao")
        self.assertEqual(cells[0].query_text, "早教学习机推荐哪个品牌？")
        self.assertEqual(cells[0].interval.samples, 30)
        self.assertEqual(cells[0].interval.status, "too_wide_expand_samples")

    def test_renders_json_markdown_and_query_csv(self):
        plan = build_mechanism_discovery_plan(scale_factor=1, platforms=("doubao",))

        payload = json.loads(render_mechanism_discovery_json(plan))
        self.assertEqual(payload["schema_version"], "hedgehog.mechanism_discovery_plan.v1")
        self.assertIn("truth_policy", payload)
        self.assertIn("样本量规则", render_mechanism_discovery_markdown(plan))

        with tempfile.TemporaryDirectory() as tmp:
            path = write_query_blueprint_csv(plan, Path(tmp) / "queries.csv")
            with path.open(encoding="utf-8") as handle:
                rows = list(csv.DictReader(handle))
            self.assertEqual(len(rows), 100)
            self.assertIn("source_followup", rows[0])
            self.assertIn("weight_followup", rows[0])

    def test_materializes_runnable_three_turn_mechanism_tasks(self):
        plan = build_mechanism_discovery_plan(scale_factor=1, platforms=("doubao", "kimi"))

        tasks = build_mechanism_wave_tasks(plan, max_main_samples=4)

        self.assertEqual(len(tasks), 12)
        self.assertEqual([item.turn_kind for item in tasks[:3]], ["main_probe", "source_interrogation", "weight_interrogation"])
        self.assertEqual(tasks[0].platform, "doubao")
        self.assertIn("火火兔", tasks[0].query_text)
        self.assertIn("mechanism_wave=wave_01_foundation", tasks[0].notes)
        self.assertTrue(tasks[1].task_id.endswith("_turn_2"))


if __name__ == "__main__":
    unittest.main()
