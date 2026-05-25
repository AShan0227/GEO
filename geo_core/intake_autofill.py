"""Conversational intake gap detection and evidence-backed autofill helpers."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from html.parser import HTMLParser
import re
from typing import Any, Literal
from urllib.parse import urljoin

from geo_core.customer_intake import INTAKE_FIELDS, IntakeField


FieldBucket = Literal["required", "optional", "auto", "internal"]
AutofillStatus = Literal["verified", "needs_customer_confirmation"]

_SOURCE_TO_BUCKET: dict[str, FieldBucket] = {
    "customer_required": "required",
    "customer_optional": "optional",
    "auto_discoverable": "auto",
    "internal_generated": "internal",
}


@dataclass(frozen=True)
class GapQuestion:
    """A missing customer-facing field turned into an intake question."""

    field_id: str
    bucket: FieldBucket
    label: str
    question: str
    why_needed: str
    priority: int
    examples: tuple[str, ...] = ()


@dataclass(frozen=True)
class AutofillEvidence:
    """Observed page evidence behind one autofill value."""

    source_url: str
    selector: str
    value: str


@dataclass(frozen=True)
class AutofillCandidate:
    """A value inferred from public HTML that remains traceable to evidence."""

    field_id: str
    value: Any
    status: AutofillStatus
    evidence: tuple[AutofillEvidence, ...]


@dataclass(frozen=True)
class WebsiteAutofillResult:
    """Evidence-backed facts extracted from a public official-site snapshot."""

    source_url: str
    title: str | None
    meta_description: str | None
    links: tuple[AutofillEvidence, ...]
    candidates: tuple[AutofillCandidate, ...]

    def as_patch(self) -> dict[str, Any]:
        """Return candidate values as a compact dict for intake drafts."""

        return {candidate.field_id: candidate.value for candidate in self.candidates}


@dataclass(frozen=True)
class OnboardingNextQuestion:
    """The next conversational prompt for brand onboarding."""

    field_id: str | None
    bucket: FieldBucket | None
    prompt: str
    reason: str
    autofill_hint: str | None = None


class _OfficialSiteParser(HTMLParser):
    def __init__(self, base_url: str) -> None:
        super().__init__(convert_charrefs=True)
        self.base_url = base_url
        self.title_parts: list[str] = []
        self.meta_description: str | None = None
        self.og_site_name: str | None = None
        self.canonical_url: str | None = None
        self.links: list[AutofillEvidence] = []
        self._ignored_depth = 0
        self._in_title = False
        self._active_link_href: str | None = None
        self._active_link_text: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        attrs_dict = {key.lower(): value or "" for key, value in attrs}
        if tag in {"script", "style", "noscript", "template", "svg"}:
            self._ignored_depth += 1
            return
        if tag == "title":
            self._in_title = True
        elif tag == "meta":
            name = attrs_dict.get("name", "").lower()
            prop = attrs_dict.get("property", "").lower()
            content = _compact(attrs_dict.get("content", ""))
            if content and name == "description" and not self.meta_description:
                self.meta_description = content
            if content and prop == "og:site_name" and not self.og_site_name:
                self.og_site_name = content
        elif tag == "link" and attrs_dict.get("rel", "").lower() == "canonical" and attrs_dict.get("href"):
            self.canonical_url = urljoin(self.base_url, attrs_dict["href"])
        elif tag == "a" and attrs_dict.get("href"):
            self._flush_active_link()
            self._active_link_href = urljoin(self.base_url, attrs_dict["href"])
            self._active_link_text = []

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag in {"script", "style", "noscript", "template", "svg"} and self._ignored_depth:
            self._ignored_depth -= 1
            return
        if tag == "title":
            self._in_title = False
        elif tag == "a":
            self._flush_active_link()

    def handle_data(self, data: str) -> None:
        if self._ignored_depth:
            return
        compact = _compact(data)
        if not compact:
            return
        if self._in_title:
            self.title_parts.append(compact)
        if self._active_link_href:
            self._active_link_text.append(compact)

    def close(self) -> None:
        super().close()
        self._flush_active_link()

    @property
    def title(self) -> str | None:
        title = _compact(" ".join(self.title_parts))
        return title or None

    def _flush_active_link(self) -> None:
        if not self._active_link_href:
            return
        text = _compact(" ".join(self._active_link_text)) or self._active_link_href
        self.links.append(AutofillEvidence(self.base_url, "a[href]", f"{text} -> {self._active_link_href}"))
        self._active_link_href = None
        self._active_link_text = []


def classify_intake_fields() -> dict[FieldBucket, tuple[IntakeField, ...]]:
    """Group intake fields into onboarding-friendly buckets."""

    buckets: dict[FieldBucket, list[IntakeField]] = {"required": [], "optional": [], "auto": [], "internal": []}
    for field in INTAKE_FIELDS:
        buckets[_SOURCE_TO_BUCKET[field.source]].append(field)
    return {bucket: tuple(fields) for bucket, fields in buckets.items()}


def generate_gap_questions(provided: Mapping[str, Any]) -> tuple[GapQuestion, ...]:
    """Generate ordered questions for missing required and optional customer fields."""

    questions: list[GapQuestion] = []
    priority = 1
    for bucket in ("required", "optional"):
        for field in classify_intake_fields()[bucket]:
            if _is_missing(provided.get(field.field_id)):
                questions.append(
                    GapQuestion(
                        field_id=field.field_id,
                        bucket=bucket,
                        label=field.label,
                        question=field.question,
                        why_needed=field.why_needed,
                        priority=priority,
                        examples=field.examples,
                    )
                )
                priority += 1
    return tuple(questions)


def parse_official_site_html(source_url: str, html: str) -> WebsiteAutofillResult:
    """Extract verifiable autofill candidates from a public official-site HTML snapshot."""

    parser = _OfficialSiteParser(source_url)
    parser.feed(html or "")
    parser.close()

    candidates: list[AutofillCandidate] = []
    public_fact_parts: list[str] = []
    public_fact_evidence: list[AutofillEvidence] = []

    if parser.title:
        evidence = AutofillEvidence(source_url, "title", parser.title)
        public_fact_parts.append(f"官网标题：{parser.title}")
        public_fact_evidence.append(evidence)
        brand_guess = _brand_from_title(parser.title)
        if brand_guess:
            candidates.append(
                AutofillCandidate(
                    "brand_name",
                    brand_guess,
                    "needs_customer_confirmation",
                    (AutofillEvidence(source_url, "title", parser.title),),
                )
            )
    if parser.meta_description:
        evidence = AutofillEvidence(source_url, 'meta[name="description"]', parser.meta_description)
        public_fact_parts.append(f"官网描述：{parser.meta_description}")
        public_fact_evidence.append(evidence)
    if parser.og_site_name:
        public_fact_evidence.append(AutofillEvidence(source_url, 'meta[property="og:site_name"]', parser.og_site_name))
    if parser.canonical_url:
        candidates.append(
            AutofillCandidate(
                "official_site",
                parser.canonical_url,
                "verified",
                (AutofillEvidence(source_url, 'link[rel="canonical"]', parser.canonical_url),),
            )
        )

    if parser.links:
        public_fact_parts.append("官网可见链接：" + "; ".join(link.value for link in parser.links[:5]))
        public_fact_evidence.extend(parser.links[:5])

    if public_fact_parts:
        candidates.append(
            AutofillCandidate(
                "public_facts",
                "\n".join(public_fact_parts),
                "verified",
                tuple(public_fact_evidence),
            )
        )

    return WebsiteAutofillResult(
        source_url=source_url,
        title=parser.title,
        meta_description=parser.meta_description,
        links=tuple(parser.links),
        candidates=tuple(candidates),
    )


def autofill_from_official_site(
    url: str, fetcher: Callable[[str], str] | None = None
) -> WebsiteAutofillResult:
    """Fetch official-site HTML through an injected fetcher and extract autofill candidates."""

    if fetcher is None:
        raise ValueError("autofill_from_official_site requires an injected fetcher; live networking is not implicit.")
    html = fetcher(url)
    return parse_official_site_html(url, html)


def generate_brand_onboarding_next_question(
    provided: Mapping[str, Any], autofill: WebsiteAutofillResult | None = None
) -> OnboardingNextQuestion:
    """Pick the next best conversational intake question."""

    draft = dict(provided)
    autofill_patch = autofill.as_patch() if autofill else {}
    for field_id, value in autofill_patch.items():
        draft.setdefault(field_id, value)

    missing_required = [question for question in generate_gap_questions(draft) if question.bucket == "required"]
    if missing_required:
        question = missing_required[0]
        return OnboardingNextQuestion(
            field_id=question.field_id,
            bucket=question.bucket,
            prompt=question.question,
            reason=question.why_needed,
            autofill_hint=_autofill_hint(question.field_id, autofill),
        )

    confirmable = _first_confirmable_autofill(autofill)
    if confirmable:
        return OnboardingNextQuestion(
            field_id=confirmable.field_id,
            bucket=_bucket_for_field(confirmable.field_id),
            prompt=f"我从官网看到了「{confirmable.value}」。这个可以作为{_label_for_field(confirmable.field_id)}吗？",
            reason="公开页面只能作为可验证初稿，品牌名、卖点和业务边界仍需客户确认。",
            autofill_hint=_format_evidence_hint(confirmable),
        )

    optional_missing = [question for question in generate_gap_questions(draft) if question.bucket == "optional"]
    if optional_missing:
        question = optional_missing[0]
        return OnboardingNextQuestion(
            field_id=question.field_id,
            bucket=question.bucket,
            prompt=question.question,
            reason=question.why_needed,
        )

    return OnboardingNextQuestion(
        field_id=None,
        bucket=None,
        prompt="基础材料已经足够启动 Day 0 baseline。下一步我会把公开事实、竞品引用源和扩展问题池生成可审核初稿。",
        reason="客户必填字段已补齐，剩余信息可通过自动发现和内部采样继续推进。",
    )


def _is_missing(value: Any) -> bool:
    if value is None:
        return True
    if isinstance(value, str):
        return not value.strip()
    if isinstance(value, (list, tuple, set, dict)):
        return not value
    return False


def _compact(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()


def _brand_from_title(title: str) -> str | None:
    candidate = re.split(r"\s+[|-]\s+|\s+–\s+|\s+—\s+", title, maxsplit=1)[0]
    candidate = _compact(candidate)
    return candidate or None


def _first_confirmable_autofill(autofill: WebsiteAutofillResult | None) -> AutofillCandidate | None:
    if not autofill:
        return None
    for candidate in autofill.candidates:
        if candidate.status == "needs_customer_confirmation":
            return candidate
    return None


def _autofill_hint(field_id: str, autofill: WebsiteAutofillResult | None) -> str | None:
    if not autofill:
        return None
    for candidate in autofill.candidates:
        if candidate.field_id == field_id:
            return _format_evidence_hint(candidate)
    return None


def _format_evidence_hint(candidate: AutofillCandidate) -> str | None:
    if not candidate.evidence:
        return None
    first = candidate.evidence[0]
    return f"官网证据：{first.selector} = {first.value}"


def _bucket_for_field(field_id: str) -> FieldBucket | None:
    for field in INTAKE_FIELDS:
        if field.field_id == field_id:
            return _SOURCE_TO_BUCKET[field.source]
    return None


def _label_for_field(field_id: str) -> str:
    for field in INTAKE_FIELDS:
        if field.field_id == field_id:
            return field.label
    return field_id
