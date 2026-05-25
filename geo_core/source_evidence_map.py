"""Source evidence mapping without overclaiming causality."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Mapping, Sequence
from urllib.parse import urlparse

from .models import Citation, ClaimSourceMatch


@dataclass
class SourceEvidenceMap:
    owned_sources: list[str] = field(default_factory=list)
    third_party_sources: list[str] = field(default_factory=list)
    competitor_sources: list[str] = field(default_factory=list)
    claim_support_count: int = 0
    causal_claim_allowed: bool = False


@dataclass(frozen=True)
class SourceGraphNode:
    url: str
    domain: str
    owner: str
    platform: str
    tier: str
    mention_count: int
    explicit_citation_count: int
    claim_support_count: int
    freshness: str = "unknown"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class PlatformSourceGraph:
    platform: str
    node_count: int
    owner_share: dict[str, float]
    source_tier_share: dict[str, float]
    competitor_source_delta: float
    owned_source_gap: bool
    nodes: tuple[SourceGraphNode, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "platform": self.platform,
            "node_count": self.node_count,
            "owner_share": dict(self.owner_share),
            "source_tier_share": dict(self.source_tier_share),
            "competitor_source_delta": self.competitor_source_delta,
            "owned_source_gap": self.owned_source_gap,
            "nodes": [item.to_dict() for item in self.nodes],
        }


def build_source_evidence_map(
    citations: list[Citation],
    matches: list[ClaimSourceMatch],
    *,
    owned_domains: list[str],
    competitor_domains: list[str] | None = None,
) -> SourceEvidenceMap:
    competitor_domains = competitor_domains or []
    result = SourceEvidenceMap(claim_support_count=sum(1 for match in matches if match.confidence >= 0.4))
    for citation in citations:
        if not citation.url:
            continue
        domain = urlparse(citation.url).netloc.lower()
        if any(domain.endswith(owned.lower()) for owned in owned_domains):
            result.owned_sources.append(citation.url)
        elif any(domain.endswith(comp.lower()) for comp in competitor_domains):
            result.competitor_sources.append(citation.url)
        else:
            result.third_party_sources.append(citation.url)
    return result


def build_platform_source_graph(
    observations: Sequence[Mapping[str, Any]],
    *,
    platform: str,
    owned_domains: Sequence[str],
    competitor_domains: Sequence[str] = (),
) -> PlatformSourceGraph:
    """Build a platform-level source graph for target and competitor signals.

    Each observation can be a citation, source snapshot, or capture-derived URL
    record. The graph intentionally reports source share and gaps, not causal
    lift.
    """

    buckets: dict[str, dict[str, Any]] = {}
    for observation in observations:
        url = str(observation.get("url") or observation.get("source_url") or "")
        if not url:
            continue
        domain = _domain(url)
        item = buckets.setdefault(
            url,
            {
                "url": url,
                "domain": domain,
                "owner": _owner(domain, owned_domains, competitor_domains),
                "platform": platform,
                "tier": str(observation.get("tier") or _tier_for_domain(domain)),
                "mention_count": 0,
                "explicit_citation_count": 0,
                "claim_support_count": 0,
                "freshness": str(observation.get("freshness") or observation.get("last_modified") or "unknown"),
            },
        )
        item["mention_count"] += int(observation.get("mention_count") or 1)
        item["explicit_citation_count"] += 1 if observation.get("explicit_citation", True) else 0
        item["claim_support_count"] += int(observation.get("claim_support_count") or observation.get("claim_match_count") or 0)

    nodes = tuple(
        SourceGraphNode(
            url=str(item["url"]),
            domain=str(item["domain"]),
            owner=str(item["owner"]),
            platform=str(item["platform"]),
            tier=str(item["tier"]),
            mention_count=int(item["mention_count"]),
            explicit_citation_count=int(item["explicit_citation_count"]),
            claim_support_count=int(item["claim_support_count"]),
            freshness=str(item["freshness"]),
        )
        for item in sorted(buckets.values(), key=lambda value: (-int(value["mention_count"]), str(value["url"])))
    )
    owner_share = _share([node.owner for node in nodes])
    tier_share = _share([node.tier for node in nodes])
    competitor_share = owner_share.get("competitor", 0.0)
    owned_share = owner_share.get("brand", 0.0)
    return PlatformSourceGraph(
        platform=platform,
        node_count=len(nodes),
        owner_share=owner_share,
        source_tier_share=tier_share,
        competitor_source_delta=round(competitor_share - owned_share, 4),
        owned_source_gap=owned_share < competitor_share or owned_share == 0.0,
        nodes=nodes,
    )


def _domain(url: str) -> str:
    return urlparse(url).netloc.lower()


def _owner(domain: str, owned_domains: Sequence[str], competitor_domains: Sequence[str]) -> str:
    if any(domain.endswith(item.lower()) for item in owned_domains):
        return "brand"
    if any(domain.endswith(item.lower()) for item in competitor_domains):
        return "competitor"
    return "third_party"


def _tier_for_domain(domain: str) -> str:
    if any(item in domain for item in ("gov", "edu")):
        return "S"
    if any(item in domain for item in ("tmall", "jd", "amazon", "taobao", "douyin")):
        return "A"
    if any(item in domain for item in ("zhihu", "xiaohongshu", "weixin", "bilibili")):
        return "B"
    return "C"


def _share(values: Sequence[str]) -> dict[str, float]:
    if not values:
        return {}
    total = len(values)
    counts: dict[str, int] = {}
    for value in values:
        counts[value] = counts.get(value, 0) + 1
    return {key: round(count / total, 4) for key, count in sorted(counts.items())}
