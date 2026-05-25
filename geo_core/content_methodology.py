"""AI citation content methodology scoring."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from typing import Any, Mapping


FACTOR_WEIGHTS: dict[str, float] = {
    "real_experience": 0.10,
    "clear_conclusion": 0.09,
    "verifiable_data": 0.12,
    "case_examples": 0.08,
    "comparison_table": 0.07,
    "faq": 0.06,
    "parameters": 0.07,
    "pricing": 0.06,
    "third_party_proof": 0.12,
    "freshness": 0.06,
    "heading_hierarchy": 0.05,
    "short_paragraphs": 0.04,
    "compliance_safety": 0.08,
}


@dataclass(frozen=True)
class ContentSignals:
    real_experience: bool = False
    clear_conclusion: bool = False
    verifiable_data_points: int = 0
    case_count: int = 0
    has_comparison_table: bool = False
    has_faq: bool = False
    parameter_count: int = 0
    has_pricing: bool = False
    third_party_proof_count: int = 0
    updated_at: str | date | None = None
    heading_levels: int = 0
    max_paragraph_words: int | None = None
    compliance_risk_terms: tuple[str, ...] = ()
    risky_claims_count: int = 0


@dataclass(frozen=True)
class ContentMethodologyResult:
    citation_readiness: float
    review_risk: float
    human_required_fields: tuple[str, ...]
    machine_tasks: tuple[str, ...]
    factor_scores: dict[str, float]

    @property
    def citation_readiness_score(self) -> float:
        return self.citation_readiness

    def to_dict(self) -> dict[str, Any]:
        return {
            "citation_readiness": self.citation_readiness,
            "review_risk": self.review_risk,
            "human_required_fields": list(self.human_required_fields),
            "machine_tasks": list(self.machine_tasks),
            "factor_scores": dict(self.factor_scores),
        }


def score_content_methodology(
    signals: ContentSignals | Mapping[str, Any],
    *,
    today: date | str | None = None,
) -> ContentMethodologyResult:
    normalized = _coerce_signals(signals)
    today_date = _parse_date(today) or date.today()
    factor_scores = _factor_scores(normalized, today_date)

    raw_readiness = sum(factor_scores[name] * FACTOR_WEIGHTS[name] for name in FACTOR_WEIGHTS)
    review_risk = _review_risk(factor_scores)
    citation_readiness = _clamp01(raw_readiness * (1.0 - review_risk * 0.25))

    return ContentMethodologyResult(
        citation_readiness=round(citation_readiness, 4),
        review_risk=round(review_risk, 4),
        human_required_fields=_human_required_fields(factor_scores),
        machine_tasks=_machine_tasks(factor_scores),
        factor_scores={name: round(value, 4) for name, value in factor_scores.items()},
    )


def evaluate_content(
    signals: ContentSignals | Mapping[str, Any],
    *,
    today: date | str | None = None,
) -> ContentMethodologyResult:
    return score_content_methodology(signals, today=today)


def assess_content(
    signals: ContentSignals | Mapping[str, Any],
    *,
    today: date | str | None = None,
) -> ContentMethodologyResult:
    return score_content_methodology(signals, today=today)


def _factor_scores(signals: ContentSignals, today: date) -> dict[str, float]:
    return {
        "real_experience": 1.0 if signals.real_experience else 0.0,
        "clear_conclusion": 1.0 if signals.clear_conclusion else 0.0,
        "verifiable_data": _ratio(signals.verifiable_data_points, 3),
        "case_examples": _ratio(signals.case_count, 2),
        "comparison_table": 1.0 if signals.has_comparison_table else 0.0,
        "faq": 1.0 if signals.has_faq else 0.0,
        "parameters": _ratio(signals.parameter_count, 5),
        "pricing": 1.0 if signals.has_pricing else 0.0,
        "third_party_proof": _ratio(signals.third_party_proof_count, 3),
        "freshness": _freshness_score(signals.updated_at, today),
        "heading_hierarchy": _heading_score(signals.heading_levels),
        "short_paragraphs": _paragraph_score(signals.max_paragraph_words),
        "compliance_safety": _compliance_score(signals.compliance_risk_terms, signals.risky_claims_count),
    }


def _review_risk(scores: Mapping[str, float]) -> float:
    missing_human = sum(
        1
        for name in (
            "real_experience",
            "verifiable_data",
            "case_examples",
            "pricing",
            "third_party_proof",
            "freshness",
        )
        if scores[name] < 0.67
    )
    risk = (
        0.25 * (1.0 - scores["compliance_safety"])
        + 0.25 * (missing_human / 6)
        + 0.15 * (1.0 - scores["third_party_proof"])
        + 0.10 * (1.0 - scores["freshness"])
        + 0.10 * (1.0 - scores["verifiable_data"])
        + 0.10 * (1.0 - scores["case_examples"])
        + 0.05 * (1.0 - scores["clear_conclusion"])
    )
    return _clamp01(risk)


def _human_required_fields(scores: Mapping[str, float]) -> tuple[str, ...]:
    fields: list[str] = []
    if scores["real_experience"] < 1.0:
        fields.append("real_experience")
    if scores["clear_conclusion"] < 1.0:
        fields.append("approved_conclusion")
    if scores["verifiable_data"] < 0.67:
        fields.append("verifiable_data")
    if scores["case_examples"] < 0.5:
        fields.append("case_examples")
    if scores["pricing"] < 1.0:
        fields.append("pricing_confirmation")
    if scores["third_party_proof"] < 0.67:
        fields.append("third_party_proof")
    if scores["freshness"] < 0.7:
        fields.append("latest_update_date")
    if scores["compliance_safety"] < 1.0:
        fields.append("compliance_review")
    return tuple(fields)


def _machine_tasks(scores: Mapping[str, float]) -> tuple[str, ...]:
    tasks: list[str] = []
    if scores["clear_conclusion"] < 1.0:
        tasks.append("draft_clear_conclusion")
    if scores["verifiable_data"] < 0.67:
        tasks.append("extract_verifiable_data_points")
    if scores["comparison_table"] < 1.0:
        tasks.append("build_comparison_table")
    if scores["faq"] < 1.0:
        tasks.append("add_faq_section")
    if scores["parameters"] < 0.8:
        tasks.append("normalize_parameter_table")
    if scores["pricing"] < 1.0:
        tasks.append("add_pricing_block")
    if scores["third_party_proof"] < 0.67:
        tasks.append("append_third_party_citation_placeholders")
    if scores["freshness"] < 0.7:
        tasks.append("insert_or_refresh_updated_at")
    if scores["heading_hierarchy"] < 1.0:
        tasks.append("normalize_heading_hierarchy")
    if scores["short_paragraphs"] < 1.0:
        tasks.append("split_long_paragraphs")
    if scores["compliance_safety"] < 1.0:
        tasks.append("flag_compliance_claims")
    return tuple(tasks)


def _coerce_signals(signals: ContentSignals | Mapping[str, Any]) -> ContentSignals:
    if isinstance(signals, ContentSignals):
        return signals
    return ContentSignals(
        real_experience=_bool(_first(signals, "real_experience", "firsthand_experience", "has_real_experience")),
        clear_conclusion=_bool(_first(signals, "clear_conclusion", "explicit_conclusion", "has_clear_conclusion")),
        verifiable_data_points=_count(_first(signals, "verifiable_data_points", "data_points", "verifiable_data")),
        case_count=_count(_first(signals, "case_count", "cases", "case_studies")),
        has_comparison_table=_bool(_first(signals, "has_comparison_table", "comparison_table")),
        has_faq=_bool(_first(signals, "has_faq", "faq")),
        parameter_count=_count(_first(signals, "parameter_count", "parameters", "spec_parameters")),
        has_pricing=_bool(_first(signals, "has_pricing", "pricing", "price")),
        third_party_proof_count=_count(
            _first(signals, "third_party_proof_count", "third_party_sources", "authoritative_citations")
        ),
        updated_at=_first(signals, "updated_at", "last_updated", "freshness_date"),
        heading_levels=_heading_levels(signals),
        max_paragraph_words=_paragraph_words(signals),
        compliance_risk_terms=_terms(_first(signals, "compliance_risk_terms", "risk_terms")),
        risky_claims_count=_count(_first(signals, "risky_claims_count", "risky_claims")),
    )


def _first(mapping: Mapping[str, Any], *names: str) -> Any:
    for name in names:
        if name in mapping:
            return mapping[name]
    return None


def _count(value: Any) -> int:
    if value is None:
        return 0
    if isinstance(value, bool):
        return 3 if value else 0
    if isinstance(value, int):
        return max(0, value)
    if isinstance(value, float):
        return max(0, int(value))
    if isinstance(value, (list, tuple, set, dict)):
        return len(value)
    return 1 if str(value).strip() else 0


def _bool(value: Any) -> bool:
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "y", "present", "ok"}
    return bool(value)


def _terms(value: Any) -> tuple[str, ...]:
    if value is None:
        return ()
    if isinstance(value, str):
        return (value,) if value.strip() else ()
    if isinstance(value, Mapping):
        return tuple(str(key) for key in value)
    if isinstance(value, (list, tuple, set)):
        return tuple(str(item) for item in value if str(item).strip())
    return (str(value),)


def _heading_levels(signals: Mapping[str, Any]) -> int:
    explicit = _first(signals, "heading_levels", "title_hierarchy_depth")
    if explicit is not None:
        return _count(explicit)
    if _bool(_first(signals, "has_heading_hierarchy", "heading_hierarchy")):
        return 2
    return 0


def _paragraph_words(signals: Mapping[str, Any]) -> int | None:
    explicit = _first(signals, "max_paragraph_words", "paragraph_word_max")
    if explicit is not None:
        return _count(explicit)
    short = _first(signals, "short_paragraphs", "has_short_paragraphs")
    if short is None:
        return None
    return 60 if _bool(short) else 160


def _ratio(count: int, target: int) -> float:
    if target <= 0:
        return 0.0
    return _clamp01(count / target)


def _freshness_score(value: str | date | None, today: date) -> float:
    parsed = _parse_date(value)
    if not parsed:
        return 0.0
    age_days = (today - parsed).days
    if age_days < 0:
        return 0.8
    if age_days <= 180:
        return 1.0
    if age_days <= 365:
        return 0.7
    if age_days <= 730:
        return 0.4
    return 0.0


def _heading_score(levels: int) -> float:
    if levels >= 3:
        return 1.0
    if levels == 2:
        return 0.8
    if levels == 1:
        return 0.4
    return 0.0


def _paragraph_score(max_words: int | None) -> float:
    if max_words is None:
        return 0.0
    if max_words <= 80:
        return 1.0
    if max_words <= 120:
        return 0.6
    return 0.0


def _compliance_score(terms: tuple[str, ...], risky_claims_count: int) -> float:
    penalty_count = len(terms) + risky_claims_count
    return _clamp01(1.0 - min(penalty_count, 4) / 4)


def _parse_date(value: date | str | None) -> date | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = str(value).strip()
    if not text:
        return None
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%Y-%m", "%Y/%m"):
        try:
            parsed = datetime.strptime(text, fmt)
            return parsed.date()
        except ValueError:
            continue
    try:
        return datetime.fromisoformat(text).date()
    except ValueError:
        return None


def _clamp01(value: float) -> float:
    return max(0.0, min(1.0, value))
