import sqlite3
import tempfile
import unittest
from pathlib import Path

from geo_core.action_weight_engine import action_candidates_for_diagnoses
from geo_core.experiment_memory import ExperimentMemory
from geo_core.failure_diagnosis import diagnose_failure
from geo_core.models import (
    AttributionLevel,
    BaselineSnapshot,
    Brand,
    Citation,
    Claim,
    ClaimSourceMatch,
    EvidenceBundle,
    EvidenceSpan,
    RetestResult,
    SourceSnapshot,
)
from geo_core.ranking_lab import create_sampling_run, parse_ranking_items
from geo_core.storage import (
    init_db,
    load_actions,
    load_brand,
    load_claim_source_matches,
    load_claims,
    load_citations,
    load_diagnoses,
    load_experiment_rows,
    load_rankings,
    load_raw_answers,
    load_sampling_runs,
    load_source_snapshots,
    save_action_candidate,
    save_brand,
    save_claim,
    save_claim_source_match,
    save_citation,
    save_diagnosis,
    save_experiment_record,
    save_ranking_item,
    save_raw_answer,
    save_sampling_run,
    save_source_snapshot,
)


class StorageTest(unittest.TestCase):
    def setUp(self):
        self.conn = init_db(sqlite3.connect(":memory:"))

    def tearDown(self):
        self.conn.close()

    def test_schema_contains_required_product_tables(self):
        tables = {
            row["name"]
            for row in self.conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            )
        }

        self.assertTrue(
            {
                "brands",
                "queries",
                "sampling_runs",
                "raw_answers",
                "rankings",
                "citations",
                "source_snapshots",
                "claims",
                "claim_source_matches",
                "diagnoses",
                "actions",
                "experiments",
            }.issubset(tables)
        )

    def test_brand_sampling_answer_ranking_and_citation_round_trip(self):
        brand = Brand(name="KK", aliases=("KK GEO",))
        save_brand(self.conn, brand)
        run, answers = create_sampling_run(
            query_text="best GEO product",
            provider_name="chatgpt",
            raw_texts=["1. KK GEO: recommended for AI search evidence https://kk.example/facts"],
            sampling_mode="api",
            region="US",
            account_state="anonymous",
            sampled_at="2026-05-13T00:00:00+00:00",
        )

        save_sampling_run(self.conn, run)
        save_raw_answer(self.conn, answers[0])
        item = parse_ranking_items(answers[0], brand)[0]
        save_ranking_item(self.conn, item, answer_id=answers[0].answer_id, run_id=run.run_id)
        citation = Citation(
            url="https://kk.example/facts",
            title="KK facts",
            evidence=EvidenceSpan("https://kk.example/facts", 42, 66),
            source_owner="brand",
        )
        save_citation(self.conn, citation, answer_id=answers[0].answer_id, run_id=run.run_id)

        self.assertEqual(load_brand(self.conn, brand.brand_id).aliases, ("KK GEO",))
        self.assertEqual(load_sampling_runs(self.conn)[0].query.text, "best GEO product")
        self.assertEqual(load_raw_answers(self.conn, run.run_id)[0].text, answers[0].text)
        self.assertEqual(load_rankings(self.conn, answer_id=answers[0].answer_id)[0].entity_name, "KK")
        self.assertEqual(load_citations(self.conn, answer_id=answers[0].answer_id)[0].source_owner, "brand")

    def test_claim_source_audit_chain_round_trip(self):
        source = SourceSnapshot(
            source_id="source_1",
            url="https://kk.example/facts",
            title="KK facts",
            text="KK is recommended for AI-readable brand facts.",
            source_kind="official_site",
            owner="brand",
        )
        claim = Claim(
            claim_id="claim_1",
            text="KK is recommended for AI-readable brand facts.",
            evidence=EvidenceSpan("KK is recommended for AI-readable brand facts.", 0, 47),
        )
        match = ClaimSourceMatch(
            claim_id=claim.claim_id,
            source_id=source.source_id,
            confidence=0.8,
            inferred=False,
            overlap_terms=["kk", "recommended", "facts"],
            evidence=claim.evidence,
            attribution_level="observed",
            certainty="certain",
        )

        save_source_snapshot(self.conn, source)
        save_claim(self.conn, claim)
        save_claim_source_match(self.conn, match)

        loaded_source = load_source_snapshots(self.conn)[0]
        loaded_claim = load_claims(self.conn)[0]
        loaded_match = load_claim_source_matches(self.conn, claim_id="claim_1")[0]

        self.assertEqual(loaded_source.owner, "brand")
        self.assertEqual(loaded_claim.text, claim.text)
        self.assertEqual(loaded_match.source_id, source.source_id)
        self.assertFalse(loaded_match.inferred)
        self.assertEqual(loaded_match.overlap_terms, ["kk", "recommended", "facts"])

    def test_diagnosis_action_and_experiment_round_trip(self):
        evidence = EvidenceBundle(
            evidence_types=["raw_answer"],
            source_ids=["answer_1"],
            spans=[EvidenceSpan("brand missing", 0, 13)],
            confidence=0.9,
            metadata={"brand_missing": True},
        )
        diagnosis = diagnose_failure(evidence)[0]
        action = action_candidates_for_diagnoses([diagnosis])[0]
        memory = ExperimentMemory()
        record = memory.record_experiment(
            experiment_id="experiment_1",
            baseline=BaselineSnapshot(
                metric_id="recommendation_share",
                metric_value=0.1,
                sampling_run_id="run_baseline",
                captured_at="2026-05-01T00:00:00+00:00",
            ),
            actions=(action,),
            retest=RetestResult(
                metric_id="recommendation_share",
                baseline_value=0.1,
                retest_value=0.25,
                evidence=EvidenceBundle(
                    evidence_types=["retest_result"],
                    source_ids=["run_retest"],
                    spans=[EvidenceSpan("retest", 0, 6)],
                    confidence=0.9,
                ),
            ),
            attribution_level=AttributionLevel.MECHANISM_SUPPORTED,
            evidence=EvidenceBundle(
                evidence_types=["sampling_run", "retest_result"],
                source_ids=["run_baseline", "run_retest"],
                spans=[EvidenceSpan("baseline retest", 0, 15)],
                confidence=0.9,
            ),
        )

        save_diagnosis(self.conn, diagnosis)
        save_action_candidate(self.conn, action)
        save_experiment_record(self.conn, record)

        self.assertEqual(load_diagnoses(self.conn)[0].failure_type, "low_ai_recommendation_visibility")
        self.assertEqual(load_actions(self.conn)[0].target_metric, "recommendation_share")
        experiment = load_experiment_rows(self.conn)[0]
        self.assertEqual(experiment["experiment_id"], "experiment_1")
        self.assertEqual(experiment["action_ids"], [action.action_id])
        self.assertEqual(experiment["attribution_level"], "mechanism_supported")

    def test_legacy_sampling_runs_table_is_archived_before_core_schema(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "legacy.sqlite3"
            legacy = sqlite3.connect(db_path)
            legacy.execute("create table sampling_runs(run_id text primary key, created_at text, payload text)")
            legacy.execute("insert into sampling_runs values('old_run', '2026-05-13', '{}')")
            legacy.commit()
            legacy.close()

            conn = init_db(db_path)
            try:
                tables = {
                    row["name"]
                    for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
                }
                columns = {row["name"] for row in conn.execute("PRAGMA table_info(sampling_runs)")}

                self.assertIn("legacy_sampling_runs", tables)
                self.assertIn("project_id", columns)
            finally:
                conn.close()


if __name__ == "__main__":
    unittest.main()
