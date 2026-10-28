"""Convert catalog actions and content scores into execution packages."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable, Mapping, Sequence

from .action_catalog import ACTION_CATALOG, ActionCatalogItem, catalog_by_id, get_action
from .content_methodology import ContentMethodologyResult
from .models import EvidenceBundle


PACKAGE_TYPES = ("technical", "content", "source", "reputation", "retest")
RETEST_MILESTONES = (7, 14, 30, 60, 90)


@dataclass(frozen=True)
class ExecutionTask:
    action_id: str
    action_name: str
    package_type: str
    owner_role: str
    approval_required: bool
    evidence_before: tuple[str, ...]
    evidence_after: tuple[str, ...]
    retest_day: int
    blocked_reason: str | None
    target_metric: str
    failure_type: str
    expected_mechanism: str
    machine_tasks: tuple[str, ...] = ()
    human_required_fields: tuple[str, ...] = ()

    @property
    def blocked(self) -> bool:
        return self.blocked_reason is not None


@dataclass(frozen=True)
class ExecutionPackage:
    package_type: str
    tasks: tuple[ExecutionTask, ...]

    @property
    def blocked_count(self) -> int:
        return sum(1 for task in self.tasks if task.blocked)


@dataclass(frozen=True)
class ExecutionPlan:
    packages: dict[str, ExecutionPackage]

    @property
    def tasks(self) -> tuple[ExecutionTask, ...]:
        ordered: list[ExecutionTask] = []
        for package_type in PACKAGE_TYPES:
            ordered.extend(self.packages[package_type].tasks)
        return tuple(ordered)

    @property
    def blocked_tasks(self) -> tuple[ExecutionTask, ...]:
        return tuple(task for task in self.tasks if task.blocked)

    def package(self, package_type: str) -> ExecutionPackage:
        return self.packages[package_type]


def build_execution_plan(
    actions: Iterable[ActionCatalogItem | str | Mapping[str, Any]] | None = None,
    content_score: ContentMethodologyResult | Mapping[str, Any] | None = None,
    evidence_by_action: Mapping[str, Any] | None = None,
    start_day: int = 0,
    catalog: Sequence[ActionCatalogItem] | None = None,
) -> ExecutionPlan:
    action_items = _coerce_actions(actions, catalog or ACTION_CATALOG)
    content_context = _coerce_content_score(content_score)
    buckets: dict[str, list[ExecutionTask]] = {package_type: [] for package_type in PACKAGE_TYPES}

    for action in action_items:
        task = _build_action_task(action, content_context, evidence_by_action or {}, start_day)
        buckets[action.package_type].append(task)
        buckets["retest"].append(_build_retest_task(task))

    return ExecutionPlan(
        packages={
            package_type: ExecutionPackage(package_type, tuple(tasks))
            for package_type, tasks in buckets.items()
        }
    )


def plan_execution(
    actions: Iterable[ActionCatalogItem | str | Mapping[str, Any]] | None = None,
    content_score: ContentMethodologyResult | Mapping[str, Any] | None = None,
    evidence_by_action: Mapping[str, Any] | None = None,
    start_day: int = 0,
) -> ExecutionPlan:
    return build_execution_plan(actions, content_score, evidence_by_action, start_day)


def plan_for_failure_types(
    failure_types: Iterable[str],
    *,
    content_score: ContentMethodologyResult | Mapping[str, Any] | None = None,
    evidence_by_action: Mapping[str, Any] | None = None,
    start_day: int = 0,
    catalog: Sequence[ActionCatalogItem] | None = None,
) -> ExecutionPlan:
    selected: list[ActionCatalogItem] = []
    for action in catalog or ACTION_CATALOG:
        if any(action.matches_failure_type(failure_type) for failure_type in failure_types):
            selected.append(action)
    return build_execution_plan(selected, content_score, evidence_by_action, start_day)


def _build_action_task(
    action: ActionCatalogItem,
    content_context: ContentMethodologyResult | None,
    evidence_by_action: Mapping[str, Any],
    start_day: int,
) -> ExecutionTask:
    evidence = _lookup_evidence(action, evidence_by_action)
    blocked_reason = None
    if action.evidence_required and not _has_evidence(evidence):
        blocked_reason = f"missing evidence before action: {', '.join(action.evidence_required)}"

    human_fields: tuple[str, ...] = ()
    machine_tasks: tuple[str, ...] = ()
    if action.package_type == "content" and content_context:
        human_fields = content_context.human_required_fields
        machine_tasks = content_context.machine_tasks

    approval_required = _approval_required(action, content_context)
    retest_day = start_day + _nearest_retest_day(action.time_delay)
    evidence_before = _dedupe((*action.evidence_required, *_evidence_labels(evidence), *_content_evidence_labels(content_context)))

    return ExecutionTask(
        action_id=action.action_id,
        action_name=action.name,
        package_type=action.package_type,
        owner_role=action.owner_role,
        approval_required=approval_required,
        evidence_before=evidence_before,
        evidence_after=action.evidence_after_required,
        retest_day=retest_day,
        blocked_reason=blocked_reason,
        target_metric=action.target_metric,
        failure_type=action.failure_type,
        expected_mechanism=action.expected_mechanism,
        machine_tasks=machine_tasks,
        human_required_fields=human_fields,
    )


def _build_retest_task(task: ExecutionTask) -> ExecutionTask:
    return ExecutionTask(
        action_id=f"retest_{task.action_id}",
        action_name=f"Retest {task.action_name}",
        package_type="retest",
        owner_role="GEO analyst",
        approval_required=False,
        evidence_before=(task.action_id, task.target_metric, "baseline_snapshot"),
        evidence_after=("raw_answer_samples", "citation_snapshot", "metric_delta", "attribution_note"),
        retest_day=task.retest_day,
        blocked_reason=task.blocked_reason,
        target_metric=task.target_metric,
        failure_type=task.failure_type,
        expected_mechanism="Verify whether the completed action changed the target metric without making causal claims beyond the evidence.",
    )


def _approval_required(action: ActionCatalogItem, content_context: ContentMethodologyResult | None) -> bool:
    if action.approval_required or action.risk >= 0.4:
        return True
    if action.package_type in {"source", "reputation"}:
        return True
    if action.package_type == "content" and content_context:
        return bool(content_context.human_required_fields) or content_context.review_risk >= 0.35
    return False


def _coerce_actions(
    actions: Iterable[ActionCatalogItem | str | Mapping[str, Any]] | None,
    catalog: Sequence[ActionCatalogItem],
) -> tuple[ActionCatalogItem, ...]:
    if actions is None:
        return tuple(catalog)

    by_id = catalog_by_id(catalog)
    coerced: list[ActionCatalogItem] = []
    for action in actions:
        if isinstance(action, ActionCatalogItem):
            coerced.append(action)
        elif isinstance(action, str):
            coerced.append(get_action(action, catalog))
        elif isinstance(action, Mapping):
            action_id = str(action.get("action_id") or action.get("id") or "")
            if not action_id:
                raise ValueError("action mapping must include action_id")
            coerced.append(by_id[action_id])
        else:
            raise TypeError(f"unsupported action input: {action!r}")
    return tuple(coerced)


def _coerce_content_score(value: ContentMethodologyResult | Mapping[str, Any] | None) -> ContentMethodologyResult | None:
    if value is None or isinstance(value, ContentMethodologyResult):
        return value
    return ContentMethodologyResult(
        citation_readiness=float(value.get("citation_readiness", value.get("citation_readiness_score", 0.0))),
        review_risk=float(value.get("review_risk", 0.0)),
        human_required_fields=tuple(value.get("human_required_fields", ())),
        machine_tasks=tuple(value.get("machine_tasks", ())),
        factor_scores=dict(value.get("factor_scores", {})),
    )


def _lookup_evidence(action: ActionCatalogItem, evidence_by_action: Mapping[str, Any]) -> Any:
    for key in (action.action_id, action.failure_type, action.package_type, "*"):
        if key in evidence_by_action:
            return evidence_by_action[key]
    return None


def _has_evidence(value: Any) -> bool:
    if value is None:
        return False
    if isinstance(value, EvidenceBundle):
        return value.require_for_deterministic_output()
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return bool(value.strip())
    if isinstance(value, Mapping):
        return bool(value)
    if isinstance(value, (list, tuple, set)):
        return bool(value)
    return True


def _evidence_labels(value: Any) -> tuple[str, ...]:
    if value is None:
        return ()
    if isinstance(value, EvidenceBundle):
        return _dedupe((*value.evidence_types, *value.source_ids))
    if isinstance(value, str):
        return (value,) if value.strip() else ()
    if isinstance(value, Mapping):
        return tuple(str(key) for key in value)
    if isinstance(value, (list, tuple, set)):
        return tuple(str(item) for item in value)
    if isinstance(value, bool):
        return ("provided_evidence",) if value else ()
    return (str(value),)


def _content_evidence_labels(content_context: ContentMethodologyResult | None) -> tuple[str, ...]:
    if not content_context:
        return ()
    return (f"citation_readiness={content_context.citation_readiness:.2f}", f"review_risk={content_context.review_risk:.2f}")


def _nearest_retest_day(time_delay: int) -> int:
    for milestone in RETEST_MILESTONES:
        if time_delay <= milestone:
            return milestone
    return RETEST_MILESTONES[-1]


def _dedupe(values: Iterable[Any]) -> tuple[str, ...]:
    result: list[str] = []
    seen: set[str] = set()
    for value in values:
        text = str(value).strip()
        if text and text not in seen:
            result.append(text)
            seen.add(text)
    return tuple(result)
