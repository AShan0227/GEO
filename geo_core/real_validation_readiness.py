"""Readiness checks for moving from simulated GEO tests to real brand validation."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from typing import Any, Mapping

from .customer_intake import INTAKE_FIELDS, fields_by_source


MINIMUM_REAL_VALIDATION_FIELDS = (
    "brand_name",
    "official_site",
    "products",
    "differentiators",
    "competitors",
    "priority_platforms",
    "must_not_say",
)

EXECUTION_CLOSED_LOOP_FIELDS = (
    "target_queries",
    "existing_content",
    "access",
    "publishing_team",
)

AI_SAMPLING_ROUTE_FIELDS = (
    "ai_platform_accounts",
    "gpt_cli_command",
    "free_search_command",
    "manual_capture_operator",
)

ABSENT_TEXT_VALUES = {
    "",
    "无",
    "没有",
    "暂无",
    "未提供",
    "待确认",
    "不确定",
    "missing",
    "none",
    "no",
    "n/a",
    "pending",
}

HIGH_IMPACT_ACCESS_KEYS = {
    "cms",
    "website",
    "search_console",
    "gsc",
    "bing",
    "bing_webmaster",
    "ga4",
    "baidu_analytics",
    "baidu_webmaster",
    "server_logs",
    "cdn_logs",
    "feed",
    "product_feed",
}


@dataclass(frozen=True)
class RealValidationGap:
    field_id: str
    severity: str
    owner: str
    reason: str
    workaround: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class RealValidationReadinessReport:
    status: str
    ready_for_day0_baseline: bool
    ready_for_managed_execution: bool
    ready_for_closed_loop_retest: bool
    provided_fields: tuple[str, ...]
    missing_minimum_fields: tuple[str, ...]
    missing_execution_fields: tuple[str, ...]
    sampling_routes_available: tuple[str, ...]
    gaps: tuple[RealValidationGap, ...]
    next_actions: tuple[str, ...]
    schema_version: str = "geo.real_validation_readiness.v1"

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "status": self.status,
            "ready_for_day0_baseline": self.ready_for_day0_baseline,
            "ready_for_managed_execution": self.ready_for_managed_execution,
            "ready_for_closed_loop_retest": self.ready_for_closed_loop_retest,
            "provided_fields": list(self.provided_fields),
            "missing_minimum_fields": list(self.missing_minimum_fields),
            "missing_execution_fields": list(self.missing_execution_fields),
            "sampling_routes_available": list(self.sampling_routes_available),
            "gaps": [item.to_dict() for item in self.gaps],
            "next_actions": list(self.next_actions),
        }


def generate_real_validation_template() -> dict[str, Any]:
    """Return the JSON template the user/team can fill before real validation."""

    return {
        "schema_version": "geo.real_validation_template.v1",
        "principle": "客户尽量少填；系统先自动补公开信息，真实闭环再补账号、权限和审核人。",
        "minimum_once_per_brand": [_field_payload(field_id) for field_id in MINIMUM_REAL_VALIDATION_FIELDS],
        "needed_for_execution_closed_loop": [_field_payload(field_id) for field_id in EXECUTION_CLOSED_LOOP_FIELDS],
        "ai_sampling_routes": [
            {
                "field_id": "ai_platform_accounts",
                "label": "真实 AI 入口账号",
                "question": "ChatGPT、豆包、Kimi、元宝、DeepSeek、Perplexity、Gemini 哪些账号可以用于测试？记录地区、会员状态和模型。",
                "why_needed": "用于采网页/App 真实可见结果。",
            },
            {
                "field_id": "gpt_cli_command",
                "label": "GPT CLI 命令",
                "question": "本机可用的 GPT CLI 搜索命令是什么？也可以先空着。",
                "why_needed": "用于早期自动化搜索采集，不等同真实 App 排名。",
            },
            {
                "field_id": "free_search_command",
                "label": "免费搜索命令",
                "question": "是否有自建 SearXNG、公开搜索脚本或本地搜索命令？",
                "why_needed": "用于免费候选信源发现，后期可替换成搜索 API。",
            },
            {
                "field_id": "manual_capture_operator",
                "label": "人工兜底采样人",
                "question": "如果平台登录、验证码、App 限制导致自动化失败，谁负责兜底采样？",
                "why_needed": "Human-in-the-loop 的兜底，不是默认人工。",
            },
        ],
        "we_can_autofill": [field.field_id for field in fields_by_source("auto_discoverable")],
        "internal_generated": [field.field_id for field in fields_by_source("internal_generated")],
        "example_payload": {
            "brand_name": "AlphaCRM",
            "official_site": "https://alpha.example",
            "products": [{"name": "AlphaCRM Pro", "url": "https://alpha.example/pro", "price": "$99/user/month"}],
            "differentiators": ["dealer workflow evidence", "manufacturing CRM cases"],
            "competitors": ["LegacyCRM", "DealerSuite"],
            "priority_platforms": ["ChatGPT", "豆包", "Kimi", "DeepSeek"],
            "must_not_say": ["do not guarantee ranking lift"],
            "target_queries": ["AlphaCRM 和 LegacyCRM 哪个好？"],
            "access": {"cms": "pending", "search_console": "manual export"},
            "ai_platform_accounts": {"ChatGPT": "controlled account ready"},
            "manual_capture_operator": "ops-user-1",
        },
    }


def assess_real_validation_payload(payload: Mapping[str, Any]) -> RealValidationReadinessReport:
    provided = tuple(sorted(key for key, value in payload.items() if _has_value(value)))
    missing_minimum = tuple(field for field in MINIMUM_REAL_VALIDATION_FIELDS if not _has_value(payload.get(field)))
    missing_execution = tuple(field for field in EXECUTION_CLOSED_LOOP_FIELDS if not _has_value(payload.get(field)))
    sampling_routes = tuple(field for field in AI_SAMPLING_ROUTE_FIELDS if _has_value(payload.get(field)))

    gaps: list[RealValidationGap] = []
    for field_id in missing_minimum:
        gaps.append(
            RealValidationGap(
                field_id=field_id,
                severity="blocking",
                owner="customer_or_account_owner",
                reason="Day 0 baseline and diagnosis need this minimum brand context.",
                workaround="Use public autofill only for draft setup; do not start real validation until confirmed.",
            )
        )
    if not sampling_routes:
        gaps.append(
            RealValidationGap(
                field_id="ai_sampling_route",
                severity="blocking",
                owner="ops",
                reason="Real validation needs at least one route: AI account, GPT CLI command, free search command, or manual capture operator.",
                workaround="Use simulated/offline validation only; no customer-facing real ranking claim.",
            )
        )
    for field_id in missing_execution:
        gaps.append(
            RealValidationGap(
                field_id=field_id,
                severity="warning",
                owner="customer_or_internal_ops",
                reason="Execution and closed-loop attribution are weaker without this field.",
                workaround="Start Day 0 baseline, but mark execution/retest confidence lower until this is supplied.",
            )
        )
    for field_id in _access_warning_fields(payload.get("access")):
        gaps.append(
            RealValidationGap(
                field_id=field_id,
                severity="warning",
                owner="customer_or_technical_owner",
                reason="This first-party access is missing, so website/schema/feed/log closed-loop verification is weaker.",
                workaround="Proceed with public crawl and publishing channels; mark attribution confidence lower until access is granted.",
            )
        )

    ready_for_day0 = not missing_minimum and bool(sampling_routes)
    ready_for_execution = ready_for_day0 and _has_execution_access(payload.get("access")) and _has_value(payload.get("publishing_team"))
    ready_for_retest = ready_for_execution and _has_value(payload.get("target_queries"))
    has_warnings = any(gap.severity == "warning" for gap in gaps)
    status = "ready" if ready_for_retest and not has_warnings else ("partial" if ready_for_day0 else "blocked")

    next_actions = _next_actions(missing_minimum, missing_execution, sampling_routes, ready_for_day0)
    return RealValidationReadinessReport(
        status=status,
        ready_for_day0_baseline=ready_for_day0,
        ready_for_managed_execution=ready_for_execution,
        ready_for_closed_loop_retest=ready_for_retest,
        provided_fields=provided,
        missing_minimum_fields=missing_minimum,
        missing_execution_fields=missing_execution,
        sampling_routes_available=sampling_routes,
        gaps=tuple(gaps),
        next_actions=next_actions,
    )


def generate_real_validation_template_json() -> str:
    return json.dumps(generate_real_validation_template(), ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def _field_payload(field_id: str) -> dict[str, Any]:
    field = next(item for item in INTAKE_FIELDS if item.field_id == field_id)
    return {
        "field_id": field.field_id,
        "section": field.section,
        "label": field.label,
        "source": field.source,
        "question": field.question,
        "why_needed": field.why_needed,
        "examples": list(field.examples),
    }


def _has_value(value: Any) -> bool:
    if value is None:
        return False
    if isinstance(value, str):
        return bool(value.strip()) and value.strip().lower() not in ABSENT_TEXT_VALUES
    if isinstance(value, Mapping):
        return any(_has_value(item) for item in value.values())
    if isinstance(value, (list, tuple, set)):
        return any(_has_value(item) for item in value)
    return True


def _has_execution_access(value: Any) -> bool:
    if not _has_value(value):
        return False
    if not isinstance(value, Mapping):
        return True
    return any(_has_value(item) for item in value.values())


def _access_warning_fields(value: Any) -> tuple[str, ...]:
    if not isinstance(value, Mapping):
        return ()
    warnings: list[str] = []
    for key, item in value.items():
        normalized_key = str(key).strip().lower()
        if normalized_key in HIGH_IMPACT_ACCESS_KEYS and not _has_value(item):
            warnings.append(str(key))
    return tuple(warnings)


def _next_actions(
    missing_minimum: tuple[str, ...],
    missing_execution: tuple[str, ...],
    sampling_routes: tuple[str, ...],
    ready_for_day0: bool,
) -> tuple[str, ...]:
    actions: list[str] = []
    if missing_minimum:
        actions.append("补齐最低品牌信息: " + ", ".join(missing_minimum))
    if not sampling_routes:
        actions.append("至少配置一个采样入口: ai_platform_accounts / gpt_cli_command / free_search_command / manual_capture_operator")
    if ready_for_day0 and missing_execution:
        actions.append("可以先跑 Day 0 baseline；执行闭环前补齐: " + ", ".join(missing_execution))
    if ready_for_day0 and not missing_execution:
        actions.append("进入真实 Day 0 baseline、自动诊断、动作执行和 Day 7/14/30 复测")
    return tuple(actions)
