"""AI entry account/API requirements and manual sampling SOP."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from typing import Any, Literal, Mapping


EntryStatus = Literal["ready", "partial", "blocked"]
CaptureMode = Literal["api", "logged_in_browser", "manual_capture", "search_answer"]


@dataclass(frozen=True)
class AIEntryPlatformRequirement:
    platform_id: str
    display_name: str
    priority_market: str
    capture_modes: tuple[CaptureMode, ...]
    account_requirements: tuple[str, ...]
    api_requirements: tuple[str, ...]
    metadata_required: tuple[str, ...]
    evidence_required: tuple[str, ...]
    limitations: tuple[str, ...]


@dataclass(frozen=True)
class AIEntryAssetRequirement:
    requirement_id: str
    label: str
    owner: str
    secret: bool
    why_needed: str


@dataclass(frozen=True)
class PlatformReadinessItem:
    platform_id: str
    display_name: str
    status: EntryStatus
    missing: tuple[str, ...]
    fallback: str


@dataclass(frozen=True)
class AIEntryReadinessReport:
    schema_version: str
    status: EntryStatus
    ready_count: int
    partial_count: int
    blocked_count: int
    platforms: tuple[PlatformReadinessItem, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "status": self.status,
            "ready_count": self.ready_count,
            "partial_count": self.partial_count,
            "blocked_count": self.blocked_count,
            "platforms": [asdict(item) for item in self.platforms],
        }


AI_ENTRY_PLATFORMS: tuple[AIEntryPlatformRequirement, ...] = (
    AIEntryPlatformRequirement(
        platform_id="chatgpt",
        display_name="ChatGPT",
        priority_market="global",
        capture_modes=("logged_in_browser", "manual_capture", "api"),
        account_requirements=("company email login", "Plus/Team/Enterprise status if used", "2FA owner", "region/device record"),
        api_requirements=("OpenAI API key for API-mode baseline", "model name and version", "search/browsing mode flag when available"),
        metadata_required=("account tier", "model", "region", "language", "timestamp", "capture mode"),
        evidence_required=("raw answer", "explicit citations if shown", "screenshot", "prompt", "run id"),
        limitations=("UI answers can vary by account state", "API and UI are separate metric cells", "source self-report is lead-only"),
    ),
    AIEntryPlatformRequirement(
        platform_id="doubao",
        display_name="豆包",
        priority_market="china",
        capture_modes=("logged_in_browser", "manual_capture", "api"),
        account_requirements=("company phone/SIM", "company email where supported", "logged-in browser profile", "region/device record"),
        api_requirements=("火山/豆包 API key if available", "model endpoint", "quota owner"),
        metadata_required=("account tier", "model", "region", "language", "timestamp", "capture mode"),
        evidence_required=("raw answer", "source/citation UI if shown", "screenshot", "prompt", "run id"),
        limitations=("captcha/login can block automation", "UI source display may be inconsistent", "manual capture may be required"),
    ),
    AIEntryPlatformRequirement(
        platform_id="kimi",
        display_name="Kimi",
        priority_market="china",
        capture_modes=("logged_in_browser", "manual_capture", "api"),
        account_requirements=("company phone/SIM", "company email where supported", "membership state", "region/device record"),
        api_requirements=("Moonshot/Kimi API key", "model endpoint", "quota owner"),
        metadata_required=("account tier", "model", "region", "language", "timestamp", "capture mode"),
        evidence_required=("raw answer", "citation/source list if shown", "screenshot", "prompt", "run id"),
        limitations=("long-context/file modes must be separated", "API and UI results must not be averaged together"),
    ),
    AIEntryPlatformRequirement(
        platform_id="yuanbao",
        display_name="腾讯元宝",
        priority_market="china",
        capture_modes=("logged_in_browser", "manual_capture"),
        account_requirements=("WeChat/QQ login owner", "company phone/SIM", "browser profile", "region/device record"),
        api_requirements=("API availability must be confirmed per Tencent channel",),
        metadata_required=("account state", "model if visible", "region", "language", "timestamp", "capture mode"),
        evidence_required=("raw answer", "source/citation UI if shown", "screenshot", "prompt", "run id"),
        limitations=("consumer UI may require human capture", "login state strongly affects reproducibility"),
    ),
    AIEntryPlatformRequirement(
        platform_id="deepseek",
        display_name="DeepSeek",
        priority_market="china/global",
        capture_modes=("logged_in_browser", "manual_capture", "api"),
        account_requirements=("company email/phone login", "membership/API quota state", "region/device record"),
        api_requirements=("DeepSeek API key", "model endpoint", "quota owner"),
        metadata_required=("account tier", "model", "region", "language", "timestamp", "capture mode"),
        evidence_required=("raw answer", "citation/source UI if shown", "screenshot", "prompt", "run id"),
        limitations=("chat UI and API behavior can diverge", "web/search mode must be recorded separately"),
    ),
    AIEntryPlatformRequirement(
        platform_id="perplexity",
        display_name="Perplexity",
        priority_market="global",
        capture_modes=("logged_in_browser", "manual_capture", "api", "search_answer"),
        account_requirements=("company email login", "Pro status if used", "region/device record"),
        api_requirements=("Perplexity API key", "model endpoint", "search/context settings"),
        metadata_required=("account tier", "model", "region", "language", "timestamp", "capture mode"),
        evidence_required=("raw answer", "citation URLs", "screenshot", "prompt", "run id"),
        limitations=("citations are visible but ranking can still vary", "must store citation URL order and answer position"),
    ),
    AIEntryPlatformRequirement(
        platform_id="gemini",
        display_name="Gemini",
        priority_market="global",
        capture_modes=("logged_in_browser", "manual_capture", "api"),
        account_requirements=("Google account", "Advanced/Workspace state if used", "region/device record"),
        api_requirements=("Gemini API key", "model name", "grounding/search setting if used"),
        metadata_required=("account tier", "model", "region", "language", "timestamp", "capture mode"),
        evidence_required=("raw answer", "citation/source UI if shown", "screenshot", "prompt", "run id"),
        limitations=("Google account state can affect answers", "grounded/search mode must be a separate metric cell"),
    ),
)


AI_ENTRY_ASSETS: tuple[AIEntryAssetRequirement, ...] = (
    AIEntryAssetRequirement("company_email", "公司专用邮箱", "ops", True, "注册和恢复 AI 平台账号，统一接收安全通知。"),
    AIEntryAssetRequirement("company_phone", "公司专用手机号/SIM", "ops", True, "国内 AI 平台、内容平台和验证码需要稳定手机号。"),
    AIEntryAssetRequirement("payment_method", "公司付款方式", "finance", True, "Plus/Pro/API 额度和海外平台订阅需要可控付款方式。"),
    AIEntryAssetRequirement("two_factor_owner", "2FA/验证码负责人", "ops", True, "避免账号被锁时采样中断。"),
    AIEntryAssetRequirement("browser_profiles", "隔离浏览器 Profile", "engineering", False, "记录登录态、地区、语言、插件状态，保证复测一致。"),
    AIEntryAssetRequirement("sampling_devices", "稳定采样设备/IP/地区", "ops", False, "同一平台必须固定地区和设备，否则波动不可解释。"),
    AIEntryAssetRequirement("api_key_vault", "API key 密钥托管位置", "engineering", True, "API key 不能写进聊天、报告或数据库明文。"),
    AIEntryAssetRequirement("human_sampler_roster", "人工采样排班", "ops", False, "不能自动化的平台由人按 SOP 截图和上传原始答案。"),
)


MANUAL_SAMPLING_SOP: tuple[str, ...] = (
    "每个平台、问题、账号、地区、语言、模型版本单独成为一个 sampling cell。",
    "采样员复制原始 prompt，不临场改写，不追问，不引导。",
    "采样后保存原始答案、截图、显式 citation、时间戳、账号状态、模型名和浏览器 profile。",
    "如果追问来源，只把 AI 自报来源记为 lead，不进入确定性证据。",
    "同一 cell 至少重复采样，结果按概率分布和置信区间汇总，不用单次答案下结论。",
    "客户可见报告必须区分 API、UI、搜索回答、人工截图四种采样模式。",
)


def build_ai_entry_access_plan() -> dict[str, Any]:
    return {
        "schema_version": "geo.ai_entry_access.v1",
        "principle": "真实 AI 入口采样必须记录账号、地区、模型、模式和原始证据；API、UI、搜索、人工采样不能混算。",
        "platforms": [asdict(item) for item in AI_ENTRY_PLATFORMS],
        "operator_assets": [asdict(item) for item in AI_ENTRY_ASSETS],
        "manual_sampling_sop": list(MANUAL_SAMPLING_SOP),
    }


def assess_ai_entry_readiness(provided: Mapping[str, Any]) -> AIEntryReadinessReport:
    platforms: list[PlatformReadinessItem] = []
    for platform in AI_ENTRY_PLATFORMS:
        account_key = f"{platform.platform_id}_account"
        api_key = f"{platform.platform_id}_api_key"
        missing = []
        if not _has_value(provided.get(account_key)):
            missing.append(account_key)
        if "api" in platform.capture_modes and not _has_value(provided.get(api_key)):
            missing.append(api_key)
        if not _has_value(provided.get(f"{platform.platform_id}_region")):
            missing.append(f"{platform.platform_id}_region")

        if not missing:
            status: EntryStatus = "ready"
        elif account_key not in missing:
            status = "partial"
        else:
            status = "blocked"
        platforms.append(
            PlatformReadinessItem(
                platform_id=platform.platform_id,
                display_name=platform.display_name,
                status=status,
                missing=tuple(missing),
                fallback="manual_capture" if status != "ready" else "none",
            )
        )

    ready_count = sum(1 for item in platforms if item.status == "ready")
    partial_count = sum(1 for item in platforms if item.status == "partial")
    blocked_count = sum(1 for item in platforms if item.status == "blocked")
    status: EntryStatus = "blocked" if blocked_count else ("partial" if partial_count else "ready")
    return AIEntryReadinessReport("geo.ai_entry_readiness.v1", status, ready_count, partial_count, blocked_count, tuple(platforms))


def generate_ai_entry_access_json() -> str:
    return json.dumps(build_ai_entry_access_plan(), ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def generate_ai_entry_access_markdown() -> str:
    plan = build_ai_entry_access_plan()
    lines = [
        "# GEO 真实 AI 入口账号/API/人工采样清单",
        "",
        plan["principle"],
        "",
        "## 平台需求",
        "",
        "| 平台 | 市场 | 采样模式 | 账号需求 | API 需求 | 必存证据 |",
        "|---|---|---|---|---|---|",
    ]
    for platform in AI_ENTRY_PLATFORMS:
        lines.append(
            "| {name} | {market} | {modes} | {accounts} | {apis} | {evidence} |".format(
                name=platform.display_name,
                market=platform.priority_market,
                modes=", ".join(platform.capture_modes),
                accounts=", ".join(platform.account_requirements),
                apis=", ".join(platform.api_requirements),
                evidence=", ".join(platform.evidence_required),
            )
        )
    lines.extend(["", "## 公司资产", "", "| 资产 | 负责人 | 保密 | 用途 |", "|---|---|---|---|"])
    for asset in AI_ENTRY_ASSETS:
        lines.append(f"| {asset.label} | {asset.owner} | {'是' if asset.secret else '否'} | {asset.why_needed} |")
    lines.extend(["", "## 人工采样 SOP", ""])
    lines.extend(f"- {step}" for step in MANUAL_SAMPLING_SOP)
    lines.append("")
    return "\n".join(lines)


def _has_value(value: Any) -> bool:
    if value is None:
        return False
    if isinstance(value, str):
        return bool(value.strip())
    if isinstance(value, (list, tuple, set, dict)):
        return bool(value)
    return True
