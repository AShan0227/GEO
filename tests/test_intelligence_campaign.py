import json
import sys
import tempfile
import unittest
from pathlib import Path

from geo_core.intelligence_campaign import (
    build_campaign_plan,
    render_campaign_plan_markdown,
    run_campaign_round,
    write_campaign_plan,
    write_campaign_round,
)


class IntelligenceCampaignTest(unittest.TestCase):
    def test_builds_100_by_100_campaign_with_three_turns(self):
        plan = build_campaign_plan(
            project_id="p1",
            brand="火火兔 / Alilo",
            round_count=100,
            conversations_per_round=100,
            platforms=("doubao", "yuanbao"),
        )

        self.assertEqual(plan.schema_version, "hedgehog.intelligence_campaign_plan.v1")
        self.assertEqual(plan.total_conversations, 10000)
        self.assertEqual(plan.total_turns, 30000)
        self.assertEqual(plan.tasks[0].round_index, 1)
        self.assertEqual(plan.tasks[-1].round_index, 100)
        self.assertEqual(len(plan.tasks[0].turn_prompts), 3)
        self.assertIn("不能冒充目标 AI 入口排序样本", render_campaign_plan_markdown(plan))

    def test_round_review_keeps_proxy_evidence_out_of_platform_weights(self):
        command = [
            sys.executable,
            "-c",
            "print('代理采集答案。来源 https://example.com/source')",
        ]
        run = run_campaign_round(
            project_id="p1",
            brand="火火兔 / Alilo",
            round_index=1,
            conversations_per_round=5,
            platforms=("doubao",),
            execute_limit=2,
            gpt_cli_command=command,
        )

        self.assertEqual(run.schema_version, "hedgehog.intelligence_campaign_round.v1")
        self.assertEqual(run.review.task_count, 5)
        self.assertEqual(run.review.executed_count, 2)
        self.assertEqual(run.review.proxy_count, 2)
        self.assertEqual(run.review.target_ai_ui_count, 0)
        self.assertEqual(run.review.pending_count, 3)
        self.assertFalse(run.observations[0].can_use_for_platform_weight)
        self.assertIn("no_target_ai_ui_samples", run.review.issue_counts)

    def test_writers_emit_json_markdown_and_csv(self):
        plan = build_campaign_plan(round_count=2, conversations_per_round=3, platforms=("doubao",))
        run = run_campaign_round(round_index=1, conversations_per_round=3, platforms=("doubao",), execute_limit=0)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_campaign_plan(
                plan,
                json_out=root / "plan.json",
                markdown_out=root / "plan.md",
                csv_out=root / "plan.csv",
            )
            write_campaign_round(
                run,
                json_out=root / "round.json",
                markdown_out=root / "round.md",
                csv_out=root / "round.csv",
            )

            self.assertEqual(json.loads((root / "plan.json").read_text(encoding="utf-8"))["total_conversations"], 6)
            self.assertEqual(json.loads((root / "round.json").read_text(encoding="utf-8"))["summary"]["task_count"], 3)
            self.assertIn("task_id", (root / "plan.csv").read_text(encoding="utf-8").splitlines()[0])
            self.assertIn("待执行", (root / "round.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
