import unittest

from geo_core.action_weight_engine import action_candidates_for_diagnoses
from geo_core.experiment_memory import ExperimentMemory, classify_attribution
from geo_core.failure_diagnosis import diagnose_failure
from geo_core.models import (
    AttributionLevel,
    BaselineSnapshot,
    EvidenceBundle,
    EvidenceSpan,
    RetestResult,
)


class ExperimentMemoryTest(unittest.TestCase):
    def test_records_baseline_action_retest_and_attribution(self):
        memory = ExperimentMemory()
        action = _sample_action()
        retest_evidence = _retest_evidence()
        evidence = _learning_evidence()

        record = memory.record_experiment(
            experiment_id="experiment_1",
            baseline=BaselineSnapshot(
                metric_id="recommendation_share",
                metric_value=0.2,
                sampling_run_id="sampling_baseline",
                captured_at="2026-05-01T00:00:00Z",
            ),
            actions=(action,),
            retest=RetestResult(
                metric_id="recommendation_share",
                baseline_value=0.2,
                retest_value=0.32,
                evidence=retest_evidence,
            ),
            attribution_level=AttributionLevel.MECHANISM_SUPPORTED,
            evidence=evidence,
        )

        self.assertEqual("recommendation_share", record.baseline.metric_id)
        self.assertEqual((action,), record.actions)
        self.assertEqual(0.12, round(record.lift, 2))
        self.assertEqual(AttributionLevel.MECHANISM_SUPPORTED, record.attribution_level)

    def test_attribution_levels_are_separate(self):
        self.assertEqual(
            AttributionLevel.OBSERVED,
            classify_attribution(
                has_retest=True,
                mechanism_evidence=False,
                holdout_support=False,
                controlled_rollout=False,
            ),
        )
        self.assertEqual(
            AttributionLevel.MECHANISM_SUPPORTED,
            classify_attribution(
                has_retest=True,
                mechanism_evidence=True,
                holdout_support=False,
                controlled_rollout=False,
            ),
        )
        self.assertEqual(
            AttributionLevel.CAUSAL_LIKELY,
            classify_attribution(
                has_retest=True,
                mechanism_evidence=True,
                holdout_support=True,
                controlled_rollout=True,
            ),
        )

    def test_strategy_memory_requires_sampling_and_retest_evidence(self):
        memory = ExperimentMemory()
        partial_evidence = EvidenceBundle(
            evidence_types=["sampling_run"],
            source_ids=["sampling_baseline"],
            spans=[EvidenceSpan("baseline sample", 0, 15)],
            confidence=0.9,
        )
        record = memory.record_experiment(
            experiment_id="experiment_partial",
            baseline=BaselineSnapshot(
                metric_id="recommendation_share",
                metric_value=0.2,
                sampling_run_id="sampling_baseline",
                captured_at="2026-05-01T00:00:00Z",
            ),
            actions=(_sample_action(),),
            retest=RetestResult(
                metric_id="recommendation_share",
                baseline_value=0.2,
                retest_value=0.25,
                evidence=_retest_evidence(),
            ),
            attribution_level=AttributionLevel.OBSERVED,
            evidence=partial_evidence,
        )

        entries = memory.learn_from_experiment(record.experiment_id)

        self.assertEqual([], entries)
        self.assertEqual([], memory.strategy_memory)

    def test_strategy_memory_writes_from_evidenced_experiment(self):
        memory = ExperimentMemory()
        action = _sample_action()
        record = memory.record_experiment(
            experiment_id="experiment_learning",
            baseline=BaselineSnapshot(
                metric_id="recommendation_share",
                metric_value=0.2,
                sampling_run_id="sampling_baseline",
                captured_at="2026-05-01T00:00:00Z",
            ),
            actions=(action,),
            retest=RetestResult(
                metric_id="recommendation_share",
                baseline_value=0.2,
                retest_value=0.35,
                evidence=_retest_evidence(),
            ),
            attribution_level=AttributionLevel.MECHANISM_SUPPORTED,
            evidence=_learning_evidence(),
        )

        entries = memory.learn_from_experiment(record.experiment_id)

        self.assertEqual(1, len(entries))
        self.assertEqual(action.action_id, entries[0].action_id)
        self.assertEqual("recommendation_share", entries[0].target_metric)
        self.assertEqual(0.15, round(entries[0].lift, 2))
        self.assertEqual(AttributionLevel.MECHANISM_SUPPORTED, entries[0].attribution_level)
        self.assertEqual(entries, memory.strategy_memory)


def _sample_action():
    evidence = EvidenceBundle(
        evidence_types=["raw_answer"],
        source_ids=["answer_1"],
        spans=[EvidenceSpan("brand missing", 0, 13)],
        confidence=0.9,
        metadata={"brand_missing": True},
    )
    diagnosis = diagnose_failure(evidence)[0]
    return action_candidates_for_diagnoses([diagnosis])[0]


def _retest_evidence():
    return EvidenceBundle(
        evidence_types=["retest_result"],
        source_ids=["retest_1"],
        spans=[EvidenceSpan("retest sample", 0, 13)],
        confidence=0.9,
    )


def _learning_evidence():
    return EvidenceBundle(
        evidence_types=["sampling_run", "retest_result"],
        source_ids=["sampling_baseline", "retest_1"],
        spans=[EvidenceSpan("baseline and retest samples", 0, 27)],
        confidence=0.9,
    )


if __name__ == "__main__":
    unittest.main()

