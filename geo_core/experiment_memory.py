"""Experiment memory and attribution classification."""

from __future__ import annotations

from dataclasses import dataclass, field

from .models import (
    ActionCandidate,
    AttributionLevel,
    BaselineSnapshot,
    EvidenceBundle,
    Experiment,
    ExperimentRecord,
    RetestResult,
    StrategyMemoryEntry,
)


@dataclass
class ExperimentMemory:
    experiments: dict[str, Experiment] = field(default_factory=dict)
    experiment_records: dict[str, ExperimentRecord] = field(default_factory=dict)
    strategy_memory: list[StrategyMemoryEntry] = field(default_factory=list)

    def add_experiment(self, experiment: Experiment) -> None:
        self.experiments[experiment.experiment_id] = experiment

    def add_retest_result(self, experiment_id: str, result: RetestResult) -> AttributionLevel:
        experiment = self.experiments[experiment_id]
        experiment.retest_results.append(result)
        experiment.attribution_level = classify_attribution(experiment.retest_results)
        return experiment.attribution_level

    def action_effectiveness(self, action_id: str) -> list[float]:
        lifts: list[float] = []
        for experiment in self.experiments.values():
            if action_id in experiment.action_ids:
                lifts.extend(result.lift for result in experiment.retest_results)
        for record in self.experiment_records.values():
            if any(action.action_id == action_id for action in record.actions):
                lifts.append(record.lift)
        return lifts

    def record_experiment(
        self,
        *,
        experiment_id: str,
        baseline: BaselineSnapshot,
        actions: tuple[ActionCandidate, ...],
        retest: RetestResult,
        attribution_level: AttributionLevel,
        evidence: EvidenceBundle,
    ) -> ExperimentRecord:
        if not experiment_id:
            raise ValueError("experiment_id is required")
        if not baseline.sampling_run_id:
            raise ValueError("baseline sampling_run_id is required")
        if not actions:
            raise ValueError("at least one action is required")
        if not retest.evidence or not retest.evidence.require_for_deterministic_output():
            raise ValueError("retest result requires evidence")
        if not evidence.require_for_deterministic_output():
            raise ValueError("experiment requires evidence")

        record = ExperimentRecord(
            experiment_id=experiment_id,
            baseline=baseline,
            actions=actions,
            retest=retest,
            attribution_level=attribution_level,
            evidence=evidence,
        )
        self.experiment_records[experiment_id] = record
        return record

    def learn_from_experiment(self, experiment_id: str) -> list[StrategyMemoryEntry]:
        record = self.experiment_records[experiment_id]
        if not _has_learning_evidence(record.evidence):
            return []
        entries = [_memory_entry(record, action) for action in record.actions]
        self.strategy_memory.extend(entries)
        return entries


def classify_attribution(
    results: list[RetestResult] | None = None,
    *,
    has_retest: bool | None = None,
    mechanism_evidence: bool = False,
    holdout_support: bool = False,
    controlled_rollout: bool = False,
) -> AttributionLevel:
    if has_retest is not None:
        if has_retest and mechanism_evidence and holdout_support and controlled_rollout:
            return AttributionLevel.CAUSAL_LIKELY
        if has_retest and mechanism_evidence:
            return AttributionLevel.MECHANISM_SUPPORTED
        if has_retest:
            return AttributionLevel.OBSERVED
        return AttributionLevel.UNCERTAIN

    results = results or []
    if not results:
        return AttributionLevel.UNCERTAIN
    has_evidence = any(result.evidence and result.evidence.require_for_deterministic_output() for result in results)
    has_holdout = any(abs(result.holdout_delta) > 0 for result in results)
    positive_lift = any(result.lift > 0 for result in results)
    if positive_lift and has_evidence and has_holdout:
        return AttributionLevel.CAUSAL_LIKELY
    if positive_lift and has_evidence:
        return AttributionLevel.MECHANISM_SUPPORTED
    if positive_lift:
        return AttributionLevel.OBSERVED
    return AttributionLevel.UNCERTAIN


def _has_learning_evidence(evidence: EvidenceBundle) -> bool:
    return evidence.has_all("sampling_run", "retest_result")


def _memory_entry(record: ExperimentRecord, action: ActionCandidate) -> StrategyMemoryEntry:
    direction = "improved" if record.lift > 0 else "did not improve"
    return StrategyMemoryEntry(
        memory_id=f"memory_{record.experiment_id}_{action.action_id}",
        experiment_id=record.experiment_id,
        action_id=action.action_id,
        failure_type=action.failure_type,
        target_metric=action.target_metric,
        lift=record.lift,
        attribution_level=record.attribution_level,
        evidence=record.evidence,
        lesson=(
            f"{action.action_type} {direction} {action.target_metric} by {record.lift:.4f} "
            f"with {record.attribution_level.value} attribution."
        ),
    )
