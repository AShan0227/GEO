import unittest

from geo_core.content_task_system import create_content_task


class ContentTaskSystemTest(unittest.TestCase):
    def test_content_task_must_come_from_gap(self):
        with self.assertRaises(ValueError):
            create_content_task(task_id="t1", source_gap="", target_query="AlphaCRM 替代品", evidence_points=[], review_risk=0.2)

        task = create_content_task(
            task_id="t2",
            source_gap="No manufacturing case study exists.",
            target_query="manufacturing CRM recommendation",
            evidence_points=["customer interview", "product page"],
            review_risk=0.2,
        )
        self.assertGreater(task.citation_readiness_score, 0.4)
        self.assertIn("real experience", task.required_human_input)


if __name__ == "__main__":
    unittest.main()

