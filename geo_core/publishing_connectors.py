"""Publishing connector interfaces for owned-site and third-party handoff."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Callable, Mapping, Sequence

from .models import new_id, utc_now_iso


PublisherCallable = Callable[[Mapping[str, Any]], Mapping[str, Any]]


@dataclass(frozen=True)
class PublishRequest:
    asset_path: str
    title: str
    content: str
    target_channel: str
    requires_approval: bool = True
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class PublishResult:
    request_id: str
    status: str
    target_channel: str
    published_url: str = ""
    approval_required: bool = True
    human_intervention_reason: str = ""
    evidence_refs: tuple[str, ...] = ()
    created_at: str = field(default_factory=utc_now_iso)

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["evidence_refs"] = list(self.evidence_refs)
        return payload


class PublishingConnector:
    connector_id = "unknown"

    def publish(self, request: PublishRequest) -> PublishResult:
        raise NotImplementedError


class HandoffPublishingConnector(PublishingConnector):
    """Safe default: create a handoff task, not an external visible post."""

    connector_id = "handoff"

    def publish(self, request: PublishRequest) -> PublishResult:
        return PublishResult(
            request_id=new_id("publish"),
            status="approval_required" if request.requires_approval else "ready_for_operator",
            target_channel=request.target_channel,
            approval_required=request.requires_approval,
            human_intervention_reason=(
                "customer_visible_or_third_party_publication_requires_human_review"
                if request.requires_approval
                else "operator_publish_needed"
            ),
            evidence_refs=(request.asset_path,),
        )


class FileSystemCMSConnector(PublishingConnector):
    """Local filesystem CMS adapter used for staging owned-site assets."""

    connector_id = "filesystem_cms"

    def __init__(self, publisher: PublisherCallable | None = None) -> None:
        self.publisher = publisher

    def publish(self, request: PublishRequest) -> PublishResult:
        if request.requires_approval:
            return HandoffPublishingConnector().publish(request)
        if self.publisher is None:
            return PublishResult(
                request_id=new_id("publish"),
                status="blocked_missing_publisher",
                target_channel=request.target_channel,
                approval_required=False,
                human_intervention_reason="filesystem publisher is not configured",
                evidence_refs=(request.asset_path,),
            )
        payload = self.publisher(asdict(request))
        return PublishResult(
            request_id=str(payload.get("request_id") or new_id("publish")),
            status=str(payload.get("status") or "published"),
            target_channel=request.target_channel,
            published_url=str(payload.get("published_url") or ""),
            approval_required=False,
            evidence_refs=tuple(str(item) for item in payload.get("evidence_refs", (request.asset_path,))),
        )


def route_publish_requests(
    requests: Sequence[PublishRequest],
    *,
    connectors: Mapping[str, PublishingConnector] | None = None,
) -> tuple[PublishResult, ...]:
    connectors = connectors or {}
    default = HandoffPublishingConnector()
    results: list[PublishResult] = []
    for request in requests:
        connector = connectors.get(request.target_channel, default)
        results.append(connector.publish(request))
    return tuple(results)
