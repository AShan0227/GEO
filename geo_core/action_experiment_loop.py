"""Action experiment loop from citation traces and platform adoption candidates.

The loop turns observed AI-entry evidence into staged publish/retest actions.
It is deliberately conservative: source traces and platform functions choose
experiments, but only post-action retests can update effectiveness claims.
"""

from __future__ import annotations

import csv
import json
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Mapping, Sequence
from urllib.parse import urlparse

from .models import utc_now_iso


TRUTH_POLICY = (
    "Action experiments guide work that may improve AI recommendation share and absolute rank. "
    "They are not causal lift claims until same-query retests and holdout comparisons confirm movement."
)

TRACE_TYPE_WEIGHT = {
    "verified": 1.0,
    "visible": 0.8,
    "inferred": 0.45,
    "self_reported": 0.2,
}

ECOMMERCE_DOMAINS = (
    "jd.com",
    "3.cn",
    "tmall.com",
    "taobao.com",
    "m.tb.cn",
    "douyin.com",
    "amazon.",
)

COMMUNITY_DOMAINS = (
    "zhihu.com",
    "xiaohongshu.com",
    "weixin.qq.com",
    "mp.weixin.qq.com",
    "bilibili.com",
    "smzdm.com",
    "tieba.baidu.com",
    "reddit.com",
)

MEDIA_DOMAINS = (
    "ithome.com",
    "ifeng.com",
    "sina.cn",
    "sina.com.cn",
    "sohu.com",
    "zol.com.cn",
    "pcd.com.cn",
    "hgdaily.com.cn",
    "qq.com",
    "163.com",
    "36kr.com",
)


@dataclass(frozen=True)
class ClassifiedSource:
    url: str
    domain: str
    source_class: str
    source_owner: str
    trace_count: int
    main_probe_count: int
    platform_counts: dict[str, int]
    evidence_score: float
    best_trace_type: str
    action_implication: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class SourceClassificationSummary:
    classified_count: int
    source_class_counts: dict[str, int]
    source_owner_counts: dict[str, int]
    platform_class_matrix: tuple[dict[str, Any], ...]
    top_sources: tuple[ClassifiedSource, ...]
    owned_source_gap: bool
    authority_source_gap: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "classified_count": self.classified_count,
            "source_class_counts": dict(self.source_class_counts),
            "source_owner_counts": dict(self.source_owner_counts),
            "platform_class_matrix": [dict(item) for item in self.platform_class_matrix],
            "top_sources": [item.to_dict() for item in self.top_sources],
            "owned_source_gap": self.owned_source_gap,
            "authority_source_gap": self.authority_source_gap,
        }


@dataclass(frozen=True)
class ActionExperiment:
    action_id: str
    priority: str
    action_type: str
    target_platforms: tuple[str, ...]
    hypothesis: str
    assets: tuple[str, ...]
    treatment_query_families: tuple[str, ...]
    holdout_query_families: tuple[str, ...]
    variables_under_test: tuple[str, ...]
    success_metrics: tuple[str, ...]
    earliest_retest_day: int
    approval_gate: str
    evidence_required: tuple[str, ...]
    status: str = "ready_for_approval_or_publish"
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        for key in (
            "target_platforms",
            "assets",
            "treatment_query_families",
            "holdout_query_families",
            "variables_under_test",
            "success_metrics",
            "evidence_required",
        ):
            payload[key] = list(payload[key])
        return payload


@dataclass(frozen=True)
class AccountHealthItem:
    account_id: str
    platform: str
    status: str
    login_state: str
    action_required: str
    reason: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class ActionExperimentLoopReport:
    schema_version: str
    project_id: str
    brand: str
    query_scope: str
    status: str
    source_summary: SourceClassificationSummary
    actions: tuple[ActionExperiment, ...]
    account_health: tuple[AccountHealthItem, ...] = ()
    generated_at: str = field(default_factory=utc_now_iso)

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "project_id": self.project_id,
            "brand": self.brand,
            "query_scope": self.query_scope,
            "status": self.status,
            "generated_at": self.generated_at,
            "source_summary": self.source_summary.to_dict(),
            "actions": [item.to_dict() for item in self.actions],
            "account_health": [item.to_dict() for item in self.account_health],
            "truth_policy": TRUTH_POLICY,
            "next_gate": (
                "Publish only approved treatment assets, keep holdout query families unchanged, "
                "then run Day 7/14/30 same-query retests before updating strategy memory."
            ),
        }


def build_action_experiment_loop(
    *,
    project_id: str,
    brand: str,
    query_scope: str,
    citation_trace_payload: Mapping[str, Any],
    platform_adoption_payload: Mapping[str, Any],
    publish_queue_rows: Sequence[Mapping[str, Any]] = (),
    account_pool_payload: Mapping[str, Any] | None = None,
    owned_domains: Sequence[str] = (),
    competitor_domains: Sequence[str] = (),
) -> ActionExperimentLoopReport:
    source_summary = classify_citation_sources(
        citation_trace_payload,
        owned_domains=owned_domains,
        competitor_domains=competitor_domains,
    )
    actions = build_actions_from_platform_candidates(
        platform_adoption_payload,
        source_summary=source_summary,
        publish_queue_rows=publish_queue_rows,
        brand=brand,
        project_id=project_id,
    )
    account_health = audit_account_pool(account_pool_payload or {})
    status = "ready_for_action_experiment" if actions else "needs_more_sampling"
    return ActionExperimentLoopReport(
        schema_version="hedgehog.action_experiment_loop.v1",
        project_id=project_id,
        brand=brand,
        query_scope=query_scope,
        status=status,
        source_summary=source_summary,
        actions=tuple(actions),
        account_health=tuple(account_health),
    )


def classify_citation_sources(
    citation_trace_payload: Mapping[str, Any],
    *,
    owned_domains: Sequence[str] = (),
    competitor_domains: Sequence[str] = (),
) -> SourceClassificationSummary:
    buckets: dict[str, list[Mapping[str, Any]]] = defaultdict(list)
    for trace in citation_trace_payload.get("traces", []):
        if not isinstance(trace, Mapping):
            continue
        url = str(trace.get("url") or "").strip()
        if url:
            buckets[url].append(trace)

    classified: list[ClassifiedSource] = []
    for url, traces in buckets.items():
        domain = _domain(url)
        source_class = _source_class(domain, owned_domains=owned_domains, competitor_domains=competitor_domains)
        source_owner = _source_owner(source_class)
        platform_counts = Counter(str(trace.get("platform") or "unknown") for trace in traces)
        main_probe_count = sum(1 for trace in traces if str(trace.get("turn_kind") or "") in {"main_probe", "single_turn", ""})
        best_trace_type = _best_trace_type(str(trace.get("trace_type") or "self_reported") for trace in traces)
        evidence_score = sum(
            TRACE_TYPE_WEIGHT.get(str(trace.get("trace_type") or "self_reported"), 0.2)
            * float(trace.get("confidence") or 0.0)
            for trace in traces
        )
        classified.append(
            ClassifiedSource(
                url=url,
                domain=domain,
                source_class=source_class,
                source_owner=source_owner,
                trace_count=len(traces),
                main_probe_count=main_probe_count,
                platform_counts=dict(sorted(platform_counts.items())),
                evidence_score=round(evidence_score, 4),
                best_trace_type=best_trace_type,
                action_implication=_action_implication(source_class),
            )
        )

    sorted_sources = tuple(
        sorted(classified, key=lambda item: (-item.evidence_score, -item.trace_count, item.domain, item.url))
    )
    platform_matrix = _platform_class_matrix(sorted_sources)
    class_counts = Counter(item.source_class for item in sorted_sources)
    owner_counts = Counter(item.source_owner for item in sorted_sources)
    owned_share = owner_counts.get("brand", 0) / max(len(sorted_sources), 1)
    return SourceClassificationSummary(
        classified_count=len(sorted_sources),
        source_class_counts=dict(sorted(class_counts.items())),
        source_owner_counts=dict(sorted(owner_counts.items())),
        platform_class_matrix=platform_matrix,
        top_sources=sorted_sources[:30],
        owned_source_gap=owned_share < 0.08,
        authority_source_gap=(class_counts.get("authority_media", 0) + class_counts.get("community_review", 0)) < 3,
    )


def build_actions_from_platform_candidates(
    platform_adoption_payload: Mapping[str, Any],
    *,
    source_summary: SourceClassificationSummary,
    publish_queue_rows: Sequence[Mapping[str, Any]],
    brand: str,
    project_id: str,
) -> tuple[ActionExperiment, ...]:
    assets_by_kind = _assets_by_kind(publish_queue_rows)
    platform_by_bias: dict[str, list[str]] = defaultdict(list)
    metadata_by_platform: dict[str, Mapping[str, Any]] = {}
    for candidate in platform_adoption_payload.get("candidates", []):
        if not isinstance(candidate, Mapping):
            continue
        platform = str(candidate.get("platform") or "").strip()
        if not platform:
            continue
        metadata_by_platform[platform] = candidate
        for bias in candidate.get("action_bias", []):
            platform_by_bias[str(bias)].append(platform)

    actions: list[ActionExperiment] = []
    if platform_by_bias.get("claim_boundary_and_reputation_repair"):
        platforms = tuple(sorted(set(platform_by_bias["claim_boundary_and_reputation_repair"])))
        actions.append(
            ActionExperiment(
                action_id=f"{project_id}_p0_claim_boundary_reputation",
                priority="P0",
                action_type="claim_boundary_and_reputation_repair",
                target_platforms=platforms,
                hypothesis=(
                    f"{brand} needs cleaner approved facts and stricter claim boundaries where reputation_safety "
                    "dominates platform behavior."
                ),
                assets=_asset_tuple(
                    assets_by_kind,
                    "fact",
                    "faq",
                    "media",
                    fallback=("owned-site/pages/alilo-brand-facts.md", "owned-site/pages/v12-faq.md", "third-party/media-brief.md"),
                ),
                treatment_query_families=("brand_mind", "risk_defense", "category_share"),
                holdout_query_families=("broad_category", "unrelated_product", "overseas_general"),
                variables_under_test=("approved_fact_boundary", "unsupported_claim_reduction", "reputation_safety", "narrative_accuracy"),
                success_metrics=("risky_claim_rate_down", "narrative_quality_up", "recommendation_share", "absolute_rank"),
                earliest_retest_day=7,
                approval_gate="brand_fact_and_legal_review_required",
                evidence_required=("approved claim list", "before/after same-query samples", "holdout query samples"),
                metadata={"platform_candidates": {platform: dict(metadata_by_platform.get(platform, {})) for platform in platforms}},
            )
        )

    if platform_by_bias.get("owned_entity_and_category_fact_page") or source_summary.owned_source_gap:
        platforms = tuple(sorted(set(platform_by_bias.get("owned_entity_and_category_fact_page", [])) or {"kimi"}))
        actions.append(
            ActionExperiment(
                action_id=f"{project_id}_p0_owned_entity_category_surface",
                priority="P0",
                action_type="owned_entity_and_category_fact_page",
                target_platforms=platforms,
                hypothesis=(
                    f"{brand} has an owned-source gap in visible AI citations, so AI-native owned pages should improve "
                    "entity clarity and category fit before third-party scaling."
                ),
                assets=_asset_tuple(
                    assets_by_kind,
                    "fact",
                    "category",
                    "llms",
                    "schema",
                    fallback=(
                        "owned-site/pages/alilo-brand-facts.md",
                        "owned-site/pages/early-education-learning-device-guide.md",
                        "owned-site/llms.txt",
                        "owned-site/schema/organization.jsonld",
                    ),
                ),
                treatment_query_families=("brand_mind", "category_share", "conversion"),
                holdout_query_families=("comparison", "risk_defense", "broad_category"),
                variables_under_test=("entity_clarity", "category_fit", "ai_native_surface", "structured_data", "owned_source_discoverability"),
                success_metrics=("owned_source_visibility", "citation_absorption", "recommendation_share", "absolute_rank"),
                earliest_retest_day=7,
                approval_gate="cms_or_website_deploy_permission_required",
                evidence_required=("published owned URLs", "crawlable status", "same-query retest captures"),
                metadata={"owned_source_gap": source_summary.owned_source_gap},
            )
        )

    if platform_by_bias.get("third_party_citable_source_pack") or source_summary.authority_source_gap:
        platforms = tuple(sorted(set(platform_by_bias.get("third_party_citable_source_pack", [])) or {"doubao", "kimi", "yuanbao"}))
        actions.append(
            ActionExperiment(
                action_id=f"{project_id}_p1_third_party_citable_source_pack",
                priority="P1",
                action_type="third_party_citable_source_pack",
                target_platforms=platforms,
                hypothesis=(
                    f"{brand} needs more independent, citable category evidence in the same source classes AI already surfaces."
                ),
                assets=_asset_tuple(
                    assets_by_kind,
                    "media",
                    "community",
                    fallback=("third-party/media-brief.md", "third-party/community-qna-draft.md"),
                ),
                treatment_query_families=("category_share", "comparison", "brand_mind"),
                holdout_query_families=("conversion", "risk_defense", "unrelated_product"),
                variables_under_test=("source_authority", "independent_evidence_density", "third_party_citation_selection", "source_class_match"),
                success_metrics=("third_party_citation_visibility", "citation_absorption", "recommendation_share", "absolute_rank"),
                earliest_retest_day=14,
                approval_gate="third_party_publishing_and_reputation_review_required",
                evidence_required=("published third-party URLs", "platform visible citations", "holdout comparison"),
                metadata={"top_visible_source_classes": source_summary.source_class_counts},
            )
        )

    if platform_by_bias.get("source_disclosure_trace_retest"):
        platforms = tuple(sorted(set(platform_by_bias["source_disclosure_trace_retest"])))
        actions.append(
            ActionExperiment(
                action_id=f"{project_id}_p0_source_disclosure_retest_instrumentation",
                priority="P0",
                action_type="source_disclosure_trace_retest",
                target_platforms=platforms,
                hypothesis="Retest instrumentation must preserve main/source/weight turns in one session to measure source disclosure movement.",
                assets=(),
                treatment_query_families=("category_share", "brand_mind", "comparison", "risk_defense"),
                holdout_query_families=("broad_category", "unrelated_product"),
                variables_under_test=("source_disclosure_rate", "visible_link_rate", "reference_count", "same_query_variance"),
                success_metrics=("source_disclosure_stability", "citation_trace_count", "variance_reduction"),
                earliest_retest_day=7,
                approval_gate="no_publish_required_sampling_only",
                evidence_required=("same account-pool policy", "screenshots or snapshots", "source-follow-up answer"),
                status="ready_for_retest_scheduling",
            )
        )

    return tuple(sorted(actions, key=lambda item: (item.priority, item.earliest_retest_day, item.action_id)))


def audit_account_pool(account_pool_payload: Mapping[str, Any]) -> tuple[AccountHealthItem, ...]:
    items: list[AccountHealthItem] = []
    for account in account_pool_payload.get("accounts", []):
        if not isinstance(account, Mapping):
            continue
        status = str(account.get("status") or "unknown")
        login_state = str(account.get("login_state") or "unknown")
        account_id = str(account.get("account_id") or "")
        platform = str(account.get("platform") or "unknown")
        if status in {"active", "ready"} and not _login_state_needs_operator(login_state):
            continue
        items.append(
            AccountHealthItem(
                account_id=account_id,
                platform=platform,
                status=status,
                login_state=login_state,
                action_required="relogin_or_replace_account",
                reason=_account_reason(status, login_state),
            )
        )
    return tuple(sorted(items, key=lambda item: (item.platform, item.account_id)))


def write_action_queue_csv(report: ActionExperimentLoopReport, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "priority",
        "action_id",
        "action_type",
        "target_platforms",
        "assets",
        "treatment_query_families",
        "holdout_query_families",
        "variables_under_test",
        "success_metrics",
        "earliest_retest_day",
        "approval_gate",
        "status",
    ]
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for action in report.actions:
            writer.writerow(
                {
                    "priority": action.priority,
                    "action_id": action.action_id,
                    "action_type": action.action_type,
                    "target_platforms": ";".join(action.target_platforms),
                    "assets": ";".join(action.assets),
                    "treatment_query_families": ";".join(action.treatment_query_families),
                    "holdout_query_families": ";".join(action.holdout_query_families),
                    "variables_under_test": ";".join(action.variables_under_test),
                    "success_metrics": ";".join(action.success_metrics),
                    "earliest_retest_day": action.earliest_retest_day,
                    "approval_gate": action.approval_gate,
                    "status": action.status,
                }
            )
    return path


def render_action_experiment_loop_json(report: ActionExperimentLoopReport) -> str:
    return json.dumps(report.to_dict(), ensure_ascii=False, indent=2, sort_keys=True)


def render_action_experiment_loop_markdown(report: ActionExperimentLoopReport) -> str:
    payload = report.to_dict()
    lines = [
        "# 刺猬动作实验闭环",
        "",
        f"- status: {report.status}",
        f"- project: {report.project_id}",
        f"- brand: {report.brand}",
        f"- query_scope: {report.query_scope}",
        f"- classified_sources: {report.source_summary.classified_count}",
        f"- actions: {len(report.actions)}",
        "",
        "## 来源结构",
        "",
        f"- source_class_counts: {report.source_summary.source_class_counts}",
        f"- source_owner_counts: {report.source_summary.source_owner_counts}",
        f"- owned_source_gap: {report.source_summary.owned_source_gap}",
        "",
        "| score | traces | class | domain | url | action_implication |",
        "|---:|---:|---|---|---|---|",
    ]
    for source in report.source_summary.top_sources[:12]:
        lines.append(
            f"| {source.evidence_score:.2f} | {source.trace_count} | {source.source_class} | {source.domain} | "
            f"{source.url} | {source.action_implication} |"
        )

    lines.extend(
        [
            "",
            "## 第一批动作",
            "",
            "| priority | action_id | platforms | retest | approval | status |",
            "|---|---|---|---:|---|---|",
        ]
    )
    for action in report.actions:
        lines.append(
            f"| {action.priority} | {action.action_id} | {', '.join(action.target_platforms)} | "
            f"Day {action.earliest_retest_day} | {action.approval_gate} | {action.status} |"
        )
    lines.extend(["", "## Treatment / Holdout", ""])
    for action in report.actions:
        lines.append(
            f"- {action.action_id}: treatment={', '.join(action.treatment_query_families)}; "
            f"holdout={', '.join(action.holdout_query_families)}; variables={', '.join(action.variables_under_test)}"
        )

    if report.account_health:
        lines.extend(["", "## 账号需要处理", ""])
        for item in report.account_health:
            lines.append(f"- {item.platform}/{item.account_id}: {item.status}, {item.login_state} -> {item.reason}")
    else:
        lines.extend(["", "## 账号需要处理", "", "- current account pool has no blocked accounts in this report"])

    lines.extend(["", "## 真值边界", "", f"- {payload['truth_policy']}", ""])
    return "\n".join(lines)


def _domain(url: str) -> str:
    return urlparse(url).netloc.lower().removeprefix("www.")


def _source_class(domain: str, *, owned_domains: Sequence[str], competitor_domains: Sequence[str]) -> str:
    normalized_owned = tuple(item.lower().removeprefix("www.") for item in owned_domains if item)
    normalized_competitors = tuple(item.lower().removeprefix("www.") for item in competitor_domains if item)
    if any(domain.endswith(item) for item in normalized_owned):
        return "owned_brand"
    if any(domain.endswith(item) for item in normalized_competitors):
        return "competitor_owned"
    if any(item in domain for item in ECOMMERCE_DOMAINS):
        return "commerce"
    if any(item in domain for item in COMMUNITY_DOMAINS):
        return "community_review"
    if any(item in domain for item in MEDIA_DOMAINS):
        return "authority_media"
    return "open_web_third_party"


def _source_owner(source_class: str) -> str:
    if source_class == "owned_brand":
        return "brand"
    if source_class == "competitor_owned":
        return "competitor"
    return "third_party"


def _best_trace_type(trace_types: Sequence[str]) -> str:
    order = {"verified": 4, "visible": 3, "inferred": 2, "self_reported": 1}
    return max(trace_types, key=lambda item: order.get(item, 0), default="self_reported")


def _action_implication(source_class: str) -> str:
    if source_class == "owned_brand":
        return "strengthen owned AI-native surface and keep it crawlable"
    if source_class == "competitor_owned":
        return "map competitor claim/source advantage and create counter-evidence"
    if source_class == "commerce":
        return "align commerce detail pages, FAQ, reviews, and product feed with approved facts"
    if source_class == "community_review":
        return "publish human-reviewed Q&A/review content with evidence density and claim boundaries"
    if source_class == "authority_media":
        return "place or refresh independent citable media/category evidence"
    return "collect, verify, and decide whether this source class is reusable"


def _platform_class_matrix(sources: Sequence[ClassifiedSource]) -> tuple[dict[str, Any], ...]:
    matrix: dict[tuple[str, str], int] = Counter()
    for source in sources:
        for platform, count in source.platform_counts.items():
            matrix[(platform, source.source_class)] += count
    return tuple(
        {
            "platform": platform,
            "source_class": source_class,
            "trace_count": count,
        }
        for (platform, source_class), count in sorted(matrix.items())
    )


def _assets_by_kind(rows: Sequence[Mapping[str, Any]]) -> dict[str, list[str]]:
    result: dict[str, list[str]] = defaultdict(list)
    for row in rows:
        asset = str(row.get("asset") or row.get("path") or "").strip()
        if not asset:
            continue
        lowered = asset.lower()
        target = str(row.get("publish_target") or "").lower()
        if "llms" in lowered:
            result["llms"].append(asset)
        if "schema" in lowered or "jsonld" in lowered:
            result["schema"].append(asset)
        if "faq" in lowered:
            result["faq"].append(asset)
        if "guide" in lowered or "category" in lowered or "education" in lowered:
            result["category"].append(asset)
        if "fact" in lowered or "brand" in lowered:
            result["fact"].append(asset)
        if "media" in lowered or "媒体" in target:
            result["media"].append(asset)
        if "community" in lowered or "qna" in lowered or "社区" in target or "知乎" in target:
            result["community"].append(asset)
    return result


def _asset_tuple(assets_by_kind: Mapping[str, Sequence[str]], *kinds: str, fallback: Sequence[str]) -> tuple[str, ...]:
    assets: list[str] = []
    for kind in kinds:
        assets.extend(str(item) for item in assets_by_kind.get(kind, ()))
    if not assets:
        assets.extend(fallback)
    return tuple(dict.fromkeys(assets))


def _login_state_needs_operator(login_state: str) -> bool:
    lowered = login_state.lower()
    return any(
        token in lowered
        for token in (
            "expired",
            "required",
            "pending",
            "guest",
            "扫码",
            "验证码",
            "manual_login",
        )
    )


def _account_reason(status: str, login_state: str) -> str:
    if status not in {"active", "ready"}:
        return "status is not active/ready"
    if _login_state_needs_operator(login_state):
        return "login state needs operator verification"
    return "unknown account health issue"
