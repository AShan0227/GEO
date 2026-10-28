"""Narrative quality scoring for AI answers."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from typing import Any

from .models import BrandFact, EvidenceBundle, EvidenceSpan, FactError, NarrativeScore, RawAnswer, RiskTerm
from .ranking_lab import NEGATIVE_TERMS, POSITIVE_TERMS


RISK_TERMS = ("保证", "100%", "绝对", "治愈", "稳赚", "无风险", "guaranteed", "cure", "risk-free")
OUTDATED_TERMS = ("曾经", "旧版", "已停产", "过时", "deprecated", "old version")
NEGATIVE_QUALITY_TERMS = (*NEGATIVE_TERMS, "not recommend", "not recommended", "do not recommend", "unreliable")
SENTENCE_RE = re.compile(r"[^.!?。！？\n]+(?:[.!?。！？]+|$)", re.MULTILINE)
YEAR_RE = re.compile(r"\b(19\d{2}|20\d{2})\b")


def _answer_text(answer: RawAnswer | str) -> str:
    return answer.text if isinstance(answer, RawAnswer) else answer


def _answer_id(answer: RawAnswer | str) -> str:
    return answer.answer_id if isinstance(answer, RawAnswer) else "raw_answer"


def _normalise_brand_names(brand_names: list[str] | tuple[str, ...] | str, aliases: Sequence[str]) -> tuple[str, ...]:
    if isinstance(brand_names, str):
        names = (brand_names,)
    else:
        names = tuple(brand_names)
    return tuple(name for name in (*names, *aliases) if name)


def _sentence_spans(text: str) -> list[EvidenceSpan]:
    spans: list[EvidenceSpan] = []
    for match in SENTENCE_RE.finditer(text):
        raw = match.group(0)
        sentence = raw.strip()
        if not sentence:
            continue
        leading_ws = len(raw) - len(raw.lstrip())
        start = match.start() + leading_ws
        spans.append(EvidenceSpan(text=sentence, start=start, end=start + len(sentence)))
    if not spans and text.strip():
        clean = text.strip()
        start = text.index(clean)
        spans.append(EvidenceSpan(text=clean, start=start, end=start + len(clean)))
    return spans


def _contains_any(text: str, terms: Sequence[str]) -> str | None:
    lower = text.lower()
    for term in terms:
        if term.lower() in lower:
            return term
    return None


def _mentions_brand(text: str, brand_names: Sequence[str]) -> bool:
    lower = text.lower()
    return any(name.lower() in lower for name in brand_names)


def _normalise_fact(key: str, value: Any) -> BrandFact:
    if isinstance(value, BrandFact):
        return value
    if isinstance(value, Mapping):
        expected = str(value.get("value") or value.get("expected") or "")
        accepted = tuple(str(v) for v in value.get("accepted_values", ()))
        rejected = tuple(str(v) for v in value.get("rejected_values", value.get("incorrect_values", ())))
        outdated = tuple(str(v) for v in value.get("outdated_values", ()))
        return BrandFact(key=key, value=expected, accepted_values=accepted, rejected_values=rejected, outdated_values=outdated)
    return BrandFact(key=key, value=str(value))


def _normalise_facts(facts: Mapping[str, Any] | Sequence[BrandFact] | None) -> list[BrandFact]:
    if facts is None:
        return []
    if isinstance(facts, Mapping):
        return [_normalise_fact(str(key), value) for key, value in facts.items()]
    return [_normalise_fact(fact.key, fact) for fact in facts]


def _fact_aliases(fact: BrandFact) -> tuple[str, ...]:
    key = fact.key.lower()
    aliases = {key, key.replace("_", " "), key.replace("-", " ")}
    if "founded" in key:
        aliases.update({"founded", "founded in", "成立", "创立"})
    if "headquarter" in key or "hq" in key:
        aliases.update({"headquartered", "headquarters", "based in", "总部"})
    return tuple(alias for alias in aliases if alias)


def _value_span(sentence: EvidenceSpan, value: str) -> EvidenceSpan:
    if value:
        index = sentence.text.lower().find(value.lower())
        if index >= 0:
            start = sentence.start + index
            return EvidenceSpan(text=sentence.text[index : index + len(value)], start=start, end=start + len(value))
    return sentence


def _observed_value_for_fact(sentence: str, fact: BrandFact) -> str | None:
    if "year" in fact.key.lower() or "founded" in fact.key.lower():
        match = YEAR_RE.search(sentence)
        return match.group(1) if match else None
    return None


def _fact_errors(sentences: list[EvidenceSpan], facts: list[BrandFact]) -> tuple[list[FactError], list[FactError]]:
    errors: list[FactError] = []
    outdated: list[FactError] = []
    for sentence in sentences:
        lower = sentence.text.lower()
        for fact in facts:
            accepted_values = {value for value in (fact.value, *fact.accepted_values) if value}
            mentions_key = any(alias.lower() in lower for alias in _fact_aliases(fact))

            for bad_value in fact.rejected_values:
                if bad_value and bad_value.lower() in lower:
                    errors.append(FactError(fact.key, fact.value, bad_value, _value_span(sentence, bad_value)))

            for old_value in fact.outdated_values:
                if old_value and old_value.lower() in lower:
                    outdated.append(FactError(fact.key, fact.value, old_value, _value_span(sentence, old_value), "outdated_fact"))

            if mentions_key and accepted_values and not any(value.lower() in lower for value in accepted_values):
                observed = _observed_value_for_fact(sentence.text, fact)
                if observed:
                    errors.append(FactError(fact.key, fact.value, observed, _value_span(sentence, observed)))
    return _dedupe_errors(errors), _dedupe_errors(outdated)


def _dedupe_errors(errors: list[FactError]) -> list[FactError]:
    seen: set[tuple[str, str, int, str]] = set()
    deduped: list[FactError] = []
    for error in errors:
        key = (error.fact_key, error.observed_value, error.evidence.start, error.error_type)
        if key not in seen:
            seen.add(key)
            deduped.append(error)
    return deduped


def score_narrative(
    answer: RawAnswer | str,
    brand_names: list[str] | tuple[str, ...] | str,
    *,
    expected_claims: list[str] | None = None,
    forbidden_claims: list[str] | None = None,
    brand_facts: Mapping[str, Any] | Sequence[BrandFact] | None = None,
    aliases: Sequence[str] = (),
) -> NarrativeScore:
    text = _answer_text(answer)
    lower = text.lower()
    brand_names = _normalise_brand_names(brand_names, aliases)
    sentences = _sentence_spans(text)
    mention_spans = [span for span in sentences if _mentions_brand(span.text, brand_names)]

    positive_spans: list[EvidenceSpan] = []
    negative_spans: list[EvidenceSpan] = []
    neutral_spans: list[EvidenceSpan] = []
    risk_spans: list[RiskTerm] = []

    for span in mention_spans:
        positive_term = _contains_any(span.text, POSITIVE_TERMS)
        negative_term = _contains_any(span.text, NEGATIVE_QUALITY_TERMS)
        if negative_term:
            negative_spans.append(span)
            risk_spans.append(RiskTerm(negative_term, "negative_mention", span))
        elif positive_term:
            positive_spans.append(span)
        else:
            neutral_spans.append(span)

    risk_terms = [term for term in RISK_TERMS if term.lower() in lower]
    for term in risk_terms:
        index = lower.find(term.lower())
        if index >= 0:
            risk_spans.append(RiskTerm(term, "risk_term", EvidenceSpan(text[index : index + len(term)], index, index + len(term))))

    expected_claims = expected_claims or []
    forbidden_claims = forbidden_claims or []
    core_hits = sum(1 for claim in expected_claims if claim.lower() in lower)
    forbidden_errors: list[FactError] = []
    for claim in forbidden_claims:
        index = lower.find(claim.lower())
        if index >= 0:
            span = EvidenceSpan(text[index : index + len(claim)], index, index + len(claim))
            forbidden_errors.append(FactError("forbidden_claim", "not present", claim, span))

    facts = _normalise_facts(brand_facts)
    detected_errors, outdated_errors = _fact_errors(mention_spans or sentences, facts)
    fact_errors = [*forbidden_errors, *detected_errors]

    outdated_term_errors: list[FactError] = []
    for term in OUTDATED_TERMS:
        index = lower.find(term.lower())
        if index >= 0:
            span = EvidenceSpan(text[index : index + len(term)], index, index + len(term))
            outdated_term_errors.append(FactError("outdated_term", "current information", term, span, "outdated_fact"))
    outdated_errors = [*outdated_errors, *outdated_term_errors]

    for error in [*fact_errors, *outdated_errors]:
        risk_spans.append(RiskTerm(error.observed_value, error.error_type, error.evidence))

    evidence = EvidenceBundle(
        evidence_types=["raw_answer"],
        source_ids=[_answer_id(answer)],
        spans=[EvidenceSpan(text=text[:240], start=0, end=min(len(text), 240))] if text else [],
        confidence=0.8 if text else 0.0,
        generated_by="narrative_quality_v1",
    )
    return NarrativeScore(
        positive_recommendation=bool(positive_spans),
        negative_mention=bool(negative_spans),
        fact_error_count=len(fact_errors),
        outdated_count=len(outdated_errors),
        core_claim_hits=core_hits,
        risk_terms=risk_terms,
        evidence=evidence,
        positive_recommendations=positive_spans,
        negative_mentions=negative_spans,
        neutral_mentions=neutral_spans,
        fact_errors=fact_errors,
        outdated_mentions=outdated_errors,
        risk_spans=risk_spans,
        recommendation_share_eligible_count=len(positive_spans),
    )


def is_recommendation_share_eligible(
    answer: RawAnswer | str,
    brand_names: list[str] | tuple[str, ...] | str,
    *,
    aliases: Sequence[str] = (),
) -> bool:
    score = score_narrative(answer, brand_names, aliases=aliases)
    return score.recommendation_share_eligible_count > 0 and not score.negative_mention
