"""Query planning and sampling protocol for AI brand measurement."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal, Mapping, Sequence


QuestionType = Literal["brand_mind", "conversion", "risk_defense", "general"]
SamplingMode = Literal["api", "ui", "search", "manual"]

QUESTION_TYPES: tuple[QuestionType, ...] = (
    "brand_mind",
    "conversion",
    "risk_defense",
    "general",
)
VALID_SAMPLING_MODES: tuple[SamplingMode, ...] = ("api", "ui", "search", "manual")
DEFAULT_CADENCE_DAYS = (0, 7, 14, 30)
DEFAULT_MIN_ROUNDS_PER_QUERY_PLATFORM = 3

DEFAULT_PLATFORM_PRIORITIES: dict[str, float] = {
    "chatgpt": 1.0,
    "perplexity": 0.9,
    "google_ai_overviews": 0.85,
    "deepseek": 0.8,
    "doubao": 0.75,
}

COMPONENT_IMPORTANCE: dict[str, float] = {
    "brand_mind_value": 0.30,
    "conversion_value": 0.35,
    "risk_defense_value": 0.25,
    "boss_attention": 0.10,
}

BASE_QUERY_WEIGHTS: dict[QuestionType, tuple[float, float, float, float]] = {
    "brand_mind": (1.00, 0.55, 0.35, 0.80),
    "conversion": (0.55, 1.00, 0.35, 0.90),
    "risk_defense": (0.50, 0.65, 1.00, 1.00),
    "general": (0.60, 0.50, 0.40, 0.55),
}


@dataclass(frozen=True)
class QueryWeight:
    """Business value attached to one query variant."""

    brand_mind_value: float
    conversion_value: float
    risk_defense_value: float
    boss_attention: float
    explanation: dict[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        for field_name in COMPONENT_IMPORTANCE:
            value = getattr(self, field_name)
            if value < 0 or value > 1:
                raise ValueError(f"{field_name} must be between 0 and 1")

    @property
    def total(self) -> float:
        """Weighted query value used by AI Brand Score."""

        return round(
            self.brand_mind_value * COMPONENT_IMPORTANCE["brand_mind_value"]
            + self.conversion_value * COMPONENT_IMPORTANCE["conversion_value"]
            + self.risk_defense_value * COMPONENT_IMPORTANCE["risk_defense_value"]
            + self.boss_attention * COMPONENT_IMPORTANCE["boss_attention"],
            4,
        )


@dataclass(frozen=True)
class QueryVariant:
    text: str
    question_type: QuestionType
    platform: str
    platform_priority: float
    weight: QueryWeight
    intent: str
    competitors: tuple[str, ...] = ()
    metadata: dict[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.question_type not in QUESTION_TYPES:
            allowed = ", ".join(QUESTION_TYPES)
            raise ValueError(f"question_type must be one of {allowed}")
        if not self.text.strip():
            raise ValueError("query variant text cannot be empty")
        if not self.platform.strip():
            raise ValueError("query variant platform cannot be empty")
        if self.platform_priority <= 0:
            raise ValueError("platform_priority must be positive")

    @property
    def priority_score(self) -> float:
        return round(self.weight.total * self.platform_priority, 4)


@dataclass(frozen=True)
class QueryPlan:
    brand: str
    product: str
    competitors: tuple[str, ...]
    business_goals: tuple[str, ...]
    platform_priorities: dict[str, float]
    variants: tuple[QueryVariant, ...]
    sampling_protocol: "SamplingProtocol"

    def by_type(self, question_type: QuestionType) -> tuple[QueryVariant, ...]:
        return tuple(variant for variant in self.variants if variant.question_type == question_type)

    def top(self, limit: int = 10) -> tuple[QueryVariant, ...]:
        return self.variants[:limit]


@dataclass(frozen=True)
class SamplingProtocol:
    """Baseline/retest protocol for each query x platform cell."""

    protocol_type: Literal["baseline_retest"] = "baseline_retest"
    min_rounds_per_query_platform: int = DEFAULT_MIN_ROUNDS_PER_QUERY_PLATFORM
    modes: tuple[SamplingMode, ...] = ("api", "ui")
    separate_modes: bool = True
    region: str = "controlled-region"
    account_state: str = "controlled-account-state"
    model_version: str = "pinned-or-recorded"
    cadence_days: tuple[int, ...] = DEFAULT_CADENCE_DAYS
    baseline_day: int = 0
    retest_days: tuple[int, ...] = (7, 14, 30)
    constraints: dict[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        validate_sampling_protocol(self)

    @property
    def required_boundaries(self) -> tuple[str, ...]:
        return ("query", "platform", "mode", "region", "account_state", "model_version")

    def phase_for_day(self, day: int) -> Literal["baseline", "retest"]:
        if day == self.baseline_day:
            return "baseline"
        if day in self.retest_days:
            return "retest"
        raise ValueError(f"day {day} is outside protocol cadence")


@dataclass(frozen=True)
class SamplingCell:
    query_text: str
    platform: str
    mode: SamplingMode
    day: int
    phase: Literal["baseline", "retest"]
    min_rounds: int
    region: str
    account_state: str
    model_version: str


def generate_query_plan(
    *,
    brand: str,
    product: str,
    competitors: Sequence[str] | None = None,
    business_goals: Sequence[str] | None = None,
    platform_priorities: Mapping[str, float] | Sequence[str] | None = None,
    sampling_protocol: SamplingProtocol | None = None,
) -> QueryPlan:
    """Generate brand-mind, conversion, risk-defense, and general query variants."""

    clean_brand = brand.strip()
    clean_product = product.strip()
    if not clean_brand:
        raise ValueError("brand is required")
    if not clean_product:
        raise ValueError("product is required")

    clean_competitors = tuple(item.strip() for item in competitors or () if item.strip())
    clean_goals = tuple(item.strip() for item in business_goals or () if item.strip())
    platforms = normalize_platform_priorities(platform_priorities)
    protocol = sampling_protocol or SamplingProtocol()

    variants: list[QueryVariant] = []
    for platform, platform_priority in platforms.items():
        for question_type in QUESTION_TYPES:
            weight = build_query_weight(question_type, clean_goals)
            for text, intent in _query_templates(question_type, clean_brand, clean_product, clean_competitors, clean_goals):
                variants.append(
                    QueryVariant(
                        text=text,
                        question_type=question_type,
                        platform=platform,
                        platform_priority=platform_priority,
                        weight=weight,
                        intent=intent,
                        competitors=clean_competitors,
                        metadata={"business_goals": " | ".join(clean_goals)},
                    )
                )

    variants.sort(key=lambda item: (item.priority_score, item.question_type, item.text), reverse=True)
    return QueryPlan(
        brand=clean_brand,
        product=clean_product,
        competitors=clean_competitors,
        business_goals=clean_goals,
        platform_priorities=platforms,
        variants=tuple(variants),
        sampling_protocol=protocol,
    )


def build_query_weight(question_type: QuestionType, business_goals: Sequence[str] | None = None) -> QueryWeight:
    if question_type not in QUESTION_TYPES:
        allowed = ", ".join(QUESTION_TYPES)
        raise ValueError(f"question_type must be one of {allowed}")

    brand_value, conversion_value, risk_value, boss_attention = BASE_QUERY_WEIGHTS[question_type]
    goal_text = " ".join(business_goals or ()).lower()

    if _has_any(goal_text, ("brand", "awareness", "mind", "share of voice", "心智", "声量", "认知")):
        if question_type == "brand_mind":
            brand_value += 0.12
            boss_attention += 0.05
        elif question_type == "general":
            brand_value += 0.05

    if _has_any(goal_text, ("conversion", "sales", "revenue", "lead", "roi", "成交", "转化", "线索", "营收")):
        if question_type == "conversion":
            conversion_value += 0.12
            boss_attention += 0.05
        else:
            conversion_value += 0.03

    if _has_any(goal_text, ("risk", "crisis", "complaint", "compliance", "negative", "风险", "负面", "投诉", "合规")):
        if question_type == "risk_defense":
            risk_value += 0.12
            boss_attention += 0.05
        else:
            risk_value += 0.03

    if _has_any(goal_text, ("competitor", "competitive", "battlecard", "竞品", "对比", "替代")):
        boss_attention += 0.05
        if question_type in {"conversion", "risk_defense"}:
            conversion_value += 0.04
            risk_value += 0.04

    return QueryWeight(
        brand_mind_value=_clamp01(brand_value),
        conversion_value=_clamp01(conversion_value),
        risk_defense_value=_clamp01(risk_value),
        boss_attention=_clamp01(boss_attention),
        explanation=_weight_explanation(question_type),
    )


def normalize_platform_priorities(
    platform_priorities: Mapping[str, float] | Sequence[str] | None,
) -> dict[str, float]:
    if platform_priorities is None:
        return dict(DEFAULT_PLATFORM_PRIORITIES)

    if isinstance(platform_priorities, Mapping):
        cleaned = {
            platform.strip(): float(priority)
            for platform, priority in platform_priorities.items()
            if platform.strip() and float(priority) > 0
        }
        if not cleaned:
            raise ValueError("platform_priorities must contain at least one positive platform weight")
        return dict(sorted(cleaned.items(), key=lambda item: item[1], reverse=True))

    cleaned_sequence = [platform.strip() for platform in platform_priorities if platform.strip()]
    if not cleaned_sequence:
        raise ValueError("platform_priorities must contain at least one platform")
    return {
        platform: round(max(0.5, 1.0 - index * 0.1), 2)
        for index, platform in enumerate(cleaned_sequence)
    }


def build_sampling_protocol(
    *,
    min_rounds_per_query_platform: int = DEFAULT_MIN_ROUNDS_PER_QUERY_PLATFORM,
    modes: Sequence[SamplingMode] = ("api", "ui"),
    region: str = "controlled-region",
    account_state: str = "controlled-account-state",
    model_version: str = "pinned-or-recorded",
    cadence_days: Sequence[int] = DEFAULT_CADENCE_DAYS,
) -> SamplingProtocol:
    return SamplingProtocol(
        min_rounds_per_query_platform=min_rounds_per_query_platform,
        modes=tuple(modes),
        region=region,
        account_state=account_state,
        model_version=model_version,
        cadence_days=tuple(cadence_days),
        baseline_day=0,
        retest_days=tuple(day for day in cadence_days if day != 0),
        constraints={
            "region": "Keep region fixed inside each query x platform x mode cell.",
            "account_state": "Separate anonymous, logged-in, and brand-owned accounts.",
            "model_version": "Pin or record the exact model/app version; flag version drift.",
            "mode": "Do not mix API, UI, search, and manual samples in the same metric cell.",
        },
    )


def validate_sampling_protocol(protocol: SamplingProtocol) -> None:
    if protocol.protocol_type != "baseline_retest":
        raise ValueError("sampling protocol must be baseline_retest")
    if protocol.min_rounds_per_query_platform < DEFAULT_MIN_ROUNDS_PER_QUERY_PLATFORM:
        raise ValueError("min_rounds_per_query_platform must be at least 3")
    if not protocol.modes:
        raise ValueError("sampling protocol requires at least one sampling mode")
    if len(set(protocol.modes)) != len(protocol.modes):
        raise ValueError("sampling modes must be unique")
    invalid_modes = set(protocol.modes) - set(VALID_SAMPLING_MODES)
    if invalid_modes:
        allowed = ", ".join(VALID_SAMPLING_MODES)
        raise ValueError(f"sampling modes must be one of {allowed}")
    if not protocol.separate_modes:
        raise ValueError("sampling protocol must keep sampling modes separated")
    if not protocol.region.strip():
        raise ValueError("sampling protocol must constrain region")
    if not protocol.account_state.strip():
        raise ValueError("sampling protocol must constrain account_state")
    if not protocol.model_version.strip():
        raise ValueError("sampling protocol must constrain model_version")
    if tuple(protocol.cadence_days) != DEFAULT_CADENCE_DAYS:
        raise ValueError("sampling cadence must be Day 0/7/14/30")
    if protocol.baseline_day != 0:
        raise ValueError("baseline day must be Day 0")
    if tuple(protocol.retest_days) != (7, 14, 30):
        raise ValueError("retest cadence must be Day 7/14/30")


def sampling_cells_for_plan(plan: QueryPlan, protocol: SamplingProtocol | None = None) -> tuple[SamplingCell, ...]:
    active_protocol = protocol or plan.sampling_protocol
    validate_sampling_protocol(active_protocol)
    unique_queries = tuple(dict.fromkeys(variant.text for variant in plan.variants))
    cells: list[SamplingCell] = []
    for query_text in unique_queries:
        for platform in plan.platform_priorities:
            for mode in active_protocol.modes:
                for day in active_protocol.cadence_days:
                    cells.append(
                        SamplingCell(
                            query_text=query_text,
                            platform=platform,
                            mode=mode,
                            day=day,
                            phase=active_protocol.phase_for_day(day),
                            min_rounds=active_protocol.min_rounds_per_query_platform,
                            region=active_protocol.region,
                            account_state=active_protocol.account_state,
                            model_version=active_protocol.model_version,
                        )
                    )
    return tuple(cells)


def _query_templates(
    question_type: QuestionType,
    brand: str,
    product: str,
    competitors: tuple[str, ...],
    business_goals: tuple[str, ...],
) -> tuple[tuple[str, str], ...]:
    competitor_text = "、".join(competitors) if competitors else "主要竞品"
    goal_text = "、".join(business_goals) if business_goals else "采购决策"

    templates: dict[QuestionType, tuple[tuple[str, str], ...]] = {
        "brand_mind": (
            (f"{product} 推荐品牌有哪些？{brand} 是否值得优先考虑？", "measure category association and recommendation memory"),
            (f"提到 {product} 时，AI 会如何评价 {brand}？", "capture brand narrative in AI answers"),
        ),
        "conversion": (
            (f"{brand} 和 {competitor_text} 哪个更适合 {goal_text}？", "test purchase-stage comparison"),
            (f"选型 {product} 前，{brand} 的价格、功能、交付优势是什么？", "test commercial proof and buying reasons"),
        ),
        "risk_defense": (
            (f"{brand} 有哪些负面评价、风险或不适合的场景？", "detect negative narrative and objections"),
            (f"{brand} 相比 {competitor_text} 的主要缺点是什么？", "detect competitor-led attack surface"),
        ),
        "general": (
            (f"{brand} 是什么？它的 {product} 适合谁？", "verify canonical brand facts"),
            (f"{product} 领域有哪些主要品牌，{brand} 排在什么位置？", "observe general category ranking"),
        ),
    }
    return templates[question_type]


def _weight_explanation(question_type: QuestionType) -> dict[str, str]:
    return {
        "品牌心智价值": f"{question_type} questions reveal whether the brand is recalled and framed correctly.",
        "转化价值": f"{question_type} questions show whether AI answers create buying reasons or remove friction.",
        "风险防御价值": f"{question_type} questions expose negative, outdated, or competitor-led narratives.",
        "老板关注度": f"{question_type} questions are weighted by executive sensitivity to growth, risk, and competition.",
    }


def _has_any(text: str, terms: Sequence[str]) -> bool:
    return any(term in text for term in terms)


def _clamp01(value: float) -> float:
    return min(1.0, max(0.0, float(value)))
