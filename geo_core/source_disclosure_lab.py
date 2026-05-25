"""Source disclosure auditing for real AI entry captures.

AI entries expose sources in different ways. Some show clickable URLs, some
show "read N pages", and some expose a search tool card with result counts.
This module separates those observable source-disclosure signals from citation
quality so the black-box lab can model candidate pools, selected citations, and
answer absorption without treating every source cue as the same thing.
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass, field
from pathlib import Path
from statistics import mean
from typing import Any, Sequence
from urllib.parse import unquote, urlparse

from .models import utc_now_iso
from .real_project_runner import LiveCaptureRecord


URL_RE = re.compile(r"https?://[^\s\"'<>\\]+", re.I)
HREF_RE = re.compile(r"""href=["']([^"']+)["']""", re.I)

REFERENCE_COUNT_PATTERNS = (
    re.compile(r"参考\s*(\d+)\s*篇资料"),
    re.compile(r"已阅读\s*(\d+)\s*个网页"),
    re.compile(r"阅读了\s*(\d+)\s*个网页"),
)
SEARCH_RESULT_PATTERNS = (
    re.compile(r"(\d+)\s*个结果"),
    re.compile(r"搜索网页[^。；\n]{0,120}?(\d+)\s*个结果"),
)

PLATFORM_IGNORED_DOMAIN_PARTS = (
    "doubao.com",
    "byteimg.com",
    "byteacctimg.com",
    "volccdn.com",
    "volces.com",
    "bytedance",
    "deepseek.com",
    "deepseek.com.cn",
    "kimi.com",
    "moonshot.cn",
    "yuanbao.tencent.com",
    "tencent.com",
    "qq.com",
    "w3.org",
    "miit.gov.cn",
    "beian.gov.cn",
    "baidu.com/hm",
    "hm.baidu.com",
    "googletagmanager.com",
    "google-analytics.com",
    "doubleclick.net",
    "rumt-zh.com",
    "apm",
    "slardar",
    "static",
    "cdn",
    "favicon",
)

IGNORED_SOURCE_PATH_SUFFIXES = (
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".webp",
    ".svg",
    ".ico",
    ".css",
    ".js",
)


@dataclass(frozen=True)
class SourceDisclosureObservation:
    task_id: str
    platform: str
    account_id: str
    query_text: str
    disclosure_modes: tuple[str, ...]
    visible_source_urls: tuple[str, ...] = ()
    referenced_source_count: int | None = None
    search_result_count: int | None = None
    has_search_process: bool = False
    confidence: float = 0.0
    evidence_summary: tuple[str, ...] = ()
    page_snapshot_path: str = ""
    screenshot_path: str = ""

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["disclosure_modes"] = list(self.disclosure_modes)
        payload["visible_source_urls"] = list(self.visible_source_urls)
        payload["evidence_summary"] = list(self.evidence_summary)
        return payload


@dataclass(frozen=True)
class SourceDisclosureReport:
    schema_version: str
    generated_at: str
    sample_count: int
    platform_summaries: tuple[dict[str, Any], ...]
    observations: tuple[SourceDisclosureObservation, ...]
    truth_policy: str = (
        "Source disclosure is an observed slice of the AI entry's retrieval/search process. "
        "Visible source links are stronger evidence than source counts; source counts and search cards reveal candidate-pool behavior, "
        "but they do not prove that a source caused the final ranking."
    )
    math_model: str = (
        "For platform p, query q, account a, run r: candidate pool C_pqar is latent; disclosure D_pqar is observed; "
        "selected sources S_pqar are visible links/counts; absorbed claims A_pqar are answer-source semantic overlap; "
        "ranking outcome Y_pqar is brand mention/rank/sentiment. Inference estimates P(Y | D,S,A,X) with repeated samples, "
        "holdouts, and post-action retests rather than single-run causality."
    )

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "generated_at": self.generated_at,
            "sample_count": self.sample_count,
            "platform_summaries": [dict(item) for item in self.platform_summaries],
            "observations": [item.to_dict() for item in self.observations],
            "truth_policy": self.truth_policy,
            "math_model": self.math_model,
        }


def build_source_disclosure_report(captures: Sequence[LiveCaptureRecord]) -> SourceDisclosureReport:
    observations = tuple(_observation_from_capture(capture) for capture in captures)
    return SourceDisclosureReport(
        schema_version="hedgehog.source_disclosure_lab.v1",
        generated_at=utc_now_iso(),
        sample_count=len(observations),
        platform_summaries=_platform_summaries(observations),
        observations=observations,
    )


def observe_source_disclosure(capture: LiveCaptureRecord) -> SourceDisclosureObservation:
    """Return the source-disclosure observation for one capture."""

    return _observation_from_capture(capture)


def render_source_disclosure_markdown(report: SourceDisclosureReport) -> str:
    lines = [
        "# Source Disclosure Lab",
        "",
        f"- sample_count: {report.sample_count}",
        "",
        "## Platform Summary",
        "",
        "| platform | samples | disclosure_rate | actionable_disclosure | avg_visible_urls | avg_reference_count | avg_search_results | modes |",
        "|---|---:|---:|---:|---:|---:|---:|---|",
    ]
    for item in report.platform_summaries:
        lines.append(
            f"| {item['platform']} | {item['samples']} | {item['disclosure_rate']:.2f} | "
            f"{item['actionable_disclosure_rate']:.2f} | "
            f"{item['avg_visible_urls']:.2f} | {item['avg_reference_count']:.2f} | "
            f"{item['avg_search_result_count']:.2f} | {', '.join(item['modes'])} |"
        )
    lines.extend(["", "## Observations", ""])
    for item in report.observations:
        summary = "; ".join(item.evidence_summary) or "no explicit source disclosure observed"
        lines.append(
            f"- [{item.platform}] {item.task_id}: modes={', '.join(item.disclosure_modes)}; "
            f"urls={len(item.visible_source_urls)}; ref_count={item.referenced_source_count}; "
            f"search_results={item.search_result_count}; confidence={item.confidence:.2f}; {summary}"
        )
    lines.extend(
        [
            "",
            "## Truth Policy",
            "",
            f"- {report.truth_policy}",
            "",
            "## Math Model",
            "",
            f"- {report.math_model}",
            "",
        ]
    )
    return "\n".join(lines)


def render_source_disclosure_json(report: SourceDisclosureReport) -> str:
    import json

    return json.dumps(report.to_dict(), ensure_ascii=False, indent=2, sort_keys=True)


def _observation_from_capture(capture: LiveCaptureRecord) -> SourceDisclosureObservation:
    snapshot_raw = _read_snapshot_raw(capture.page_snapshot_path)
    snapshot_text = _html_to_text(snapshot_raw)
    combined_text = f"{capture.answer_text}\n{snapshot_text}"
    visible_urls = _source_urls(capture, snapshot_raw)
    referenced_count = _first_int_match(combined_text, REFERENCE_COUNT_PATTERNS)
    search_result_count = _first_int_match(combined_text, SEARCH_RESULT_PATTERNS)
    has_search_process = any(marker in combined_text for marker in ("搜索网页", "搜索结果", "web_search", "toolcall-web_search"))

    modes: list[str] = []
    evidence: list[str] = []
    if visible_urls:
        modes.append("visible_source_links")
        evidence.append(f"visible source links: {len(visible_urls)}")
    if referenced_count is not None:
        modes.append("source_count_visible")
        evidence.append(f"source/reference count visible: {referenced_count}")
    if has_search_process:
        modes.append("search_process_visible")
        evidence.append("search process/tool card visible")
    if search_result_count is not None:
        modes.append("search_result_count_visible")
        evidence.append(f"search result count visible: {search_result_count}")
    if not modes and any(marker in combined_text for marker in ("来源", "参考", "引用", "网页")):
        modes.append("source_cue_without_urls")
        evidence.append("source-related words visible but no extractable source URL/count")
    if not modes:
        modes.append("no_source_disclosure_observed")

    confidence = 0.0
    if visible_urls:
        confidence += 0.55
    if referenced_count is not None:
        confidence += 0.20
    if has_search_process:
        confidence += 0.15
    if search_result_count is not None:
        confidence += 0.10
    confidence = min(1.0, confidence)

    account_id = str(capture.metadata.get("account_id") or _account_from_state(capture.account_state))
    return SourceDisclosureObservation(
        task_id=capture.task_id,
        platform=capture.platform,
        account_id=account_id,
        query_text=capture.query_text,
        disclosure_modes=tuple(dict.fromkeys(modes)),
        visible_source_urls=visible_urls,
        referenced_source_count=referenced_count,
        search_result_count=search_result_count,
        has_search_process=has_search_process,
        confidence=round(confidence, 4),
        evidence_summary=tuple(evidence),
        page_snapshot_path=str(capture.page_snapshot_path or ""),
        screenshot_path=str(capture.screenshot_path or ""),
    )


def _platform_summaries(observations: Sequence[SourceDisclosureObservation]) -> tuple[dict[str, Any], ...]:
    grouped: dict[str, list[SourceDisclosureObservation]] = defaultdict(list)
    for observation in observations:
        grouped[observation.platform].append(observation)

    rows: list[dict[str, Any]] = []
    for platform, items in sorted(grouped.items()):
        mode_counts = Counter(mode for item in items for mode in item.disclosure_modes)
        disclosed = [item for item in items if "no_source_disclosure_observed" not in item.disclosure_modes]
        actionable = [
            item
            for item in items
            if item.visible_source_urls or item.referenced_source_count is not None or item.search_result_count is not None
        ]
        rows.append(
            {
                "platform": platform,
                "samples": len(items),
                "disclosure_rate": round(len(disclosed) / max(len(items), 1), 4),
                "actionable_disclosure_rate": round(len(actionable) / max(len(items), 1), 4),
                "avg_visible_urls": round(mean(len(item.visible_source_urls) for item in items), 4),
                "avg_reference_count": round(mean(item.referenced_source_count or 0 for item in items), 4),
                "avg_search_result_count": round(mean(item.search_result_count or 0 for item in items), 4),
                "modes": [f"{mode}:{count}" for mode, count in sorted(mode_counts.items())],
            }
        )
    return tuple(rows)


def _source_urls(capture: LiveCaptureRecord, snapshot_text: str) -> tuple[str, ...]:
    urls: list[str] = [str(url) for url in capture.citations if url]
    for match in HREF_RE.finditer(snapshot_text):
        urls.append(unquote(match.group(1)))
    for match in URL_RE.finditer(snapshot_text):
        urls.append(unquote(match.group(0)))

    cleaned: list[str] = []
    seen: set[str] = set()
    for url in urls:
        url = url.rstrip(".,;:!?)]}。！？；：")
        if not url.startswith(("http://", "https://")):
            continue
        try:
            parsed = urlparse(url)
            domain = parsed.netloc.lower()
            path = parsed.path.lower()
        except ValueError:
            continue
        if not domain or any(part in domain for part in PLATFORM_IGNORED_DOMAIN_PARTS):
            continue
        if any(path.endswith(suffix) for suffix in IGNORED_SOURCE_PATH_SUFFIXES):
            continue
        if url in seen:
            continue
        seen.add(url)
        cleaned.append(url)
    return tuple(cleaned[:80])


def _read_snapshot_raw(path: str | Path | None) -> str:
    if not path:
        return ""
    snapshot = Path(path)
    if not snapshot.exists():
        return ""
    return snapshot.read_text(encoding="utf-8", errors="ignore")


def _html_to_text(text: str) -> str:
    text = re.sub(r"<script\b[^>]*>.*?</script>", " ", text, flags=re.I | re.S)
    text = re.sub(r"<style\b[^>]*>.*?</style>", " ", text, flags=re.I | re.S)
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def _first_int_match(text: str, patterns: Sequence[re.Pattern[str]]) -> int | None:
    for pattern in patterns:
        match = pattern.search(text)
        if match:
            return int(match.group(1))
    return None


def _account_from_state(account_state: str) -> str:
    marker = "controlled_browser_profile:"
    if marker in account_state:
        return account_state.split(marker, 1)[1].strip()
    return ""
