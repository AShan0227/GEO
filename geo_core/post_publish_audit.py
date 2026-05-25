"""Post-publish visibility checks for AI-native GEO assets."""

from __future__ import annotations

import csv
import io
import json
from dataclasses import asdict, dataclass, field
from typing import Any, Mapping, Sequence

from .models import new_id, utc_now_iso


@dataclass(frozen=True)
class PublishedAssetCheck:
    asset_id: str
    url: str
    asset_type: str
    status: str
    checks: dict[str, bool]
    evidence_refs: tuple[str, ...] = ()
    next_action: str = ""

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["evidence_refs"] = list(self.evidence_refs)
        return payload


@dataclass(frozen=True)
class PostPublishAuditReport:
    project_id: str
    status: str
    generated_at: str
    checks: tuple[PublishedAssetCheck, ...]
    report_id: str = field(default_factory=lambda: new_id("post_publish"))

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": "hedgehog.post_publish_audit.v1",
            "report_id": self.report_id,
            "project_id": self.project_id,
            "status": self.status,
            "generated_at": self.generated_at,
            "checks": [item.to_dict() for item in self.checks],
            "truth_policy": "A published draft only counts as mechanism evidence after URL access, crawl/index signal, and AI retest citation/description checks.",
        }


def build_post_publish_audit(
    publish_rows: Sequence[Mapping[str, Any]],
    *,
    project_id: str = "unknown",
    observed_url_status: Mapping[str, Mapping[str, Any]] | None = None,
) -> PostPublishAuditReport:
    observed_url_status = observed_url_status or {}
    checks = tuple(_check_publish_row(row, observed_url_status) for row in publish_rows)
    if not checks:
        status = "no_published_assets"
    elif all(item.status == "verified" for item in checks):
        status = "verified"
    elif any(item.status == "published_needs_ai_retest" for item in checks):
        status = "partial"
    else:
        status = "blocked"
    return PostPublishAuditReport(project_id=project_id, status=status, generated_at=utc_now_iso(), checks=checks)


def parse_publish_queue_csv(text: str) -> tuple[dict[str, str], ...]:
    if not text.strip():
        return ()
    return tuple(dict(row) for row in csv.DictReader(io.StringIO(text)))


def render_post_publish_markdown(report: PostPublishAuditReport) -> str:
    lines = [
        "# 刺猬发布后可见性审计",
        "",
        f"- 状态：{report.status}",
        f"- 检查资产数：{len(report.checks)}",
        "",
        "| URL/资产 | 状态 | 下一步 |",
        "|---|---|---|",
    ]
    for item in report.checks:
        lines.append(f"| {item.url or item.asset_id} | {item.status} | {item.next_action} |")
    lines.append("")
    return "\n".join(lines)


def render_post_publish_json(report: PostPublishAuditReport) -> str:
    return json.dumps(report.to_dict(), ensure_ascii=False, indent=2, sort_keys=True)


def _check_publish_row(
    row: Mapping[str, Any],
    observed_url_status: Mapping[str, Mapping[str, Any]],
) -> PublishedAssetCheck:
    asset_id = str(row.get("asset") or row.get("path") or row.get("asset_id") or new_id("asset"))
    url = str(row.get("published_url") or row.get("url") or "")
    asset_type = str(row.get("asset_type") or row.get("target") or row.get("publish_target") or "unknown")
    observed = observed_url_status.get(url, {}) if url else {}
    checks = {
        "url_present": bool(url),
        "http_2xx": bool(observed.get("http_2xx")),
        "crawl_allowed": bool(observed.get("crawl_allowed")),
        "schema_valid": bool(observed.get("schema_valid")) if "schema" in asset_id or "schema" in asset_type else True,
        "index_submitted": bool(observed.get("index_submitted")),
        "ai_retest_done": bool(observed.get("ai_retest_done")),
        "ai_cited_or_reflected": bool(observed.get("ai_cited_or_reflected")),
    }
    if not checks["url_present"]:
        status = "waiting_for_published_url"
        next_action = "发布后回填 URL，才能进入抓取、索引和 AI 复测。"
    elif checks["http_2xx"] and checks["crawl_allowed"] and checks["index_submitted"] and checks["ai_cited_or_reflected"]:
        status = "verified"
        next_action = "进入 Day 7/14/30 同问题复测和策略记忆更新。"
    elif checks["http_2xx"] and checks["crawl_allowed"]:
        status = "published_needs_ai_retest"
        next_action = "提交索引/IndexNow 后做 AI 引用和排序复测。"
    else:
        status = "published_but_not_visible"
        next_action = "检查 robots、noindex、登录墙、404/5xx、canonical 和页面渲染。"
    return PublishedAssetCheck(
        asset_id=asset_id,
        url=url,
        asset_type=asset_type,
        status=status,
        checks=checks,
        evidence_refs=tuple(str(item) for item in observed.get("evidence_refs", ()) if item),
        next_action=next_action,
    )
