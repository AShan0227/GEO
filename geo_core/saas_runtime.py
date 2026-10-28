"""Local SaaS runtime coordinator for tasks, scheduled retests, captures, and audits."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field, replace
from typing import Any, Literal, Mapping, Sequence

from .models import new_id, utc_now_iso


ContentExperimentJobStatus = Literal["planned", "approved", "published", "visible", "retesting", "attributed", "learned"]

CONTENT_EXPERIMENT_JOB_FLOW: dict[ContentExperimentJobStatus, tuple[ContentExperimentJobStatus, ...]] = {
    "planned": ("approved",),
    "approved": ("published",),
    "published": ("visible",),
    "visible": ("retesting",),
    "retesting": ("attributed",),
    "attributed": ("learned",),
    "learned": (),
}


@dataclass(frozen=True)
class RuntimeTask:
    task_id: str
    workspace_id: str
    project_id: str
    task_type: str
    status: str = "queued"
    priority: int = 100
    run_after: str = ""
    payload: dict[str, Any] = field(default_factory=dict)
    created_at: str = field(default_factory=utc_now_iso)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class RuntimeSchedule:
    schedule_id: str
    workspace_id: str
    project_id: str
    cadence: str
    next_run_at: str
    task_template: dict[str, Any]
    status: str = "active"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class ContentExperimentJob:
    job_id: str
    workspace_id: str
    project_id: str
    action_id: str
    brand: str
    hypothesis: str
    query_family: str
    platform_target: str
    content_type: str
    channel: str
    variables_under_test: tuple[str, ...]
    status: ContentExperimentJobStatus = "planned"
    priority: int = 100
    publish_url: str = ""
    visibility_evidence: dict[str, Any] = field(default_factory=dict)
    baseline_metrics: dict[str, Any] = field(default_factory=dict)
    retest_metrics: dict[str, Any] = field(default_factory=dict)
    attribution_level: str = "uncertain"
    learning: str = ""
    payload: dict[str, Any] = field(default_factory=dict)
    created_at: str = field(default_factory=utc_now_iso)
    updated_at: str = field(default_factory=utc_now_iso)

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["variables_under_test"] = list(self.variables_under_test)
        payload["allowed_next_statuses"] = list(CONTENT_EXPERIMENT_JOB_FLOW[self.status])
        return payload


@dataclass(frozen=True)
class RuntimeState:
    schema_version: str
    workspace_id: str
    project_id: str
    tasks: tuple[RuntimeTask, ...]
    schedules: tuple[RuntimeSchedule, ...]
    capture_refs: tuple[dict[str, Any], ...]
    audit_events: tuple[dict[str, Any], ...]
    content_experiment_jobs: tuple[ContentExperimentJob, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "workspace_id": self.workspace_id,
            "project_id": self.project_id,
            "tasks": [item.to_dict() for item in self.tasks],
            "schedules": [item.to_dict() for item in self.schedules],
            "capture_refs": [dict(item) for item in self.capture_refs],
            "audit_events": [dict(item) for item in self.audit_events],
            "content_experiment_jobs": [item.to_dict() for item in self.content_experiment_jobs],
        }


def build_project_runtime_state(
    *,
    workspace_id: str,
    project_id: str,
    action_ids: Sequence[str] = (),
    content_experiment_actions: Sequence[Any] = (),
    retest_days: Sequence[int] = (7, 14, 30),
    capture_refs: Sequence[Mapping[str, Any]] = (),
) -> RuntimeState:
    tasks = [
        RuntimeTask(
            task_id=new_id("task"),
            workspace_id=workspace_id,
            project_id=project_id,
            task_type="execute_action",
            priority=index + 1,
            payload={"action_id": action_id},
        )
        for index, action_id in enumerate(action_ids)
    ]
    experiment_jobs = build_content_experiment_jobs(
        workspace_id=workspace_id,
        project_id=project_id,
        actions=content_experiment_actions,
    )
    tasks.extend(
        RuntimeTask(
            task_id=new_id("task"),
            workspace_id=workspace_id,
            project_id=project_id,
            task_type="execute_content_experiment",
            priority=job.priority,
            payload={
                "job_id": job.job_id,
                "action_id": job.action_id,
                "status_flow": list(CONTENT_EXPERIMENT_JOB_FLOW),
                "content_experiment_job": job.to_dict(),
            },
        )
        for job in experiment_jobs
    )
    schedules = [
        RuntimeSchedule(
            schedule_id=new_id("schedule"),
            workspace_id=workspace_id,
            project_id=project_id,
            cadence=f"day_{day}",
            next_run_at=f"Day {day}",
            task_template={"task_type": "retest_ai_entries", "day": day},
        )
        for day in retest_days
    ]
    schedules.extend(
        RuntimeSchedule(
            schedule_id=new_id("schedule"),
            workspace_id=workspace_id,
            project_id=project_id,
            cadence=f"content_experiment_day_{day}",
            next_run_at=f"Day {day:02d}",
            task_template={
                "task_type": "retest_content_experiment",
                "day": day,
                "job_ids": [job.job_id for job in experiment_jobs],
                "evidence_required": [
                    "same_platform_same_query_retest",
                    "visibility_evidence",
                    "citation_or_narrative_match",
                    "attribution_level",
                ],
            },
        )
        for day in retest_days
        if experiment_jobs
    )
    audit_events = (
        {
            "event_id": new_id("audit"),
            "workspace_id": workspace_id,
            "project_id": project_id,
            "event_type": "runtime_state_created",
            "created_at": utc_now_iso(),
            "summary": "Local runtime state prepared; production workers/storage/KMS can replace these records without changing product logic.",
            "content_experiment_job_count": len(experiment_jobs),
        },
    )
    return RuntimeState(
        schema_version="hedgehog.saas_runtime.v1",
        workspace_id=workspace_id,
        project_id=project_id,
        tasks=tuple(tasks),
        schedules=tuple(schedules),
        capture_refs=tuple(dict(item) for item in capture_refs),
        audit_events=audit_events,
        content_experiment_jobs=experiment_jobs,
    )


def build_content_experiment_jobs(
    *,
    workspace_id: str,
    project_id: str,
    actions: Sequence[Any],
) -> tuple[ContentExperimentJob, ...]:
    jobs: list[ContentExperimentJob] = []
    for index, action in enumerate(actions, start=1):
        payload = _action_to_mapping(action)
        action_id = str(payload.get("action_id") or new_id("content_action"))
        jobs.append(
            ContentExperimentJob(
                job_id=str(payload.get("job_id") or new_id("content_exp_job")),
                workspace_id=workspace_id,
                project_id=project_id,
                action_id=action_id,
                brand=str(payload.get("brand") or ""),
                hypothesis=str(payload.get("hypothesis") or ""),
                query_family=str(payload.get("query_family") or "general"),
                platform_target=str(payload.get("platform_target") or "domestic_ai_entries"),
                content_type=str(payload.get("content_type") or "content_asset"),
                channel=str(payload.get("channel") or "prepared_package"),
                variables_under_test=_tuple_of_strings(payload.get("variables_under_test") or ()),
                priority=index,
                publish_url=str(payload.get("publish_url") or ""),
                baseline_metrics=dict(payload.get("baseline_metrics") or {}),
                retest_metrics=dict(payload.get("retest_metrics") or {}),
                attribution_level=str(payload.get("attribution_level") or "uncertain"),
                learning=str(payload.get("learning") or ""),
                payload={
                    "content_experiment_action": payload,
                    "north_star": ["ai_recommendation_share_lift", "absolute_ai_rank_lift"],
                    "guardrails": [
                        "no_content_volume_north_star",
                        "no_causal_claim_without_retest",
                        "human_approval_for_sensitive_claims",
                    ],
                },
            )
        )
    return tuple(jobs)


def advance_content_experiment_job(
    job: ContentExperimentJob,
    *,
    next_status: ContentExperimentJobStatus,
    evidence: Mapping[str, Any] | None = None,
) -> ContentExperimentJob:
    allowed = CONTENT_EXPERIMENT_JOB_FLOW[job.status]
    if next_status not in allowed:
        raise ValueError(f"invalid content experiment transition: {job.status} -> {next_status}")
    evidence_payload = dict(evidence or {})
    updates: dict[str, Any] = {"status": next_status, "updated_at": utc_now_iso()}
    if next_status == "published":
        updates["publish_url"] = str(evidence_payload.get("publish_url") or job.publish_url)
    if next_status == "visible":
        updates["visibility_evidence"] = {**dict(job.visibility_evidence), **evidence_payload}
    if next_status == "retesting":
        updates["retest_metrics"] = {**dict(job.retest_metrics), **dict(evidence_payload.get("retest_metrics") or {})}
    if next_status == "attributed":
        updates["attribution_level"] = str(evidence_payload.get("attribution_level") or job.attribution_level)
    if next_status == "learned":
        updates["learning"] = str(evidence_payload.get("learning") or job.learning)
    return replace(job, **updates)


def _action_to_mapping(action: Any) -> dict[str, Any]:
    if hasattr(action, "to_dict"):
        return dict(action.to_dict())
    if isinstance(action, Mapping):
        return dict(action)
    if hasattr(action, "__dict__"):
        return dict(action.__dict__)
    raise TypeError("content experiment action must be a mapping or expose to_dict()")


def _tuple_of_strings(value: Any) -> tuple[str, ...]:
    if isinstance(value, str):
        return tuple(item for item in value.split(";") if item)
    if isinstance(value, Sequence):
        return tuple(str(item) for item in value)
    return ()
