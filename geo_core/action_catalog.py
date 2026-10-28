"""Fine-grained GEO action catalog.

The catalog is intentionally deterministic and offline. Each action binds the
failure it repairs, the metric it is expected to move, the mechanism, evidence
needed before execution, and delivery friction.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Mapping, Sequence


@dataclass(frozen=True)
class ActionCatalogItem:
    action_id: str
    name: str
    package_type: str
    failure_type: str
    target_metric: str
    expected_mechanism: str
    evidence_required: tuple[str, ...]
    risk: float
    cost: float
    time_delay: int
    owner_role: str
    evidence_after_required: tuple[str, ...]
    approval_required: bool = False
    related_failure_types: tuple[str, ...] = ()
    artifacts: tuple[str, ...] = ()

    @property
    def action_type(self) -> str:
        return self.action_id

    def matches_failure_type(self, failure_type: str) -> bool:
        return failure_type == self.failure_type or failure_type in self.related_failure_types


ActionCatalogAction = ActionCatalogItem


ACTION_CATALOG: tuple[ActionCatalogItem, ...] = (
    ActionCatalogItem(
        action_id="robots_allow_ai_crawlers",
        name="Robots.txt AI crawler access",
        package_type="technical",
        failure_type="crawler_access_blocked",
        related_failure_types=("crawl_failure",),
        target_metric="recommendation_share",
        expected_mechanism="Allow AI and search crawlers to retrieve public brand pages instead of treating the brand as unavailable.",
        evidence_required=("robots_txt_snapshot", "crawl_result_or_bot_log"),
        evidence_after_required=("updated_robots_txt_url", "successful_ai_bot_fetch"),
        risk=0.2,
        cost=1.0,
        time_delay=7,
        owner_role="web engineer",
        approval_required=True,
        artifacts=("/robots.txt",),
    ),
    ActionCatalogItem(
        action_id="robots_allow_oai_searchbot",
        name="OAI-SearchBot and ChatGPT user-agent rule",
        package_type="technical",
        failure_type="crawler_access_blocked",
        related_failure_types=("crawl_failure",),
        target_metric="recommendation_share",
        expected_mechanism="Give OpenAI retrieval paths explicit permission so public facts can be discovered by OAI search surfaces.",
        evidence_required=("robots_txt_snapshot", "openai_bot_fetch_status"),
        evidence_after_required=("updated_robots_txt_url", "oai_fetch_success"),
        risk=0.2,
        cost=0.8,
        time_delay=7,
        owner_role="web engineer",
        approval_required=True,
        artifacts=("/robots.txt",),
    ),
    ActionCatalogItem(
        action_id="robots_allow_perplexitybot",
        name="PerplexityBot robots rule",
        package_type="technical",
        failure_type="crawler_access_blocked",
        related_failure_types=("crawl_failure",),
        target_metric="citation_score",
        expected_mechanism="Allow PerplexityBot to fetch source pages that may be used as cited retrieval evidence.",
        evidence_required=("robots_txt_snapshot", "perplexitybot_fetch_status"),
        evidence_after_required=("updated_robots_txt_url", "perplexitybot_fetch_success"),
        risk=0.2,
        cost=0.8,
        time_delay=7,
        owner_role="web engineer",
        approval_required=True,
        artifacts=("/robots.txt",),
    ),
    ActionCatalogItem(
        action_id="sitemap_refresh_ai_paths",
        name="Sitemap coverage for AI-readable pages",
        package_type="technical",
        failure_type="crawl_failure",
        target_metric="citation_score",
        expected_mechanism="Expose canonical brand, product, FAQ, and evidence URLs through a fresh sitemap so retrieval systems can discover them.",
        evidence_required=("sitemap_snapshot", "missing_url_list"),
        evidence_after_required=("updated_sitemap_url", "indexed_ai_surface_urls"),
        risk=0.15,
        cost=1.0,
        time_delay=7,
        owner_role="web engineer",
        artifacts=("/sitemap.xml",),
    ),
    ActionCatalogItem(
        action_id="canonical_fix_primary_urls",
        name="Canonical URL repair",
        package_type="technical",
        failure_type="canonical_conflict",
        related_failure_types=("crawl_failure", "extractability_failure"),
        target_metric="citation_score",
        expected_mechanism="Remove duplicate or conflicting canonical signals so AI retrieval can attribute facts to one stable source.",
        evidence_required=("canonical_tag_audit", "duplicate_url_examples"),
        evidence_after_required=("canonical_tag_diff", "fetchable_primary_url"),
        risk=0.25,
        cost=1.4,
        time_delay=14,
        owner_role="web engineer",
        approval_required=True,
        artifacts=("canonical tags",),
    ),
    ActionCatalogItem(
        action_id="schema_org_organization",
        name="Schema.org Organization JSON-LD",
        package_type="technical",
        failure_type="structured_data_gap",
        target_metric="narrative_quality",
        expected_mechanism="Expose legal name, aliases, sameAs links, founding facts, and contact facts in machine-readable organization schema.",
        evidence_required=("schema_check", "brand_fact_source"),
        evidence_after_required=("organization_schema_url", "schema_validator_pass"),
        risk=0.25,
        cost=1.5,
        time_delay=14,
        owner_role="web engineer",
        approval_required=True,
        artifacts=("Organization JSON-LD",),
    ),
    ActionCatalogItem(
        action_id="schema_product",
        name="Schema.org Product JSON-LD",
        package_type="technical",
        failure_type="structured_data_gap",
        target_metric="citation_score",
        expected_mechanism="Publish product names, descriptions, categories, offers, and identifiers in a structured format retrieval systems can parse.",
        evidence_required=("schema_check", "product_fact_source"),
        evidence_after_required=("product_schema_url", "schema_validator_pass"),
        risk=0.25,
        cost=1.7,
        time_delay=14,
        owner_role="web engineer",
        approval_required=True,
        artifacts=("Product JSON-LD",),
    ),
    ActionCatalogItem(
        action_id="schema_faq",
        name="Schema.org FAQPage JSON-LD",
        package_type="technical",
        failure_type="structured_data_gap",
        related_failure_types=("extractability_failure",),
        target_metric="citation_score",
        expected_mechanism="Expose direct question-answer pairs that can be extracted as concise cited answers.",
        evidence_required=("faq_content_source", "schema_check"),
        evidence_after_required=("faq_schema_url", "schema_validator_pass"),
        risk=0.2,
        cost=1.3,
        time_delay=14,
        owner_role="web engineer",
        approval_required=True,
        artifacts=("FAQPage JSON-LD",),
    ),
    ActionCatalogItem(
        action_id="schema_review",
        name="Schema.org Review and AggregateRating",
        package_type="technical",
        failure_type="review_signal_gap",
        target_metric="narrative_quality",
        expected_mechanism="Expose review counts and ratings with provenance so AI systems can distinguish real reputation evidence from claims.",
        evidence_required=("review_source_export", "schema_check"),
        evidence_after_required=("review_schema_url", "schema_validator_pass"),
        risk=0.45,
        cost=1.8,
        time_delay=14,
        owner_role="web engineer",
        approval_required=True,
        artifacts=("Review JSON-LD", "AggregateRating JSON-LD"),
    ),
    ActionCatalogItem(
        action_id="merchant_product_feed",
        name="Product or merchant feed",
        package_type="technical",
        failure_type="structured_data_gap",
        related_failure_types=("price_fact_gap",),
        target_metric="citation_score",
        expected_mechanism="Provide a normalized product feed so product facts, availability, and prices stay aligned across retrieval surfaces.",
        evidence_required=("product_catalog_export", "price_or_availability_source"),
        evidence_after_required=("feed_url", "feed_validation_pass"),
        risk=0.35,
        cost=2.2,
        time_delay=14,
        owner_role="web engineer",
        approval_required=True,
        artifacts=("product feed",),
    ),
    ActionCatalogItem(
        action_id="brand_fact_sheet",
        name="Brand fact sheet",
        package_type="content",
        failure_type="content_fact_gap",
        related_failure_types=("narrative_evidence_gap", "incorrect_ai_description"),
        target_metric="narrative_quality",
        expected_mechanism="Create a concise source of truth for brand claims, aliases, dates, categories, proof points, and disallowed outdated facts.",
        evidence_required=("brand_interview_notes", "claim_evidence_sources"),
        evidence_after_required=("published_brand_fact_sheet_url", "human_fact_review"),
        risk=0.3,
        cost=1.5,
        time_delay=14,
        owner_role="content strategist",
        approval_required=True,
        artifacts=("brand fact sheet",),
    ),
    ActionCatalogItem(
        action_id="product_fact_sheet",
        name="Product fact sheet",
        package_type="content",
        failure_type="content_fact_gap",
        related_failure_types=("price_fact_gap", "narrative_evidence_gap"),
        target_metric="citation_score",
        expected_mechanism="Make product parameters, use cases, prices, limitations, and proof sources easy to verify and quote.",
        evidence_required=("product_specs", "pricing_source", "claim_evidence_sources"),
        evidence_after_required=("published_product_fact_sheet_url", "human_fact_review"),
        risk=0.35,
        cost=1.7,
        time_delay=14,
        owner_role="content strategist",
        approval_required=True,
        artifacts=("product fact sheet",),
    ),
    ActionCatalogItem(
        action_id="comparison_page",
        name="Comparison page",
        package_type="content",
        failure_type="competitor_source_advantage",
        target_metric="absolute_rank",
        expected_mechanism="Give AI systems a structured basis for when to recommend the brand versus alternatives without relying only on competitor pages.",
        evidence_required=("competitor_comparison", "differentiator_evidence"),
        evidence_after_required=("published_comparison_url", "reviewed_comparison_table"),
        risk=0.45,
        cost=2.0,
        time_delay=30,
        owner_role="content strategist",
        approval_required=True,
        artifacts=("comparison page",),
    ),
    ActionCatalogItem(
        action_id="use_case_page",
        name="Use-case page",
        package_type="content",
        failure_type="low_ai_recommendation_visibility",
        target_metric="recommendation_share",
        expected_mechanism="Tie the brand to specific buyer prompts, constraints, and outcomes so recommendation answers have a relevant retrieval target.",
        evidence_required=("target_query_gap", "customer_use_case_evidence"),
        evidence_after_required=("published_use_case_url", "query_mapping_review"),
        risk=0.3,
        cost=1.8,
        time_delay=30,
        owner_role="content strategist",
        approval_required=True,
        artifacts=("use-case page",),
    ),
    ActionCatalogItem(
        action_id="human_faq_page",
        name="Human-facing FAQ page",
        package_type="content",
        failure_type="content_fact_gap",
        related_failure_types=("structured_data_gap", "extractability_failure"),
        target_metric="citation_score",
        expected_mechanism="Answer high-intent questions in short paragraphs that can be reused by AI systems and matched to FAQ schema.",
        evidence_required=("customer_questions", "approved_answers"),
        evidence_after_required=("published_faq_url", "faq_review_record"),
        risk=0.25,
        cost=1.3,
        time_delay=14,
        owner_role="content strategist",
        approval_required=True,
        artifacts=("FAQ page",),
    ),
    ActionCatalogItem(
        action_id="pricing_parameter_table",
        name="Pricing and parameter table",
        package_type="content",
        failure_type="price_fact_gap",
        related_failure_types=("content_fact_gap", "incorrect_ai_description"),
        target_metric="narrative_quality",
        expected_mechanism="Convert ambiguous pricing and specs into verifiable table rows so AI answers stop inventing missing details.",
        evidence_required=("pricing_source", "product_specs"),
        evidence_after_required=("published_pricing_or_specs_url", "human_fact_review"),
        risk=0.4,
        cost=1.4,
        time_delay=14,
        owner_role="content strategist",
        approval_required=True,
        artifacts=("pricing table", "parameter table"),
    ),
    ActionCatalogItem(
        action_id="llms_txt",
        name="llms.txt index",
        package_type="technical",
        failure_type="extractability_failure",
        related_failure_types=("content_fact_gap",),
        target_metric="citation_score",
        expected_mechanism="Point AI crawlers to the most useful public brand, product, FAQ, and evidence assets from a single lightweight index.",
        evidence_required=("ai_surface_inventory", "canonical_url_list"),
        evidence_after_required=("published_llms_txt_url", "fetch_success"),
        risk=0.15,
        cost=1.0,
        time_delay=7,
        owner_role="web engineer",
        artifacts=("/llms.txt",),
    ),
    ActionCatalogItem(
        action_id="llms_full_txt",
        name="llms-full.txt full reference",
        package_type="technical",
        failure_type="extractability_failure",
        related_failure_types=("content_fact_gap",),
        target_metric="citation_score",
        expected_mechanism="Provide a longer machine-readable reference with canonical facts, claims, FAQs, and source links for retrieval systems.",
        evidence_required=("approved_claim_bank", "canonical_url_list"),
        evidence_after_required=("published_llms_full_txt_url", "fetch_success"),
        risk=0.25,
        cost=1.4,
        time_delay=14,
        owner_role="web engineer",
        approval_required=True,
        artifacts=("/llms-full.txt",),
    ),
    ActionCatalogItem(
        action_id="ai_markdown_summary",
        name="AI markdown summary",
        package_type="content",
        failure_type="extractability_failure",
        related_failure_types=("content_fact_gap",),
        target_metric="citation_score",
        expected_mechanism="Render approved facts as short markdown sections so retrieval systems can extract clean titles, claims, and source links.",
        evidence_required=("approved_claim_bank", "source_link_list"),
        evidence_after_required=("published_ai_markdown_url", "markdown_fetch_success"),
        risk=0.25,
        cost=1.2,
        time_delay=14,
        owner_role="content strategist",
        approval_required=True,
        artifacts=("AI markdown",),
    ),
    ActionCatalogItem(
        action_id="brand_json",
        name="brand.json AI fact asset",
        package_type="technical",
        failure_type="structured_data_gap",
        related_failure_types=("extractability_failure", "incorrect_ai_description"),
        target_metric="narrative_quality",
        expected_mechanism="Publish canonical brand facts as JSON so machine readers can compare names, aliases, claims, and proof URLs.",
        evidence_required=("approved_brand_facts", "source_link_list"),
        evidence_after_required=("published_brand_json_url", "json_validation_pass"),
        risk=0.25,
        cost=1.2,
        time_delay=14,
        owner_role="web engineer",
        approval_required=True,
        artifacts=("/ai/brand.json",),
    ),
    ActionCatalogItem(
        action_id="product_json",
        name="product.json AI fact asset",
        package_type="technical",
        failure_type="structured_data_gap",
        related_failure_types=("price_fact_gap", "extractability_failure"),
        target_metric="citation_score",
        expected_mechanism="Publish canonical product facts as JSON so specs, prices, offers, and limitations are easy to parse.",
        evidence_required=("approved_product_facts", "pricing_source", "source_link_list"),
        evidence_after_required=("published_product_json_url", "json_validation_pass"),
        risk=0.3,
        cost=1.3,
        time_delay=14,
        owner_role="web engineer",
        approval_required=True,
        artifacts=("/ai/product.json",),
    ),
    ActionCatalogItem(
        action_id="third_party_source_pitch",
        name="Third-party source placement",
        package_type="source",
        failure_type="third_party_source_gap",
        related_failure_types=("platform_ecosystem_gap", "competitor_source_advantage"),
        target_metric="citation_score",
        expected_mechanism="Create independent source evidence that AI answers can cite instead of relying only on owned pages.",
        evidence_required=("source_gap_map", "approved_public_claims"),
        evidence_after_required=("published_third_party_url", "source_owner_verification"),
        risk=0.55,
        cost=3.0,
        time_delay=60,
        owner_role="PR or partnerships lead",
        approval_required=True,
        artifacts=("third-party source",),
    ),
    ActionCatalogItem(
        action_id="authoritative_citation",
        name="Authoritative citation acquisition",
        package_type="source",
        failure_type="authoritative_citation_gap",
        related_failure_types=("third_party_source_gap", "competitor_source_advantage"),
        target_metric="absolute_rank",
        expected_mechanism="Earn citations from higher-authority publications, directories, documentation, or reference pages that AI systems already trust.",
        evidence_required=("authority_source_shortlist", "claim_evidence_sources"),
        evidence_after_required=("published_authoritative_url", "citation_context_snapshot"),
        risk=0.6,
        cost=3.5,
        time_delay=60,
        owner_role="PR or partnerships lead",
        approval_required=True,
        artifacts=("authoritative citation",),
    ),
    ActionCatalogItem(
        action_id="community_qna_answer",
        name="Community or Q&A source answer",
        package_type="source",
        failure_type="platform_ecosystem_gap",
        related_failure_types=("third_party_source_gap",),
        target_metric="recommendation_share",
        expected_mechanism="Fill platform-specific gaps where AI systems frequently cite community answers or Q&A pages.",
        evidence_required=("platform_gap_evidence", "approved_public_claims"),
        evidence_after_required=("published_qna_url", "moderation_status"),
        risk=0.5,
        cost=2.0,
        time_delay=30,
        owner_role="community manager",
        approval_required=True,
        artifacts=("Q&A answer", "community post"),
    ),
    ActionCatalogItem(
        action_id="error_claim_correction",
        name="Error claim correction",
        package_type="reputation",
        failure_type="incorrect_ai_description",
        related_failure_types=("narrative_evidence_gap",),
        target_metric="narrative_quality",
        expected_mechanism="Replace incorrect or outdated facts with a public correction trail that can be cited in future answers.",
        evidence_required=("claim_match_error", "canonical_correct_fact"),
        evidence_after_required=("published_correction_url", "claim_resolution_log"),
        risk=0.45,
        cost=1.8,
        time_delay=30,
        owner_role="brand owner",
        approval_required=True,
        artifacts=("correction note",),
    ),
    ActionCatalogItem(
        action_id="negative_source_mitigation",
        name="Negative source mitigation",
        package_type="reputation",
        failure_type="negative_source_risk",
        target_metric="narrative_quality",
        expected_mechanism="Document the issue, response, resolution, and current status so negative retrieval evidence is contextualized instead of amplified.",
        evidence_required=("negative_source_snapshot", "resolution_or_response_evidence"),
        evidence_after_required=("published_response_url", "sentiment_retest_snapshot"),
        risk=0.75,
        cost=2.5,
        time_delay=60,
        owner_role="brand owner",
        approval_required=True,
        artifacts=("issue response", "resolution note"),
    ),
    ActionCatalogItem(
        action_id="positive_review_collection",
        name="Positive review collection",
        package_type="reputation",
        failure_type="review_signal_gap",
        target_metric="narrative_quality",
        expected_mechanism="Increase recent, authentic, source-visible positive review evidence so AI summaries have balanced sentiment signals.",
        evidence_required=("customer_list_or_review_gap", "review_policy"),
        evidence_after_required=("published_positive_review_urls", "review_authenticity_log"),
        risk=0.55,
        cost=2.0,
        time_delay=45,
        owner_role="customer success lead",
        approval_required=True,
        artifacts=("positive review",),
    ),
    ActionCatalogItem(
        action_id="review_response_snippets",
        name="Review response snippets",
        package_type="reputation",
        failure_type="review_signal_gap",
        related_failure_types=("negative_source_risk",),
        target_metric="narrative_quality",
        expected_mechanism="Answer reviews with factual, non-defensive responses that clarify product fit, support quality, and resolved issues.",
        evidence_required=("review_snapshot", "approved_response_policy"),
        evidence_after_required=("published_review_responses", "review_sentiment_snapshot"),
        risk=0.5,
        cost=1.5,
        time_delay=30,
        owner_role="customer success lead",
        approval_required=True,
        artifacts=("review response",),
    ),
)


def build_action_catalog() -> tuple[ActionCatalogItem, ...]:
    return ACTION_CATALOG


def get_action_catalog() -> tuple[ActionCatalogItem, ...]:
    return ACTION_CATALOG


def list_actions() -> list[ActionCatalogItem]:
    return list(ACTION_CATALOG)


def catalog_by_id(catalog: Iterable[ActionCatalogItem] | None = None) -> dict[str, ActionCatalogItem]:
    return {item.action_id: item for item in (catalog or ACTION_CATALOG)}


def get_action(action_id: str, catalog: Iterable[ActionCatalogItem] | None = None) -> ActionCatalogItem:
    try:
        return catalog_by_id(catalog)[action_id]
    except KeyError as exc:
        raise KeyError(f"unknown action_id: {action_id}") from exc


def find_actions_by_failure_type(
    failure_type: str,
    catalog: Iterable[ActionCatalogItem] | None = None,
) -> list[ActionCatalogItem]:
    return [item for item in (catalog or ACTION_CATALOG) if item.matches_failure_type(failure_type)]


def actions_for_failure_type(
    failure_type: str,
    catalog: Iterable[ActionCatalogItem] | None = None,
) -> list[ActionCatalogItem]:
    return find_actions_by_failure_type(failure_type, catalog)


def find_actions_by_target_metric(
    target_metric: str,
    catalog: Iterable[ActionCatalogItem] | None = None,
) -> list[ActionCatalogItem]:
    return [item for item in (catalog or ACTION_CATALOG) if item.target_metric == target_metric]


def find_actions_by_package(
    package_type: str,
    catalog: Iterable[ActionCatalogItem] | None = None,
) -> list[ActionCatalogItem]:
    return [item for item in (catalog or ACTION_CATALOG) if item.package_type == package_type]


def filter_actions(
    *,
    failure_type: str | None = None,
    target_metric: str | None = None,
    package_type: str | None = None,
    catalog: Iterable[ActionCatalogItem] | None = None,
) -> list[ActionCatalogItem]:
    actions = list(catalog or ACTION_CATALOG)
    if failure_type:
        actions = [item for item in actions if item.matches_failure_type(failure_type)]
    if target_metric:
        actions = [item for item in actions if item.target_metric == target_metric]
    if package_type:
        actions = [item for item in actions if item.package_type == package_type]
    return actions


def catalog_summary(catalog: Iterable[ActionCatalogItem] | None = None) -> dict[str, int]:
    summary = {"total": 0}
    for item in catalog or ACTION_CATALOG:
        summary["total"] += 1
        summary[item.package_type] = summary.get(item.package_type, 0) + 1
        summary[item.failure_type] = summary.get(item.failure_type, 0) + 1
    return summary


def validate_catalog(catalog: Sequence[ActionCatalogItem] | None = None) -> None:
    items = tuple(catalog or ACTION_CATALOG)
    seen: set[str] = set()
    for item in items:
        if item.action_id in seen:
            raise ValueError(f"duplicate action_id: {item.action_id}")
        seen.add(item.action_id)
        required_fields: Mapping[str, object] = {
            "failure_type": item.failure_type,
            "target_metric": item.target_metric,
            "expected_mechanism": item.expected_mechanism,
            "evidence_required": item.evidence_required,
            "evidence_after_required": item.evidence_after_required,
            "owner_role": item.owner_role,
            "package_type": item.package_type,
        }
        missing = [field for field, value in required_fields.items() if not value]
        if missing:
            raise ValueError(f"{item.action_id} missing required catalog fields: {', '.join(missing)}")
        if item.risk < 0 or item.cost <= 0 or item.time_delay <= 0:
            raise ValueError(f"{item.action_id} has invalid risk, cost, or time_delay")


validate_catalog()
