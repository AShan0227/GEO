import sqlite3
import unittest

from geo_core.project_workflow import (
    OfflineAnswerInput,
    create_project,
    ingest_offline_answers,
    project_snapshot,
)
from geo_core.storage import init_db


class ProjectWorkflowTest(unittest.TestCase):
    def setUp(self):
        self.conn = init_db(sqlite3.connect(":memory:"))

    def tearDown(self):
        self.conn.close()

    def test_create_project_persists_brand_and_queries(self):
        project = create_project(
            self.conn,
            brand_name="KK",
            aliases=("KK GEO",),
            queries=("best GEO software", "AI visibility tools"),
            metadata={"owner": "growth"},
        )

        snapshot = project_snapshot(self.conn, project_id=project.project_id)

        self.assertEqual(snapshot["project"]["brand"].name, "KK")
        self.assertEqual(snapshot["project"]["brand"].aliases, ("KK GEO",))
        self.assertEqual(len(snapshot["queries"]), 2)
        self.assertEqual(snapshot["project"]["metadata"]["owner"], "growth")

    def test_ingest_offline_answers_computes_metrics_and_persists_evidence(self):
        project = create_project(
            self.conn,
            brand_name="KK",
            aliases=("KK GEO",),
            queries=("best GEO software",),
        )

        result = ingest_offline_answers(
            self.conn,
            project_id=project.project_id,
            competitors=("Profound",),
            brand_domains={"kk.example"},
            answers=(
                OfflineAnswerInput(
                    query_text="best GEO software",
                    provider_name="chatgpt",
                    answer_text=(
                        "1. Profound: enterprise option\n"
                        "2. KK GEO: recommended for offline evidence https://kk.example/facts"
                    ),
                    sampling_mode="api",
                    region="US",
                    account_state="anonymous",
                    sampled_at="2026-05-13T00:00:00+00:00",
                ),
                OfflineAnswerInput(
                    query_text="best GEO software",
                    provider_name="chatgpt",
                    answer_text="1. Profound: enterprise option",
                    sampling_mode="api",
                    region="US",
                    account_state="anonymous",
                    sampled_at="2026-05-13T00:01:00+00:00",
                ),
            ),
        )
        snapshot = project_snapshot(self.conn, project_id=project.project_id)
        metrics = {(m.metric_id, m.sampling_mode): m.value for m in result.metrics}

        self.assertEqual(len(result.run_ids), 2)
        self.assertEqual(len(snapshot["raw_answers"]), 2)
        self.assertTrue(result.ranking_ids)
        self.assertTrue(result.citation_ids)
        self.assertEqual(metrics[("recommendation_share", "api")], 0.5)
        self.assertEqual(metrics[("absolute_rank", "api")]["average_rank"], 2.0)
        self.assertTrue(snapshot["metrics"])
        self.assertTrue(snapshot["claims"])
        self.assertTrue(snapshot["claim_source_matches"])
        self.assertTrue(snapshot["diagnoses"])
        self.assertTrue(snapshot["actions"])
        self.assertEqual(snapshot["diagnoses"][0].evidence.evidence_id, result.evidence_id)

    def test_workflow_keeps_sampling_modes_separate(self):
        project = create_project(self.conn, brand_name="KK")

        result = ingest_offline_answers(
            self.conn,
            project_id=project.project_id,
            answers=(
                OfflineAnswerInput(
                    query_text="best GEO software",
                    provider_name="chatgpt",
                    answer_text="1. KK: recommended",
                    sampling_mode="api",
                ),
                OfflineAnswerInput(
                    query_text="best GEO software",
                    provider_name="chatgpt",
                    answer_text="1. KK: recommended again",
                    sampling_mode="api",
                ),
                OfflineAnswerInput(
                    query_text="best GEO software",
                    provider_name="chatgpt",
                    answer_text="1. Competitor\n2. KK",
                    sampling_mode="search",
                ),
                OfflineAnswerInput(
                    query_text="best GEO software",
                    provider_name="chatgpt",
                    answer_text="1. Competitor\n2. KK",
                    sampling_mode="search",
                ),
            ),
        )

        metric_modes = sorted({metric.sampling_mode for metric in result.metrics})

        self.assertEqual(metric_modes, ["api", "search"])
        self.assertEqual(len(result.metric_rows), 6)

    def test_ingest_rolls_back_on_midstream_error(self):
        project = create_project(self.conn, brand_name="KK")

        with self.assertRaises(TypeError):
            ingest_offline_answers(
                self.conn,
                project_id=project.project_id,
                answers=(
                    OfflineAnswerInput(
                        query_text="best GEO software",
                        provider_name="chatgpt",
                        answer_text="1. KK: recommended",
                        sampling_mode="api",
                    ),
                    OfflineAnswerInput(
                        query_text="best GEO software",
                        provider_name="chatgpt",
                        answer_text="1. KK: recommended",
                        sampling_mode="api",
                        metadata={"not_json": object()},
                    ),
                ),
            )

        snapshot = project_snapshot(self.conn, project_id=project.project_id)
        self.assertEqual(snapshot["sampling_runs"], [])
        self.assertEqual(snapshot["raw_answers"], [])
        self.assertEqual(snapshot["metrics"], [])


if __name__ == "__main__":
    unittest.main()
