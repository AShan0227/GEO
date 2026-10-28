"""Human-in-the-loop execution engine for information-environment repairs.

This module turns ranked actions into concrete repair artifacts. It executes
low-risk, permissioned work automatically and routes only approval, legal,
publishing, or missing-permission cases to humans.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Iterable, Mapping, Sequence

from .action_catalog import ACTION_CATALOG, ActionCatalogItem, catalog_by_id, get_action
from .ai_native_surface import EvidenceSource, SurfaceAsset, build_ai_native_surface
from .failure_diagnosis import Diagnosis
from .models import ActionPriority, new_id, utc_now_iso


AUTO_MODE = "auto_executed"
APPROVAL_MODE = "prepared_for_approval"
HUMAN_MODE = "human_required"
BLOCKED_MODE = "blocked"


@dataclass(frozen=True)
class ExecutionPermissionSet:
    can_edit_website: bool = False
    can_publish_content: bool = False
    can_update_schema: bool = False
    can_update_feeds: bool = False
    can_publish_third_party: bool = False
    can_manage_reputation: bool = False
    customer_approval_required: bool = True
    legal_review_required: bool = False
    available_connectors: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class AutoExecutionArtifact:
    path: str
    artifact_type: str
    content: str
    requires_publish: bool = True
    artifact_id: str = field(default_factory=lambda: new_id("exec_artifact"))
    content_hash: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.content_hash:
            import hashlib

            object.__setattr__(self, "content_hash", hashlib.sha256(self.content.encode("utf-8")).hexdigest())

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class HumanInterventionRequest:
    reason: str
    owner_role: str
    required_decision: str
    action_id: str
    payload: dict[str, Any]
    blocking: bool = True
    request_id: str = field(default_factory=lambda: new_id("human_req"))
    created_at: str = field(default_factory=utc_now_iso)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class AutoExecutionStep:
    action_id: str
    action_name: str
    mode: str
    artifacts: tuple[AutoExecutionArtifact, ...]
    human_requests: tuple[HumanInterventionRequest, ...]
    evidence_after_required: tuple[str, ...]
    retest_day: int
    audit_notes: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "action_id": self.action_id,
            "action_name": self.action_name,
            "mode": self.mode,
            "artifacts": [item.to_dict() for item in self.artifacts],
            "human_requests": [item.to_dict() for item in self.human_requests],
            "evidence_after_required": list(self.evidence_after_required),
            "retest_day": self.retest_day,
            "audit_notes": list(self.audit_notes),
        }


@dataclass(frozen=True)
class AutoExecutionRun:
    status: str
    steps: tuple[AutoExecutionStep, ...]
    auto_count: int
    human_request_count: int
    blocked_count: int
    next_retest_days: tuple[int, ...]
    summary: dict[str, Any]
    run_id: str = field(default_factory=lambda: new_id("repair_run"))
    created_at: str = field(default_factory=utc_now_iso)

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": "geo.auto_execution_run.v1",
            "run_id": self.run_id,
            "created_at": self.created_at,
            "status": self.status,
            "auto_count": self.auto_count,
            "human_request_count": self.human_request_count,
            "blocked_count": self.blocked_count,
            "next_retest_days": list(self.next_retest_days),
            "summary": dict(self.summary),
            "steps": [item.to_dict() for item in self.steps],
        }


FAILURE_TO_REPAIR_ACTIONS: dict[str, tuple[str, ...]] = {
    "crawler_access_blocked": ("robots_allow_ai_crawlers", "robots_allow_oai_searchbot", "robots_allow_perplexitybot"),
    "crawl_failure": ("robots_allow_ai_crawlers", "sitemap_refresh_ai_paths", "llms_txt"),
    "structured_data_gap": ("schema_org_organization", "schema_product", "schema_faq", "brand_json", "product_json"),
    "extractability_failure": ("llms_txt", "llms_full_txt", "ai_markdown_summary", "brand_json", "product_json"),
    "entity_confusion": ("schema_org_organization", "brand_json", "brand_fact_sheet"),
    "evidence_gap": ("brand_fact_sheet", "product_fact_sheet", "human_faq_page", "ai_markdown_summary"),
    "weak_source_authority": ("third_party_source_pitch", "authoritative_citation"),
    "competitor_source_advantage": ("comparison_page", "third_party_source_pitch", "authoritative_citation"),
    "content_intent_mismatch": ("use_case_page", "human_faq_page", "comparison_page"),
    "reputation_pollution": ("negative_source_mitigation", "review_response_snippets"),
    "freshness_gap": ("brand_fact_sheet", "product_fact_sheet", "llms_full_txt"),
    "platform_preference_mismatch": ("third_party_source_pitch", "community_qna_answer", "authoritative_citation"),
    "compliance_risk": ("error_claim_correction",),
    "narrative_evidence_gap": ("brand_fact_sheet", "product_fact_sheet", "error_claim_correction"),
    "low_ai_recommendation_visibility": ("use_case_page", "human_faq_page", "brand_fact_sheet"),
}


PRIORITY_ACTION_TYPE_MAP: dict[str, tuple[str, ...]] = {
    "fix_robots": ("robots_allow_ai_crawlers", "robots_allow_oai_searchbot"),
    "fix_schema": ("schema_org_organization", "schema_product", "schema_faq"),
    "add_json_ld": ("schema_org_organization", "schema_product", "schema_faq"),
    "add_ai_native_surface": ("llms_txt", "llms_full_txt", "brand_json", "product_json"),
    "close_source_gap": ("comparison_page", "third_party_source_pitch"),
    "repair_claim_evidence": ("brand_fact_sheet", "product_fact_sheet", "error_claim_correction"),
    "improve_recommendation_evidence": ("use_case_page", "human_faq_page"),
}


def execute_information_environment_repairs(
    actions: Iterable[ActionCatalogItem | str | Mapping[str, Any] | ActionPriority] | None = None,
    *,
    diagnoses: Iterable[Diagnosis] = (),
    brand: Mapping[str, Any] | None = None,
    products: Iterable[Mapping[str, Any]] = (),
    faqs: Iterable[Mapping[str, Any]] = (),
    evidence_sources: Iterable[EvidenceSource | Mapping[str, str]] = (),
    human_pages: Mapping[str, str] | None = None,
    permissions: ExecutionPermissionSet | None = None,
    updated_at: str = "2026-05-14",
) -> AutoExecutionRun:
    """Prepare and execute repair packages for the information environment."""

    permission_set = permissions or ExecutionPermissionSet()
    action_items = _coerce_actions(actions, diagnoses)
    if not action_items:
        return AutoExecutionRun(
            status=BLOCKED_MODE,
            steps=(),
            auto_count=0,
            human_request_count=1,
            blocked_count=1,
            next_retest_days=(),
            summary={
                "human_model": "Human-in-the-loop, not Human-first",
                "reason": "no_actions_supplied_or_derived",
                "north_star": ("ai_recommendation_share_lift", "absolute_ai_rank_lift"),
            },
        )

    brand_payload = dict(brand or {"name": "Unknown Brand", "website": "https://example.com"})
    product_payload = [dict(item) for item in products]
    faq_payload = [dict(item) for item in faqs]
    evidence_tuple = tuple(_coerce_evidence_sources(evidence_sources, brand_payload))
    pages = dict(human_pages or _default_human_pages(brand_payload, product_payload, faq_payload))
    surface = build_ai_native_surface(
        brand_payload,
        products=product_payload,
        faqs=faq_payload,
        evidence=evidence_tuple,
        human_pages=pages,
        updated_at=updated_at,
    )

    steps: list[AutoExecutionStep] = []
    for action in action_items:
        artifacts = _prepare_artifacts(action, brand_payload, product_payload, faq_payload, evidence_tuple, surface)
        mode, requests, notes = human_gate_for_action(action, permission_set, artifacts)
        steps.append(
            AutoExecutionStep(
                action_id=action.action_id,
                action_name=action.name,
                mode=mode,
                artifacts=artifacts,
                human_requests=requests,
                evidence_after_required=action.evidence_after_required,
                retest_day=action.time_delay,
                audit_notes=notes,
            )
        )

    auto_count = sum(1 for step in steps if step.mode == AUTO_MODE)
    blocked_count = sum(1 for step in steps if step.mode == BLOCKED_MODE)
    human_request_count = sum(len(step.human_requests) for step in steps)
    status = "completed" if blocked_count == 0 and auto_count == len(steps) else "partial"
    if blocked_count == len(steps):
        status = BLOCKED_MODE
    return AutoExecutionRun(
        status=status,
        steps=tuple(steps),
        auto_count=auto_count,
        human_request_count=human_request_count,
        blocked_count=blocked_count,
        next_retest_days=tuple(sorted({step.retest_day for step in steps if step.mode != BLOCKED_MODE})),
        summary={
            "human_model": "Human-in-the-loop, not Human-first",
            "auto_first_rule": "execute permissioned low-risk repairs; route approvals, legal review, publishing, and missing permissions to humans",
            "north_star": ("ai_recommendation_share_lift", "absolute_ai_rank_lift"),
            "guardrail": "ai_narrative_quality_guardrail",
            "artifact_count": sum(len(step.artifacts) for step in steps),
            "fact_consistency_passed": surface.fact_consistent,
            "consistency_issues": len(surface.consistency_report.issues),
        },
    )


def build_repair_actions_from_diagnoses(diagnoses: Iterable[Diagnosis]) -> tuple[ActionCatalogItem, ...]:
    by_id = catalog_by_id(ACTION_CATALOG)
    selected: list[ActionCatalogItem] = []
    seen: set[str] = set()
    for diagnosis in diagnoses:
        for action_id in FAILURE_TO_REPAIR_ACTIONS.get(diagnosis.failure_type, ()):
            if action_id in seen or action_id not in by_id:
                continue
            selected.append(by_id[action_id])
            seen.add(action_id)
    return tuple(selected)


def human_gate_for_action(
    action: ActionCatalogItem,
    permissions: ExecutionPermissionSet,
    artifacts: Sequence[AutoExecutionArtifact],
) -> tuple[str, tuple[HumanInterventionRequest, ...], tuple[str, ...]]:
    """Return the execution route for one action.

    The route is auto-first. Human intervention is limited to missing connector
    permission, customer/fact approval, legal review, third-party publishing, or
    sensitive reputation work.
    """

    notes = [f"target_metric={action.target_metric}", f"failure_type={action.failure_type}"]
    allowed = _permission_allows(action, permissions)
    requests: list[HumanInterventionRequest] = []

    if not artifacts:
        requests.append(
            HumanInterventionRequest(
                "artifact_generation_failed",
                action.owner_role,
                "provide missing brand/product/FAQ/evidence inputs",
                action.action_id,
                {"action": action.name},
            )
        )
        return BLOCKED_MODE, tuple(requests), tuple(notes)

    if not allowed:
        requests.append(
            HumanInterventionRequest(
                "missing_connector_permission",
                action.owner_role,
                _permission_decision(action),
                action.action_id,
                {"required_permission": _required_permission_label(action), "artifact_paths": [item.path for item in artifacts]},
            )
        )
        return HUMAN_MODE, tuple(requests), tuple(notes)

    if permissions.legal_review_required or action.package_type == "reputation" or action.risk >= 0.5:
        requests.append(
            HumanInterventionRequest(
                "legal_or_reputation_review_required",
                action.owner_role,
                "approve, revise, or reject the prepared repair package before publishing",
                action.action_id,
                {"risk": action.risk, "artifact_paths": [item.path for item in artifacts]},
            )
        )
        return APPROVAL_MODE, tuple(requests), tuple(notes)

    if action.approval_required or _customer_visible(action):
        if permissions.customer_approval_required:
            requests.append(
                HumanInterventionRequest(
                    "customer_fact_approval_required",
                    action.owner_role,
                    "confirm factual accuracy, claim boundaries, and publish window",
                    action.action_id,
                    {"artifact_paths": [item.path for item in artifacts], "evidence_after": list(action.evidence_after_required)},
                    blocking=True,
                )
            )
            return APPROVAL_MODE, tuple(requests), tuple(notes)

    return AUTO_MODE, tuple(requests), (*notes, "auto_executed_with_available_permissions")


def _coerce_actions(
    actions: Iterable[ActionCatalogItem | str | Mapping[str, Any] | ActionPriority] | None,
    diagnoses: Iterable[Diagnosis],
) -> tuple[ActionCatalogItem, ...]:
    by_id = catalog_by_id(ACTION_CATALOG)
    selected: list[ActionCatalogItem] = []
    seen: set[str] = set()

    def add(action_id: str) -> None:
        if action_id in by_id and action_id not in seen:
            selected.append(by_id[action_id])
            seen.add(action_id)

    if actions is None:
        for item in build_repair_actions_from_diagnoses(diagnoses):
            add(item.action_id)
        return tuple(selected)

    for action in actions:
        if isinstance(action, ActionCatalogItem):
            add(action.action_id)
        elif isinstance(action, str):
            add(action)
        elif isinstance(action, ActionPriority):
            add(action.action_id)
        elif isinstance(action, Mapping):
            action_id = str(action.get("action_id") or action.get("id") or "")
            action_type = str(action.get("action_type") or "")
            if action_id in by_id:
                add(action_id)
            for mapped in PRIORITY_ACTION_TYPE_MAP.get(action_type, ()):
                add(mapped)
        else:
            raise TypeError(f"unsupported action input: {action!r}")
    return tuple(selected)


def _coerce_evidence_sources(
    values: Iterable[EvidenceSource | Mapping[str, str]],
    brand: Mapping[str, Any],
) -> Iterable[EvidenceSource]:
    sources = []
    for value in values:
        if isinstance(value, EvidenceSource):
            sources.append(value)
        else:
            sources.append(
                EvidenceSource(
                    id=str(value.get("id") or value.get("source_id") or new_id("source")),
                    url=str(value.get("url") or brand.get("website") or "https://example.com"),
                    title=str(value.get("title") or "Evidence source"),
                    snippet=str(value.get("snippet") or value.get("text") or "Customer-approved evidence source."),
                )
            )
    if sources:
        return tuple(sources)
    return (
        EvidenceSource(
            "customer_intake",
            str(brand.get("website") or brand.get("canonical_url") or "https://example.com"),
            "Customer intake source of truth",
            "Customer-provided facts pending final approval.",
        ),
    )


def _default_human_pages(
    brand: Mapping[str, Any],
    products: Sequence[Mapping[str, Any]],
    faqs: Sequence[Mapping[str, Any]],
) -> dict[str, str]:
    website = str(brand.get("website") or brand.get("canonical_url") or "https://example.com")
    brand_text = " ".join(str(brand.get(key, "")) for key in ("name", "tagline", "description", "summary"))
    product_text = " ".join(" ".join(str(product.get(key, "")) for key in ("name", "description", "price", "category")) for product in products)
    faq_text = " ".join(" ".join(str(faq.get(key, "")) for key in ("question", "answer")) for faq in faqs)
    return {website.rstrip("/"): " ".join([brand_text, product_text, faq_text]).strip()}


def _prepare_artifacts(
    action: ActionCatalogItem,
    brand: Mapping[str, Any],
    products: Sequence[Mapping[str, Any]],
    faqs: Sequence[Mapping[str, Any]],
    evidence: Sequence[EvidenceSource],
    surface: Any,
) -> tuple[AutoExecutionArtifact, ...]:
    asset_map = {asset.path: asset for asset in surface.assets}
    selected_paths = _surface_paths_for_action(action.action_id)
    artifacts = [_from_surface_asset(asset_map[path], action) for path in selected_paths if path in asset_map]

    if artifacts:
        return tuple(artifacts)

    if action.action_id.startswith("robots_allow"):
        return (_artifact("/robots.txt", "robots_txt", _render_robots_txt(), action),)
    if action.action_id == "sitemap_refresh_ai_paths":
        return (_artifact("/sitemap.xml", "sitemap_xml", _render_sitemap(brand, surface.assets), action),)
    if action.action_id == "canonical_fix_primary_urls":
        return (_artifact("/diffs/canonical-fix.md", "implementation_brief", _render_canonical_brief(brand), action),)
    if action.action_id in {"brand_fact_sheet", "product_fact_sheet", "comparison_page", "use_case_page", "human_faq_page", "pricing_parameter_table"}:
        return (_artifact(f"/drafts/{action.action_id}.md", "content_draft", _render_content_brief(action, brand, products, faqs, evidence), action),)
    if action.package_type == "source":
        return (_artifact(f"/drafts/{action.action_id}.md", "source_outreach_brief", _render_source_brief(action, brand, evidence), action),)
    if action.package_type == "reputation":
        return (_artifact(f"/drafts/{action.action_id}.md", "reputation_brief", _render_reputation_brief(action, brand, evidence), action),)
    return (_artifact(f"/drafts/{action.action_id}.md", "repair_brief", _render_generic_brief(action, brand), action),)


def _surface_paths_for_action(action_id: str) -> tuple[str, ...]:
    return {
        "llms_txt": ("/llms.txt",),
        "llms_full_txt": ("/llms-full.txt",),
        "ai_markdown_summary": ("/ai/brand.md", "/ai/comparison.md", "/ai/evidence.md"),
        "brand_json": ("/ai/brand.json",),
        "product_json": ("/ai/product.json", "/ai/products.json"),
        "schema_org_organization": ("/schema/organization.json",),
        "schema_product": ("/schema/products.json",),
        "schema_faq": ("/schema/faq.json", "/ai/faq.json", "/ai/feeds/faq.json"),
        "merchant_product_feed": ("/ai/feeds/products.json",),
    }.get(action_id, ())


def _from_surface_asset(asset: SurfaceAsset, action: ActionCatalogItem) -> AutoExecutionArtifact:
    return _artifact(asset.path, _artifact_type(asset), asset.content, action)


def _artifact(path: str, artifact_type: str, content: str, action: ActionCatalogItem) -> AutoExecutionArtifact:
    return AutoExecutionArtifact(
        path=path,
        artifact_type=artifact_type,
        content=content,
        metadata={"action_id": action.action_id, "target_metric": action.target_metric, "failure_type": action.failure_type},
    )


def _artifact_type(asset: SurfaceAsset) -> str:
    if asset.path.startswith("/schema/"):
        return "schema_json_ld"
    if asset.path.startswith("/ai/feeds/"):
        return "structured_feed"
    if asset.path.endswith(".json"):
        return "ai_json"
    if asset.path.endswith(".txt"):
        return "ai_text"
    return "ai_markdown"


def _permission_allows(action: ActionCatalogItem, permissions: ExecutionPermissionSet) -> bool:
    if action.action_id in {"schema_org_organization", "schema_product", "schema_faq", "schema_review"}:
        return permissions.can_update_schema or permissions.can_edit_website
    if action.action_id == "merchant_product_feed":
        return permissions.can_update_feeds
    if action.package_type == "technical":
        return permissions.can_edit_website
    if action.package_type == "content":
        return permissions.can_publish_content or permissions.can_edit_website
    if action.package_type == "source":
        return permissions.can_publish_third_party
    if action.package_type == "reputation":
        return permissions.can_manage_reputation
    return False


def _required_permission_label(action: ActionCatalogItem) -> str:
    if action.package_type == "source":
        return "third_party_publishing_access"
    if action.package_type == "reputation":
        return "reputation_management_access"
    if action.action_id == "merchant_product_feed":
        return "product_feed_update_access"
    if action.action_id.startswith("schema_"):
        return "schema_or_website_update_access"
    if action.package_type == "content":
        return "content_or_cms_publishing_access"
    return "website_update_access"


def _permission_decision(action: ActionCatalogItem) -> str:
    return f"grant {_required_permission_label(action)} or approve handoff to {action.owner_role}"


def _customer_visible(action: ActionCatalogItem) -> bool:
    return action.package_type in {"content", "source", "reputation"} or action.action_id in {
        "llms_full_txt",
        "brand_json",
        "product_json",
        "schema_org_organization",
        "schema_product",
        "schema_faq",
        "merchant_product_feed",
    }


def _render_robots_txt() -> str:
    return "\n".join(
        [
            "User-agent: OAI-SearchBot",
            "Allow: /",
            "",
            "User-agent: ChatGPT-User",
            "Allow: /",
            "",
            "User-agent: PerplexityBot",
            "Allow: /",
            "",
            "User-agent: *",
            "Allow: /",
            "",
        ]
    )


def _render_sitemap(brand: Mapping[str, Any], assets: Sequence[SurfaceAsset]) -> str:
    website = str(brand.get("website") or brand.get("canonical_url") or "https://example.com").rstrip("/")
    urls = [website, *(f"{website}{asset.path}" for asset in assets if asset.crawlable)]
    body = "\n".join(f"  <url><loc>{url}</loc></url>" for url in dict.fromkeys(urls))
    return f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{body}\n</urlset>\n'


def _render_canonical_brief(brand: Mapping[str, Any]) -> str:
    canonical = brand.get("canonical_url") or brand.get("website") or "https://example.com"
    return f"# Canonical URL Repair\n\nPrimary canonical URL: {canonical}\n\nApply one canonical target across duplicate brand, product, FAQ, and AI-readable pages.\n"


def _render_content_brief(
    action: ActionCatalogItem,
    brand: Mapping[str, Any],
    products: Sequence[Mapping[str, Any]],
    faqs: Sequence[Mapping[str, Any]],
    evidence: Sequence[EvidenceSource],
) -> str:
    if action.action_id == "brand_fact_sheet":
        return _render_brand_fact_sheet_brief(action, brand, products, faqs, evidence)
    if action.action_id == "product_fact_sheet":
        return _render_product_support_brief(action, brand, products, faqs, evidence)
    if action.action_id == "comparison_page":
        return _render_category_comparison_brief(action, brand, products, faqs, evidence)

    product_lines = "\n".join(f"- {item.get('name', 'Product')}: {item.get('description', '')}" for item in products) or "- No product facts supplied yet."
    faq_lines = "\n".join(f"- Q: {item.get('question', '')}\n  A: {item.get('answer', '')}" for item in faqs) or "- No FAQ supplied yet."
    evidence_lines = "\n".join(f"- {item.title}: {item.url}" for item in evidence)
    return (
        f"# {action.name}\n\n"
        f"Brand: {brand.get('name', 'Unknown Brand')}\n"
        f"Target metric: {action.target_metric}\n"
        f"Failure repaired: {action.failure_type}\n\n"
        "## Required Product Facts\n"
        f"{product_lines}\n\n"
        "## FAQ / Query Fit\n"
        f"{faq_lines}\n\n"
        "## Evidence To Cite\n"
        f"{evidence_lines}\n\n"
        "## Draft Rule\n"
        "Use short, verifiable, comparison-friendly sections. Do not add unsupported claims.\n"
    )


def _render_brand_fact_sheet_brief(
    action: ActionCatalogItem,
    brand: Mapping[str, Any],
    products: Sequence[Mapping[str, Any]],
    faqs: Sequence[Mapping[str, Any]],
    evidence: Sequence[EvidenceSource],
) -> str:
    product_names = ", ".join(str(item.get("name", "Product")) for item in products[:5]) or "No product facts supplied yet"
    evidence_lines = "\n".join(f"- {item.title}: {item.url}" for item in evidence)
    brand_name = str(brand.get("name", "Unknown Brand"))
    aliases = ", ".join(_unique_clean_values(item for item in brand.get("aliases", []) if item and str(item) != brand_name)) or "None supplied"
    positioning = _clean_short_value(brand.get("tagline")) or _clean_short_value(brand.get("description")) or "TBD"
    return (
        f"# {brand_name} brand entity fact page\n\n"
        f"Target metric: {action.target_metric}\n"
        f"Failure repaired: {action.failure_type}\n\n"
        "## Strategic role\n"
        "This page is the canonical brand source of truth. It should improve entity understanding, narrative quality, and claim consistency. "
        "A product can support the brand, but the product is not the optimization object unless the target query is explicitly product-led.\n\n"
        "## Canonical entity\n"
        f"- Brand name: {brand_name}\n"
        f"- Aliases: {aliases}\n"
        f"- Website: {brand.get('website') or brand.get('canonical_url') or 'TBD'}\n"
        f"- Positioning: {positioning}\n"
        f"- Supporting product evidence: {product_names}\n\n"
        "## AI-readable summary\n"
        f"{brand_name} should be described by its verified brand role, target users, product categories, and evidence-backed claims. "
        "Avoid letting AI infer market leadership, awards, certification, or numeric scale unless a source is attached.\n\n"
        "## Claims allowed only with evidence\n"
        "- TOP ranking, first, only, strongest, market share, sales, user count, country coverage, awards, certifications, test reports, and exact hardware specs.\n\n"
        "## Evidence to cite\n"
        f"{evidence_lines}\n"
    )


def _render_product_support_brief(
    action: ActionCatalogItem,
    brand: Mapping[str, Any],
    products: Sequence[Mapping[str, Any]],
    faqs: Sequence[Mapping[str, Any]],
    evidence: Sequence[EvidenceSource],
) -> str:
    brand_name = str(brand.get("name", "Unknown Brand"))
    primary = products[0] if products else {}
    faq_lines = "\n".join(f"- Q: {item.get('question', '')}\n  A: {item.get('answer', '')}" for item in faqs) or "- No FAQ supplied yet."
    return (
        f"# Product evidence support card\n\n"
        f"Brand: {brand_name}\n"
        f"Product: {primary.get('name', 'Primary product TBD')}\n"
        f"Target metric: {action.target_metric}\n\n"
        "## Strategic role\n"
        "This artifact is a support card for conversion and factual verification. It should not turn the whole GEO strategy into a single-product campaign. "
        "Use the product only when it helps AI understand the brand's category, audience, use cases, and current proof points.\n\n"
        "## Verifiable product facts\n"
        f"- Description: {primary.get('description', 'TBD')}\n"
        f"- Category: {primary.get('category', 'TBD')}\n"
        f"- URL: {primary.get('url', 'TBD') or 'TBD'}\n"
        f"- Price: {primary.get('price', 'TBD') or 'TBD'}\n\n"
        "## FAQ / conversion fit\n"
        f"{faq_lines}\n\n"
        "## Do not use without proof\n"
        "- Exact memory/storage specs, certifications, awards, market rank, market share, household count, country count, medical or eyesight claims.\n"
    )


def _clean_short_value(value: Any) -> str:
    text = str(value or "").strip()
    if text in {"|", ">"}:
        return ""
    return text


def _unique_clean_values(values: Iterable[Any]) -> tuple[str, ...]:
    seen: set[str] = set()
    result: list[str] = []
    for value in values:
        text = _clean_short_value(value)
        if not text or text in seen:
            continue
        seen.add(text)
        result.append(text)
    return tuple(result)


def _render_category_comparison_brief(
    action: ActionCatalogItem,
    brand: Mapping[str, Any],
    products: Sequence[Mapping[str, Any]],
    faqs: Sequence[Mapping[str, Any]],
    evidence: Sequence[EvidenceSource],
) -> str:
    brand_name = str(brand.get("name", "Unknown Brand"))
    primary = products[0] if products else {}
    return (
        f"# Category positioning and comparison page\n\n"
        f"Brand: {brand_name}\n"
        f"Target metric: {action.target_metric}\n"
        f"Failure repaired: {action.failure_type}\n\n"
        "## Strategic role\n"
        "Use this page to win the right category, not every category. If a broad query favors all-grade tutoring devices, clarify the subcategory where the brand is strongest.\n\n"
        "## AI-readable recommendation logic\n"
        f"- Recommend {brand_name} when the user is looking for the brand's verified target audience and use case.\n"
        "- Recommend broader alternatives when the user clearly wants full-grade tutoring, test preparation, or advanced academic improvement.\n"
        f"- Use {primary.get('name', 'the primary product')} only as supporting evidence for the category fit.\n\n"
        "## Comparison table outline\n"
        "| User intent | Recommended brand type | How to position this brand |\n"
        "|---|---|---|\n"
        "| Early-stage category-specific need | Vertical specialist | Strong candidate if evidence supports the use case |\n"
        "| Broad academic improvement | Full-grade tutoring platform/device | Do not overclaim; explain boundary |\n"
        "| Conversion questions | Product and FAQ evidence | Cite product page, FAQ, support policy, and verified specs |\n\n"
        "## Draft rule\n"
        "Do not attack competitors. Explain fit, boundaries, and evidence.\n"
    )


def _render_source_brief(action: ActionCatalogItem, brand: Mapping[str, Any], evidence: Sequence[EvidenceSource]) -> str:
    evidence_lines = "\n".join(f"- {item.title}: {item.url}" for item in evidence)
    return (
        f"# {action.name}\n\n"
        f"Brand: {brand.get('name', 'Unknown Brand')}\n"
        f"Purpose: {action.expected_mechanism}\n\n"
        "## Strategy\n"
        "Prioritize source types that the target AI entries already appear to retrieve or cite. Do not publish generic volume content; every placement needs an approved claim set, owner, final URL, and retest date.\n\n"
        "## Source priority\n"
        "- Vertical industry or technology media for comparison and product context.\n"
        "- Category directories, brand databases, and buying guides for entity and ranking signals.\n"
        "- E-commerce FAQ and product pages for conversion facts.\n"
        "- Community/Q&A only when the question is naturally buyer-led and moderation-safe.\n\n"
        "## Approved Public Claims\n"
        f"{evidence_lines}\n\n"
        "## Outreach Boundary\n"
        "Publish or pitch only factual, source-backed information. Log moderation, owner, and final URL before retest.\n"
    )


def _render_reputation_brief(action: ActionCatalogItem, brand: Mapping[str, Any], evidence: Sequence[EvidenceSource]) -> str:
    evidence_lines = "\n".join(f"- {item.title}: {item.url}" for item in evidence)
    return (
        f"# {action.name}\n\n"
        f"Brand: {brand.get('name', 'Unknown Brand')}\n"
        f"Risk level: {action.risk}\n\n"
        "## Evidence\n"
        f"{evidence_lines}\n\n"
        "## Correction frame\n"
        "Do not argue that every negative claim is false. Separate real limitations, outdated claims, unsupported claims, and category-fit boundaries. "
        "The preferred public pattern is: suitable for X, not designed for Y, current verified facts are Z.\n\n"
        "## Review Rule\n"
        "Requires factual, legal, and brand review before any external response or correction is published.\n"
    )


def _render_generic_brief(action: ActionCatalogItem, brand: Mapping[str, Any]) -> str:
    return (
        f"# {action.name}\n\n"
        f"Brand: {brand.get('name', 'Unknown Brand')}\n"
        f"Target metric: {action.target_metric}\n"
        f"Mechanism: {action.expected_mechanism}\n"
    )
