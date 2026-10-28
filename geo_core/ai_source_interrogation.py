"""Treat AI self-reported sources as leads that must be verified."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from typing import Any, Literal

from .models import utc_now_iso
from .source_reliability import SourceObservation, reliability_gate


LeadStatus = Literal["lead_only", "corroborated", "explicitly_cited", "contradicted"]

URL_RE = re.compile(r"https?://[^\s\]\)>,;\"']*[A-Za-z0-9/#=_-]", re.IGNORECASE)

SELF_REPORT_PROMPT = """请只基于你实际检索或实际引用过的信息回答。
列出你用于回答上一个问题的来源，格式为：
- source_url:
  source_title:
  supported_claim:
  confidence:

注意：如果你不确定来源，请写 unknown，不要编造。"""


@dataclass(frozen=True)
class SelfReportedSourceLead:
    lead_id: str
    raw_text: str
    url: str | None = None
    title: str = ""
    supported_claim: str = ""
    platform: str = "unknown"
    captured_at: str = field(default_factory=utc_now_iso)
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class SourceLeadAssessment:
    lead: SelfReportedSourceLead
    status: LeadStatus
    reliability_observation: SourceObservation
    reasons: tuple[str, ...]

    @property
    def can_support_deterministic_output(self) -> bool:
        return reliability_gate([self.reliability_observation]).deterministic_allowed


def build_source_interrogation_prompt(previous_query: str, previous_answer: str) -> str:
    return (
        f"上一个问题：{previous_query}\n\n"
        f"上一个回答：{previous_answer}\n\n"
        f"{SELF_REPORT_PROMPT}"
    )


def extract_self_reported_source_leads(
    text: str,
    *,
    platform: str = "unknown",
) -> list[SelfReportedSourceLead]:
    leads: list[SelfReportedSourceLead] = []
    for index, match in enumerate(URL_RE.finditer(text), start=1):
        url = match.group(0).rstrip(".,;:!?)]}。！？；：")
        line = _line_for_offset(text, match.start())
        leads.append(
            SelfReportedSourceLead(
                lead_id=f"self_report_{platform}_{index}",
                raw_text=line,
                url=url,
                title=_extract_title(line, url),
                supported_claim=_extract_supported_claim(line),
                platform=platform,
            )
        )
    if leads:
        return leads

    compact = text.strip()
    if compact:
        leads.append(
            SelfReportedSourceLead(
                lead_id=f"self_report_{platform}_unknown_1",
                raw_text=compact,
                platform=platform,
                metadata={"no_url": True},
            )
        )
    return leads


def assess_self_reported_source_leads(
    leads: list[SelfReportedSourceLead],
    *,
    explicit_citation_urls: set[str] | None = None,
    verified_urls: set[str] | None = None,
    contradicted_urls: set[str] | None = None,
    claim_match_by_url: dict[str, float] | None = None,
) -> list[SourceLeadAssessment]:
    explicit_citation_urls = explicit_citation_urls or set()
    verified_urls = verified_urls or set()
    contradicted_urls = contradicted_urls or set()
    claim_match_by_url = claim_match_by_url or {}

    assessments: list[SourceLeadAssessment] = []
    for lead in leads:
        url = lead.url or ""
        claim_confidence = claim_match_by_url.get(url, 0.0)
        if url in contradicted_urls:
            status: LeadStatus = "contradicted"
            verification_status = "contradicted"
            reasons = ("AI self-reported source conflicts with verified crawl or claim evidence.",)
        elif url and url in explicit_citation_urls:
            status = "explicitly_cited"
            verification_status = "corroborated"
            reasons = ("Source was also observed as an explicit AI citation.",)
        elif url and (url in verified_urls or claim_confidence >= 0.6):
            status = "corroborated"
            verification_status = "corroborated"
            reasons = ("Source lead is corroborated by collected page evidence or claim-source matching.",)
        else:
            status = "lead_only"
            verification_status = "unverified"
            reasons = ("AI self-report is not treated as evidence until independently verified.",)

        assessments.append(
            SourceLeadAssessment(
                lead=lead,
                status=status,
                reliability_observation=SourceObservation(
                    source_id=lead.lead_id,
                    source_kind="ai_self_report",
                    tier="D",
                    verification_status=verification_status,  # type: ignore[arg-type]
                    url=lead.url,
                    platform=lead.platform,
                    claim_match_confidence=claim_confidence,
                    explicit_citation=status == "explicitly_cited",
                    customer_controlled=False,
                    captured_at=lead.captured_at,
                    metadata={"raw_text": lead.raw_text, **lead.metadata},
                ),
                reasons=reasons,
            )
        )
    return assessments


def serialize_source_lead_assessments(assessments: list[SourceLeadAssessment]) -> dict[str, Any]:
    return {
        "schema_version": "geo.ai_source_interrogation.v1",
        "truth_policy": "AI self-reported sources are leads, not deterministic evidence.",
        "assessments": [
            {
                "lead": asdict(item.lead),
                "status": item.status,
                "reliability_observation": asdict(item.reliability_observation)
                | {"reliability_score": item.reliability_observation.reliability_score},
                "reasons": list(item.reasons),
                "can_support_deterministic_output": item.can_support_deterministic_output,
            }
            for item in assessments
        ],
    }


def _line_for_offset(text: str, offset: int) -> str:
    start = text.rfind("\n", 0, offset) + 1
    end = text.find("\n", offset)
    if end == -1:
        end = len(text)
    return text[start:end].strip()


def _extract_title(line: str, url: str) -> str:
    without_url = line.replace(url, "").strip(" -:|")
    return without_url[:120]


def _extract_supported_claim(line: str) -> str:
    lowered = line.lower()
    for marker in ("supported_claim:", "claim:", "支持:", "支撑:"):
        index = lowered.find(marker.lower())
        if index >= 0:
            return line[index + len(marker) :].strip()
    return ""
