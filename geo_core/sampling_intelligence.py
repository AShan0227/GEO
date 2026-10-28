"""Sampling intelligence plan for stable GEO data collection."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from typing import Any, Literal, Mapping


ChannelId = Literal[
    "ai_sampling",
    "serp_api",
    "public_web_crawl",
    "customer_connector",
    "manual_capture",
]

ReadinessStatus = Literal["ready", "partial", "blocked"]


@dataclass(frozen=True)
class CollectionChannel:
    channel_id: ChannelId
    name: str
    purpose: str
    source_tier: str
    required_inputs: tuple[str, ...]
    outputs: tuple[str, ...]
    reliability_controls: tuple[str, ...]
    fallback: str


@dataclass(frozen=True)
class OperatorRequirement:
    requirement_id: str
    section: str
    label: str
    required_for: tuple[ChannelId, ...]
    owner: str
    secret: bool = False
    examples: tuple[str, ...] = ()
    note: str = ""


@dataclass(frozen=True)
class SamplingIntelligencePlan:
    schema_version: str
    truth_policy: str
    channels: tuple[CollectionChannel, ...]
    operator_requirements: tuple[OperatorRequirement, ...]
    sample_rules: tuple[str, ...]
    source_reliability_rules: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "truth_policy": self.truth_policy,
            "channels": [asdict(item) for item in self.channels],
            "operator_requirements": [asdict(item) for item in self.operator_requirements],
            "sample_rules": list(self.sample_rules),
            "source_reliability_rules": list(self.source_reliability_rules),
        }


@dataclass(frozen=True)
class ReadinessItem:
    requirement_id: str
    label: str
    status: ReadinessStatus
    owner: str
    reason: str


@dataclass(frozen=True)
class IntelligenceReadinessReport:
    status: ReadinessStatus
    ready_count: int
    partial_count: int
    blocked_count: int
    items: tuple[ReadinessItem, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": "geo.sampling_intelligence_readiness.v1",
            "status": self.status,
            "ready_count": self.ready_count,
            "partial_count": self.partial_count,
            "blocked_count": self.blocked_count,
            "items": [asdict(item) for item in self.items],
        }


DEFAULT_CHANNELS: tuple[CollectionChannel, ...] = (
    CollectionChannel(
        channel_id="ai_sampling",
        name="AI entry sampling",
        purpose="Repeatedly capture raw answers, rankings, citations, screenshots, account state, region, and model version.",
        source_tier="A",
        required_inputs=("ai_platform_accounts", "sampling_protocol", "platform_priority"),
        outputs=("raw_answer", "sampling_run", "explicit_citation", "browser_screenshot"),
        reliability_controls=(
            "minimum repeated samples per platform/query cell",
            "API/UI/search/manual modes cannot be mixed",
            "model version, account state, region, and timestamp are required",
        ),
        fallback="manual_capture",
    ),
    CollectionChannel(
        channel_id="serp_api",
        name="Search and SERP intelligence",
        purpose="Collect stable public search-layer candidates through compliant search APIs instead of scraping search result pages directly.",
        source_tier="B",
        required_inputs=("search_api_keys", "query_plan", "market_region"),
        outputs=("serp_result", "candidate_source_url", "competitor_source_gap"),
        reliability_controls=("provider response stored", "query, locale, device, and timestamp stored", "cross-provider overlap preferred"),
        fallback="manual_capture",
    ),
    CollectionChannel(
        channel_id="public_web_crawl",
        name="Public source collection",
        purpose="Fetch brand, competitor, and third-party pages as raw HTML, clean text, hashes, and claim-source evidence.",
        source_tier="B",
        required_inputs=("seed_urls", "crawl_policy", "allowed_domains"),
        outputs=("source_snapshot", "clean_text", "claim_match", "content_hash"),
        reliability_controls=("robots and terms respected", "raw artifact hash stored", "extraction quality scored"),
        fallback="manual_capture",
    ),
    CollectionChannel(
        channel_id="customer_connector",
        name="Customer first-party connectors",
        purpose="Use official customer data to verify bot access, crawlability, indexing, feeds, and source-of-truth facts.",
        source_tier="S",
        required_inputs=("cms_access", "search_console", "bing_webmaster", "server_or_cdn_logs", "product_feed"),
        outputs=("bot_log", "crawl_result", "schema_check", "feed_snapshot", "verified_brand_fact"),
        reliability_controls=("read-only access preferred", "export hash stored", "access owner recorded"),
        fallback="customer_export_upload",
    ),
    CollectionChannel(
        channel_id="manual_capture",
        name="Human-in-the-loop capture",
        purpose="Capture platforms that lack stable APIs or disallow automation through operator tasks, screenshots, and raw answer uploads.",
        source_tier="A",
        required_inputs=("operator_team", "capture_sop", "logged_in_browser_or_device"),
        outputs=("manual_raw_answer", "screenshot", "capture_metadata"),
        reliability_controls=("two-person spot checks for high-stakes claims", "screenshot and raw text required", "account state required"),
        fallback="defer_platform_until_access_ready",
    ),
)

DEFAULT_OPERATOR_REQUIREMENTS: tuple[OperatorRequirement, ...] = (
    OperatorRequirement(
        "company_email",
        "账号资产",
        "公司专用邮箱",
        ("ai_sampling", "serp_api", "manual_capture"),
        "ops",
        examples=("geo-ops@example.com",),
        note="用于注册平台账号和接收系统通知，不要把邮箱密码发到聊天里。",
    ),
    OperatorRequirement(
        "company_phone",
        "账号资产",
        "公司专用手机号/SIM",
        ("ai_sampling", "manual_capture"),
        "ops",
        secret=True,
        examples=("+86 company SIM",),
        note="用于国内 AI 和内容平台验证；验证码由员工本地处理。",
    ),
    OperatorRequirement(
        "ai_platform_accounts",
        "AI 入口",
        "ChatGPT、豆包、Kimi、元宝、DeepSeek、Perplexity、Gemini 测试账号",
        ("ai_sampling", "manual_capture"),
        "ops",
        secret=True,
        note="优先准备可稳定访问的付费或企业账号；记录地区、会员状态和模型版本。",
    ),
    OperatorRequirement(
        "ai_api_keys",
        "AI 入口",
        "OpenAI、Gemini、Perplexity、DeepSeek、Kimi、豆包等 API key",
        ("ai_sampling",),
        "engineering",
        secret=True,
        note="放在本地 .env 或密钥管理系统，不要写进报告或聊天记录。",
    ),
    OperatorRequirement(
        "search_api_keys",
        "搜索数据",
        "Brave Search、DataForSEO、Tavily、Exa/SerpAPI 至少一种",
        ("serp_api",),
        "engineering",
        secret=True,
        note="用于稳定 SERP 和候选信源采集。",
    ),
    OperatorRequirement(
        "customer_access",
        "客户权限",
        "官网/CMS、Search Console、Bing Webmaster、GA4、服务器或 CDN 日志、商品 feed",
        ("customer_connector", "public_web_crawl"),
        "account_owner",
        secret=True,
        note="没有权限时只能做方案和公开数据采集，不能完成闭环验证。",
    ),
    OperatorRequirement(
        "publishing_access",
        "发布权限",
        "公众号、知乎、小红书、媒体号、行业目录、PR 渠道",
        ("manual_capture", "public_web_crawl"),
        "content_team",
        secret=True,
        note="用于执行第三方信源和内容任务。",
    ),
    OperatorRequirement(
        "brand_materials",
        "客户资料",
        "品牌名、别名、官网、产品页、价格、卖点、FAQ、案例、资质、不能说的话",
        ("customer_connector", "public_web_crawl", "ai_sampling"),
        "account_owner",
        note="客户资料越完整，实体识别和合规风险越稳。",
    ),
    OperatorRequirement(
        "competitor_materials",
        "竞品资料",
        "每个品牌 3-5 个竞品及核心页面",
        ("serp_api", "public_web_crawl", "ai_sampling"),
        "geo_analyst",
        note="用于绝对排序、竞品引用源差距和比较型问题。",
    ),
    OperatorRequirement(
        "operator_team",
        "人工执行",
        "采样、写作、审核、发布、客户确认负责人",
        ("manual_capture", "ai_sampling"),
        "ops",
        note="不能自动化的平台必须有人按 SOP 采样和上传证据。",
    ),
)


def build_sampling_intelligence_plan() -> SamplingIntelligencePlan:
    return SamplingIntelligencePlan(
        schema_version="geo.sampling_intelligence.v1",
        truth_policy=(
            "Stable GEO decisions require observed artifacts. AI self-reported sources are leads only and cannot support "
            "deterministic diagnosis until corroborated by explicit citations, crawled source snapshots, customer data, "
            "or claim-source matches."
        ),
        channels=DEFAULT_CHANNELS,
        operator_requirements=DEFAULT_OPERATOR_REQUIREMENTS,
        sample_rules=(
            "Use repeated sampling for every platform/query cell.",
            "Keep API, UI, search, and manual samples in separate metric cells.",
            "Store raw answer, timestamp, platform, model version, region, account state, and capture method.",
            "Report uncertainty instead of single-run certainty.",
            "Use manual capture where automation is disallowed or unstable.",
        ),
        source_reliability_rules=(
            "S tier: first-party logs, webmaster/search-console data, CMS/feed exports.",
            "A tier: explicit AI citations, API raw answers, browser screenshots, manual raw answer capture.",
            "B tier: compliant search API, official pages, third-party media, public web snapshots.",
            "C tier: inferred claim overlap or answer absorption.",
            "D tier: AI self-reported sources; treat as leads until verified.",
        ),
    )


def assess_intelligence_readiness(
    provided: Mapping[str, Any],
    *,
    plan: SamplingIntelligencePlan | None = None,
) -> IntelligenceReadinessReport:
    plan = plan or build_sampling_intelligence_plan()
    items: list[ReadinessItem] = []
    for requirement in plan.operator_requirements:
        value = provided.get(requirement.requirement_id)
        if _has_value(value):
            status: ReadinessStatus = "ready"
            reason = "provided"
        elif requirement.requirement_id in {"ai_api_keys", "search_api_keys", "customer_access", "publishing_access"}:
            status = "partial"
            reason = "missing, but project can start with manual capture or public data fallback"
        else:
            status = "blocked"
            reason = "missing required operational input"
        items.append(ReadinessItem(requirement.requirement_id, requirement.label, status, requirement.owner, reason))

    blocked_count = sum(1 for item in items if item.status == "blocked")
    partial_count = sum(1 for item in items if item.status == "partial")
    ready_count = sum(1 for item in items if item.status == "ready")
    status: ReadinessStatus = "blocked" if blocked_count else ("partial" if partial_count else "ready")
    return IntelligenceReadinessReport(status, ready_count, partial_count, blocked_count, tuple(items))


def generate_operator_requirements_markdown(plan: SamplingIntelligencePlan | None = None) -> str:
    plan = plan or build_sampling_intelligence_plan()
    lines = [
        "# GEO 采样情报系统准备清单",
        "",
        plan.truth_policy,
        "",
        "## 员工需要准备",
        "",
        "| 类别 | 信息 | 负责人 | 保密 | 用途 | 备注 |",
        "|---|---|---|---|---|---|",
    ]
    for item in plan.operator_requirements:
        secret = "是" if item.secret else "否"
        uses = ", ".join(item.required_for)
        lines.append(f"| {item.section} | {item.label} | {item.owner} | {secret} | {uses} | {item.note} |")

    lines.extend(["", "## 采集管道", "", "| 管道 | 证据等级 | 目的 | 输出 | 可靠性控制 |", "|---|---|---|---|---|"])
    for channel in plan.channels:
        lines.append(
            "| {name} | {tier} | {purpose} | {outputs} | {controls} |".format(
                name=channel.name,
                tier=channel.source_tier,
                purpose=channel.purpose,
                outputs=", ".join(channel.outputs),
                controls=", ".join(channel.reliability_controls),
            )
        )
    lines.extend(["", "## 采样规则", ""])
    lines.extend(f"- {rule}" for rule in plan.sample_rules)
    lines.extend(["", "## 来源可靠性规则", ""])
    lines.extend(f"- {rule}" for rule in plan.source_reliability_rules)
    lines.append("")
    return "\n".join(lines)


def generate_operator_requirements_json(plan: SamplingIntelligencePlan | None = None) -> str:
    plan = plan or build_sampling_intelligence_plan()
    return json.dumps(plan.to_dict(), ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def _has_value(value: Any) -> bool:
    if value is None:
        return False
    if isinstance(value, str):
        return bool(value.strip())
    if isinstance(value, (list, tuple, set, dict)):
        return bool(value)
    return True
