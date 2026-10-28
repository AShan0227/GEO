"""Evidence-backed content task generation."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class ContentTask:
    task_id: str
    title: str
    source_gap: str
    target_query: str
    required_human_input: list[str]
    citation_readiness_score: float
    review_risk: float


def create_content_task(
    *,
    task_id: str,
    source_gap: str,
    target_query: str,
    evidence_points: list[str],
    review_risk: float,
) -> ContentTask:
    if not source_gap:
        raise ValueError("content task must come from an evidence-backed source gap")
    readiness = min(1.0, 0.2 + len(evidence_points) * 0.15 + max(0.0, 0.3 - review_risk * 0.3))
    return ContentTask(
        task_id=task_id,
        title=f"Fill citation gap for: {target_query}",
        source_gap=source_gap,
        target_query=target_query,
        required_human_input=["real experience", "case proof", "fact review"],
        citation_readiness_score=readiness,
        review_risk=max(0.0, min(1.0, review_risk)),
    )

