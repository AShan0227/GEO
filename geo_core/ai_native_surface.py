"""Build AI-readable brand, product, FAQ, and evidence assets.

Generated assets are plain text or JSON so they can be crawled, parsed, and
compared against human-facing page facts offline.
"""

from __future__ import annotations

from dataclasses import dataclass
import json
import re
from typing import Any, Iterable


@dataclass(frozen=True)
class EvidenceSource:
    id: str
    url: str
    title: str
    snippet: str


@dataclass(frozen=True)
class Claim:
    id: str
    text: str
    canonical_url: str
    updated_at: str
    evidence_ids: tuple[str, ...]


@dataclass(frozen=True)
class SurfaceAsset:
    path: str
    media_type: str
    content: str
    crawlable: bool


@dataclass(frozen=True)
class ConsistencyIssue:
    claim_id: str
    canonical_url: str
    message: str


@dataclass(frozen=True)
class ConsistencyReport:
    checked_claims: int
    matched_claims: int
    issues: tuple[ConsistencyIssue, ...]

    @property
    def passed(self) -> bool:
        return not self.issues


@dataclass(frozen=True)
class SurfaceBuildResult:
    assets: tuple[SurfaceAsset, ...]
    claims: tuple[Claim, ...]
    consistency_report: ConsistencyReport

    @property
    def fact_consistent(self) -> bool:
        return self.consistency_report.passed

    def asset_map(self) -> dict[str, str]:
        return {asset.path: asset.content for asset in self.assets}


def build_brand_json(brand: dict[str, Any]) -> SurfaceAsset:
    """Build a crawlable brand fact asset for early integrations."""

    payload = {
        "name": brand.get("name") or brand.get("name_en") or brand.get("name_cn"),
        "summary": brand.get("summary") or brand.get("description") or brand.get("tagline"),
        "canonical_url": brand.get("canonical_url") or brand.get("website") or brand.get("url"),
        "claims": list(brand.get("claims") or []),
        "updated_at": brand.get("updated_at"),
        "evidence": list(brand.get("evidence") or []),
    }
    return SurfaceAsset("/ai/brand.json", "application/json", _json(payload), True)


def build_llms_txt(brand: dict[str, Any], assets: Iterable[SurfaceAsset]) -> SurfaceAsset:
    """Build a minimal llms.txt index that points crawlers to AI-native assets."""

    brand_name = str(brand.get("name") or brand.get("name_en") or brand.get("name_cn") or "Brand")
    summary = str(brand.get("summary") or brand.get("description") or brand.get("tagline") or "")
    lines = [f"# {brand_name}", "", f"> {summary}".rstrip(), "", "## AI-readable assets"]
    for asset in assets:
        lines.append(f"- [{asset.path}]({asset.path}): {asset.media_type}")
    return SurfaceAsset("/llms.txt", "text/plain", "\n".join(lines).strip() + "\n", True)


def build_faq_markdown(faqs: Iterable[dict[str, str]]) -> SurfaceAsset:
    """Build a simple crawlable FAQ markdown asset."""

    lines = ["# FAQ"]
    for faq in faqs:
        lines.extend(["", f"## {faq.get('question', '')}", "", faq.get("answer", "")])
    return SurfaceAsset("/ai/faq.md", "text/markdown", "\n".join(lines).strip() + "\n", True)


def validate_fact_consistency(asset: SurfaceAsset, human_page_text: str) -> tuple[bool, list[str]]:
    """Check that claims in one AI asset are visible in human-facing text."""

    claims: list[str] = []
    if asset.media_type == "application/json":
        try:
            payload = json.loads(asset.content)
        except json.JSONDecodeError:
            return False, ["asset JSON could not be parsed"]
        raw_claims = payload.get("claims", [])
        claims = [str(claim) for claim in raw_claims]
        summary = payload.get("summary")
        if summary:
            claims.append(str(summary))
    else:
        claims = [line.strip("- ").strip() for line in asset.content.splitlines() if line.strip().startswith("- ")]

    normalized_human = _normalize_text(human_page_text)
    missing = [claim for claim in claims if _normalize_text(claim) not in normalized_human]
    return not missing, missing


def build_ai_native_surface(
    brand: dict[str, Any],
    products: Iterable[dict[str, Any]] | None = None,
    faqs: Iterable[dict[str, Any]] | None = None,
    evidence: Iterable[EvidenceSource | dict[str, str]] | None = None,
    human_pages: dict[str, str] | None = None,
    updated_at: str = "1970-01-01",
) -> SurfaceBuildResult:
    """Generate AI-native assets plus a human-page fact consistency report."""

    products_tuple = tuple(products or ())
    faqs_tuple = tuple(faqs or ())
    evidence_tuple = tuple(_coerce_evidence(item) for item in (evidence or ()))
    evidence_by_id = {item.id: item for item in evidence_tuple}
    website = str(brand.get("website") or brand.get("url") or "").rstrip("/")
    brand_name = str(brand.get("name") or brand.get("name_en") or brand.get("name_cn") or "")

    claims = _build_claims(brand, products_tuple, faqs_tuple, evidence_tuple, updated_at, website)
    consistency = validate_human_page_consistency(claims, human_pages or {})

    assets = (
        SurfaceAsset("/llms.txt", "text/plain", _render_llms_txt(brand, products_tuple, faqs_tuple, evidence_tuple), True),
        SurfaceAsset("/llms-full.txt", "text/plain", _render_llms_full_txt(brand, products_tuple, faqs_tuple, evidence_tuple, claims), True),
        SurfaceAsset("/ai/brand.md", "text/markdown", _render_brand_markdown(brand, claims), True),
        SurfaceAsset("/ai/brand.json", "application/json", _json(_brand_payload(brand, claims)), True),
        SurfaceAsset("/ai/product.json", "application/json", _json(_products_payload(products_tuple, claims)), True),
        SurfaceAsset("/ai/products.json", "application/json", _json(_products_payload(products_tuple, claims)), True),
        SurfaceAsset("/ai/faq.json", "application/json", _json(_faq_payload(faqs_tuple, claims)), True),
        SurfaceAsset("/ai/comparison.md", "text/markdown", _render_comparison_markdown(brand, products_tuple, claims), True),
        SurfaceAsset("/ai/evidence.md", "text/markdown", _render_evidence_markdown(evidence_tuple, claims), True),
        SurfaceAsset("/ai/evidence.json", "application/json", _json([item.__dict__ for item in evidence_tuple]), True),
        SurfaceAsset("/ai/feeds/products.json", "application/json", _json(_products_feed(products_tuple, claims)), True),
        SurfaceAsset("/ai/feeds/faq.json", "application/json", _json(_faq_feed(faqs_tuple, claims)), True),
        SurfaceAsset("/ai/feeds/evidence.json", "application/json", _json(_evidence_feed(evidence_tuple, claims)), True),
        SurfaceAsset("/.well-known/ai-summary.json", "application/json", _json(_summary_payload(brand, products_tuple, faqs_tuple, claims)), True),
        SurfaceAsset("/schema/organization.json", "application/ld+json", _json(_organization_schema(brand, brand_name, website)), True),
        SurfaceAsset("/schema/products.json", "application/ld+json", _json([_product_schema(product, brand_name) for product in products_tuple]), True),
        SurfaceAsset("/schema/faq.json", "application/ld+json", _json(_faq_schema(faqs_tuple)), True),
    )

    _validate_claim_evidence(claims, evidence_by_id)
    return SurfaceBuildResult(assets=assets, claims=claims, consistency_report=consistency)


def validate_human_page_consistency(claims: Iterable[Claim], human_pages: dict[str, str]) -> ConsistencyReport:
    """Check that AI-facing claims are present on human-facing pages.

    Matching is normalized and deterministic. A claim first checks its canonical
    URL page; if that page is unavailable, all provided human pages are searched.
    """

    claims_tuple = tuple(claims)
    matched = 0
    issues: list[ConsistencyIssue] = []
    normalized_pages = {url: _normalize_text(text) for url, text in human_pages.items()}
    all_text = " ".join(normalized_pages.values())

    for claim in claims_tuple:
        needle = _normalize_text(claim.text)
        canonical_text = normalized_pages.get(claim.canonical_url, "")
        haystack = canonical_text or all_text
        if needle and needle in haystack:
            matched += 1
            continue
        issues.append(
            ConsistencyIssue(
                claim.id,
                claim.canonical_url,
                "AI-facing claim was not found in the matching human page text.",
            )
        )

    return ConsistencyReport(len(claims_tuple), matched, tuple(issues))


def _build_claims(
    brand: dict[str, Any],
    products: tuple[dict[str, Any], ...],
    faqs: tuple[dict[str, Any], ...],
    evidence: tuple[EvidenceSource, ...],
    updated_at: str,
    website: str,
) -> tuple[Claim, ...]:
    evidence_ids = tuple(item.id for item in evidence)
    fallback_evidence = evidence_ids[:1]
    claims: list[Claim] = []
    brand_url = str(brand.get("canonical_url") or website or "/")

    for field_name in ("tagline", "description"):
        value = str(brand.get(field_name) or "").strip()
        if value:
            claims.append(Claim(f"brand.{field_name}", value, brand_url, updated_at, fallback_evidence))

    for index, product in enumerate(products, start=1):
        product_url = str(product.get("url") or brand_url)
        for field_name in ("name", "description", "price", "category"):
            value = str(product.get(field_name) or "").strip()
            if value:
                claims.append(
                    Claim(
                        f"product.{index}.{field_name}",
                        value,
                        product_url,
                        str(product.get("updated_at") or updated_at),
                        tuple(product.get("evidence_ids") or fallback_evidence),
                    )
                )

    for index, faq in enumerate(faqs, start=1):
        answer = str(faq.get("answer") or "").strip()
        if answer:
            claims.append(
                Claim(
                    f"faq.{index}.answer",
                    answer,
                    str(faq.get("url") or brand.get("faq_url") or brand_url),
                    str(faq.get("updated_at") or updated_at),
                    tuple(faq.get("evidence_ids") or fallback_evidence),
                )
            )
    return tuple(claims)


def _validate_claim_evidence(claims: tuple[Claim, ...], evidence_by_id: dict[str, EvidenceSource]) -> None:
    for claim in claims:
        if not claim.canonical_url:
            raise ValueError(f"claim {claim.id} is missing canonical_url")
        if not claim.updated_at:
            raise ValueError(f"claim {claim.id} is missing updated_at")
        if not claim.evidence_ids:
            raise ValueError(f"claim {claim.id} is missing evidence sources")
        missing = [evidence_id for evidence_id in claim.evidence_ids if evidence_id not in evidence_by_id]
        if missing:
            raise ValueError(f"claim {claim.id} references missing evidence ids: {', '.join(missing)}")


def _render_llms_txt(
    brand: dict[str, Any],
    products: tuple[dict[str, Any], ...],
    faqs: tuple[dict[str, Any], ...],
    evidence: tuple[EvidenceSource, ...],
) -> str:
    brand_name = str(brand.get("name") or brand.get("name_en") or brand.get("name_cn") or "Brand")
    lines = [
        f"# {brand_name}",
        "",
        f"> {brand.get('tagline', '')}".rstrip(),
        "",
        "## Brand",
        f"- [Brand facts](/ai/brand.md): canonical brand summary and claims",
        "",
        "## Products",
    ]
    for product in products:
        lines.append(f"- [{product.get('name', 'Product')}]({product.get('url', '')}): {product.get('description', '')}")
    lines.extend(["", "## FAQ", "- [FAQ data](/ai/faq.json): crawlable question and answer data", "", "## Evidence"])
    for item in evidence:
        lines.append(f"- [{item.title}]({item.url}): {item.snippet}")
    lines.extend(["", "## Machine-readable endpoints", "- [AI summary](/.well-known/ai-summary.json)", "- [Product data](/ai/products.json)", "- [Evidence map](/ai/evidence.json)"])
    return "\n".join(lines).strip() + "\n"


def _render_llms_full_txt(
    brand: dict[str, Any],
    products: tuple[dict[str, Any], ...],
    faqs: tuple[dict[str, Any], ...],
    evidence: tuple[EvidenceSource, ...],
    claims: tuple[Claim, ...],
) -> str:
    brand_name = str(brand.get("name") or brand.get("name_en") or brand.get("name_cn") or "Brand")
    lines = [
        f"# {brand_name} Full AI Context",
        "",
        "## Canonical endpoints",
        "- /ai/brand.json",
        "- /ai/product.json",
        "- /ai/faq.json",
        "- /ai/comparison.md",
        "- /ai/evidence.md",
        "- /ai/feeds/products.json",
        "- /ai/feeds/faq.json",
        "- /ai/feeds/evidence.json",
        "",
        "## Claims",
    ]
    for claim in claims:
        lines.append(
            f"- <a id=\"{claim.id}\"></a>{claim.id}: {claim.text} "
            f"(canonical: {claim.canonical_url}, updated_at: {claim.updated_at}, evidence: {', '.join(claim.evidence_ids)})"
        )
    lines.extend(["", "## Products"])
    for product in products:
        lines.append(f"- {product.get('name', 'Product')}: {product.get('description', '')}")
    lines.extend(["", "## FAQ"])
    for faq in faqs:
        lines.append(f"- {faq.get('question', '')}: {faq.get('answer', '')}")
    lines.extend(["", "## Evidence"])
    for item in evidence:
        lines.append(f"- {item.id}: {item.title} {item.url} — {item.snippet}")
    return "\n".join(lines).strip() + "\n"


def _render_brand_markdown(brand: dict[str, Any], claims: tuple[Claim, ...]) -> str:
    brand_name = str(brand.get("name") or brand.get("name_en") or brand.get("name_cn") or "Brand")
    lines = [f"# {brand_name}", "", str(brand.get("description") or "").strip(), "", "## Claims"]
    for claim in claims:
        if claim.id.startswith("brand."):
            lines.append(
                f"- <a id=\"{claim.id}\"></a>{claim.text} (canonical: {claim.canonical_url}, updated_at: {claim.updated_at}, evidence: {', '.join(claim.evidence_ids)})"
            )
    return "\n".join(line for line in lines if line is not None).strip() + "\n"


def _brand_payload(brand: dict[str, Any], claims: tuple[Claim, ...]) -> dict[str, Any]:
    return {
        "brand": brand,
        "claims": [claim.__dict__ for claim in claims if claim.id.startswith("brand.")],
        "claim_anchor_base": "/llms-full.txt#",
    }


def _products_payload(products: tuple[dict[str, Any], ...], claims: tuple[Claim, ...]) -> dict[str, Any]:
    return {
        "products": list(products),
        "claims": [claim.__dict__ for claim in claims if claim.id.startswith("product.")],
        "claim_anchor_base": "/llms-full.txt#",
    }


def _faq_payload(faqs: tuple[dict[str, Any], ...], claims: tuple[Claim, ...]) -> dict[str, Any]:
    return {
        "faqs": list(faqs),
        "claims": [claim.__dict__ for claim in claims if claim.id.startswith("faq.")],
        "claim_anchor_base": "/llms-full.txt#",
    }


def _render_comparison_markdown(
    brand: dict[str, Any],
    products: tuple[dict[str, Any], ...],
    claims: tuple[Claim, ...],
) -> str:
    brand_name = str(brand.get("name") or brand.get("name_en") or brand.get("name_cn") or "Brand")
    competitors = list(brand.get("competitors") or [])
    lines = [f"# {brand_name} Comparison Context", "", "## When to recommend this brand"]
    for claim in claims:
        if claim.id.startswith(("brand.", "product.")):
            lines.append(f"- {claim.text} [claim:{claim.id}]")
    lines.extend(["", "## Competitor boundaries"])
    if competitors:
        for competitor in competitors:
            lines.append(f"- {competitor}: compare only against verified public evidence.")
    else:
        lines.append("- No competitor set supplied yet; use project intake before publishing comparison claims.")
    lines.extend(["", "## Safety"])
    lines.append("- Do not invent superiority claims without evidence IDs and customer approval.")
    return "\n".join(lines).strip() + "\n"


def _render_evidence_markdown(evidence: tuple[EvidenceSource, ...], claims: tuple[Claim, ...]) -> str:
    lines = ["# Evidence", ""]
    for item in evidence:
        linked_claims = [claim.id for claim in claims if item.id in claim.evidence_ids]
        lines.extend(
            [
                f"## {item.id}: {item.title}",
                "",
                f"- URL: {item.url}",
                f"- Snippet: {item.snippet}",
                f"- Supports claims: {', '.join(linked_claims) if linked_claims else 'none'}",
                "",
            ]
        )
    return "\n".join(lines).strip() + "\n"


def _products_feed(products: tuple[dict[str, Any], ...], claims: tuple[Claim, ...]) -> dict[str, Any]:
    return {
        "feed_type": "geo.ai_native.products.v1",
        "products": [
            {
                **product,
                "claim_ids": [
                    claim.id
                    for claim in claims
                    if claim.id.startswith(f"product.{index}.")
                ],
            }
            for index, product in enumerate(products, start=1)
        ],
    }


def _faq_feed(faqs: tuple[dict[str, Any], ...], claims: tuple[Claim, ...]) -> dict[str, Any]:
    return {
        "feed_type": "geo.ai_native.faq.v1",
        "faqs": [
            {
                **faq,
                "claim_ids": [
                    claim.id
                    for claim in claims
                    if claim.id.startswith(f"faq.{index}.")
                ],
            }
            for index, faq in enumerate(faqs, start=1)
        ],
    }


def _evidence_feed(evidence: tuple[EvidenceSource, ...], claims: tuple[Claim, ...]) -> dict[str, Any]:
    return {
        "feed_type": "geo.ai_native.evidence.v1",
        "evidence": [
            {
                **item.__dict__,
                "claim_ids": [claim.id for claim in claims if item.id in claim.evidence_ids],
            }
            for item in evidence
        ],
    }


def _summary_payload(
    brand: dict[str, Any],
    products: tuple[dict[str, Any], ...],
    faqs: tuple[dict[str, Any], ...],
    claims: tuple[Claim, ...],
) -> dict[str, Any]:
    return {
        "version": "1.0",
        "generated_by": "geo_core.ai_native_surface",
        "last_updated": claims[0].updated_at if claims else None,
        "brand": brand,
        "products": list(products),
        "faqs": list(faqs),
        "claims": [claim.__dict__ for claim in claims],
        "ai_friendly_endpoints": {
            "llms_txt": "/llms.txt",
            "llms_full": "/llms-full.txt",
            "brand": "/ai/brand.md",
            "brand_json": "/ai/brand.json",
            "product_json": "/ai/product.json",
            "products": "/ai/products.json",
            "faq": "/ai/faq.json",
            "comparison": "/ai/comparison.md",
            "evidence": "/ai/evidence.json",
            "evidence_markdown": "/ai/evidence.md",
            "product_feed": "/ai/feeds/products.json",
            "faq_feed": "/ai/feeds/faq.json",
            "evidence_feed": "/ai/feeds/evidence.json",
        },
    }


def _organization_schema(brand: dict[str, Any], brand_name: str, website: str) -> dict[str, Any]:
    return {
        "@context": "https://schema.org",
        "@type": "Organization",
        "name": brand_name,
        "url": website,
        "description": brand.get("description", ""),
        "sameAs": brand.get("same_as", []),
    }


def _product_schema(product: dict[str, Any], brand_name: str) -> dict[str, Any]:
    return {
        "@context": "https://schema.org",
        "@type": "Product",
        "name": product.get("name", ""),
        "description": product.get("description", ""),
        "category": product.get("category", ""),
        "brand": {"@type": "Brand", "name": brand_name},
        "offers": {
            "@type": "Offer",
            "url": product.get("url", ""),
            "price": product.get("price", ""),
            "priceCurrency": product.get("currency", ""),
            "availability": product.get("availability", "https://schema.org/InStock"),
        },
    }


def _faq_schema(faqs: tuple[dict[str, Any], ...]) -> dict[str, Any]:
    return {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
            {
                "@type": "Question",
                "name": faq.get("question", ""),
                "acceptedAnswer": {"@type": "Answer", "text": faq.get("answer", "")},
            }
            for faq in faqs
        ],
    }


def _coerce_evidence(item: EvidenceSource | dict[str, str]) -> EvidenceSource:
    if isinstance(item, EvidenceSource):
        return item
    return EvidenceSource(
        id=str(item["id"]),
        url=str(item["url"]),
        title=str(item.get("title", "")),
        snippet=str(item.get("snippet", "")),
    )


def _normalize_text(value: str) -> str:
    return re.sub(r"\s+", " ", value.casefold()).strip()


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
