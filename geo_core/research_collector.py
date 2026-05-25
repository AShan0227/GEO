"""Free-first research and AI app capture collection.

The collector is intentionally adapter-based. Early tests can use GPT CLI,
seeded free/public pages, web/app copy-paste captures, and manual fallback.
Production can later replace each adapter with paid search APIs, browser
automation, device farms, or provider APIs without changing the evidence model.
"""

from __future__ import annotations

import hashlib
import html
import os
import re
import shlex
import subprocess
from dataclasses import asdict, dataclass, field
from typing import Any, Callable, Iterable, Mapping, Sequence

from .models import new_id, utc_now_iso


URL_RE = re.compile(r"https?://[^\s<>\]\)\"']+", re.IGNORECASE)


@dataclass(frozen=True)
class ResearchQuery:
    text: str
    brand: str = ""
    market: str = "unknown"
    intent: str = "general"
    priority: float = 1.0
    query_id: str = field(default_factory=lambda: new_id("rq"))


@dataclass(frozen=True)
class ResearchArtifact:
    channel: str
    source_type: str
    query_text: str
    title: str
    text: str
    raw_output: str = ""
    url: str | None = None
    evidence_tier: str = "lead"
    artifact_id: str = field(default_factory=lambda: new_id("ra"))
    captured_at: str = field(default_factory=utc_now_iso)
    content_hash: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.content_hash:
            object.__setattr__(self, "content_hash", content_hash(self.raw_output or self.text or self.url or ""))

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class WebAppCapture:
    platform: str
    query_text: str
    answer_text: str
    citations: tuple[str, ...] = ()
    capture_mode: str = "web_or_app_ui"
    account_label: str = "controlled_account"
    region: str = "unknown"
    language: str = "unknown"
    model_version: str = "unknown"
    screenshot_path: str | None = None
    page_snapshot_path: str | None = None
    capture_id: str = field(default_factory=lambda: new_id("cap"))
    captured_at: str = field(default_factory=utc_now_iso)
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def has_snapshot(self) -> bool:
        return bool(self.screenshot_path or self.page_snapshot_path)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class CollectorIssue:
    issue_id: str
    severity: str
    message: str
    blocking: bool = False

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class CollectorResult:
    status: str
    artifacts: tuple[ResearchArtifact, ...] = ()
    captures: tuple[WebAppCapture, ...] = ()
    issues: tuple[CollectorIssue, ...] = ()
    next_actions: tuple[str, ...] = ()
    replacement_map: dict[str, str] = field(default_factory=dict)

    @property
    def artifact_count(self) -> int:
        return len(self.artifacts)

    @property
    def capture_count(self) -> int:
        return len(self.captures)

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": "geo.research_collection.v1",
            "status": self.status,
            "artifact_count": self.artifact_count,
            "capture_count": self.capture_count,
            "artifacts": [item.to_dict() for item in self.artifacts],
            "captures": [item.to_dict() for item in self.captures],
            "issues": [item.to_dict() for item in self.issues],
            "next_actions": list(self.next_actions),
            "replacement_map": dict(self.replacement_map),
        }


class GPTCliResearchCollector:
    """Run a configured GPT CLI command and store its transcript as evidence.

    The command can be supplied as a list, as a shell-style string, or through
    GEO_GPT_CLI_CMD. If a command part contains ``{query}``, it is replaced with
    the full research prompt; otherwise the prompt is appended as the last arg.
    """

    channel = "gpt_cli"

    def __init__(
        self,
        command: str | Sequence[str] | None = None,
        *,
        timeout_seconds: int = 90,
        env: Mapping[str, str] | None = None,
    ) -> None:
        raw_command = command if command is not None else os.getenv("GEO_GPT_CLI_CMD")
        if isinstance(raw_command, str):
            self.command = tuple(shlex.split(raw_command))
        else:
            self.command = tuple(raw_command or ())
        self.timeout_seconds = timeout_seconds
        self.env = dict(env or os.environ)

    def is_configured(self) -> bool:
        return bool(self.command)

    def collect(self, query: ResearchQuery) -> CollectorResult:
        if not self.is_configured():
            return CollectorResult(
                status="partial",
                issues=(
                    CollectorIssue(
                        "gpt_cli_not_configured",
                        "warn",
                        "GEO_GPT_CLI_CMD or explicit GPT CLI command is not configured; use free/public or manual fallback.",
                    ),
                ),
                next_actions=("configure GPT CLI command or keep using web/app/manual capture fallback",),
                replacement_map=FREE_FIRST_REPLACEMENT_MAP,
            )

        prompt = build_gpt_cli_research_prompt(query)
        cmd = _fill_or_append_query(self.command, prompt)
        try:
            completed = subprocess.run(
                cmd,
                check=False,
                capture_output=True,
                text=True,
                timeout=self.timeout_seconds,
                env=self.env,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            return CollectorResult(
                status="partial",
                issues=(CollectorIssue("gpt_cli_failed", "warn", str(exc)),),
                next_actions=("fall back to web/app capture and free public pages",),
                replacement_map=FREE_FIRST_REPLACEMENT_MAP,
            )

        raw = (completed.stdout or "").strip()
        stderr = (completed.stderr or "").strip()
        issues: list[CollectorIssue] = []
        if completed.returncode != 0:
            issues.append(CollectorIssue("gpt_cli_nonzero_exit", "warn", stderr or f"exit={completed.returncode}"))
        if not raw:
            issues.append(CollectorIssue("gpt_cli_empty_output", "warn", "GPT CLI returned no stdout."))

        artifacts: list[ResearchArtifact] = []
        if raw:
            artifacts.append(
                ResearchArtifact(
                    channel=self.channel,
                    source_type="ai_search_transcript",
                    query_text=query.text,
                    title=f"GPT CLI research: {query.text}",
                    text=raw,
                    raw_output=raw,
                    evidence_tier="lead",
                    metadata={"brand": query.brand, "market": query.market, "stderr": stderr, "returncode": completed.returncode},
                )
            )
            for index, url in enumerate(extract_urls(raw), start=1):
                artifacts.append(
                    ResearchArtifact(
                        channel=self.channel,
                        source_type="candidate_url_lead",
                        query_text=query.text,
                        title=f"GPT CLI URL lead {index}",
                        text=url,
                        raw_output=raw,
                        url=url,
                        evidence_tier="lead",
                        metadata={"derived_from": "gpt_cli_transcript"},
                    )
                )

        status = "completed" if artifacts and not any(item.blocking for item in issues) else "partial"
        return CollectorResult(
            status=status,
            artifacts=tuple(artifacts),
            issues=tuple(issues),
            replacement_map=FREE_FIRST_REPLACEMENT_MAP,
        )


FetchText = Callable[[str], str]


class FreeSearchCollector:
    """Collect free/public page snapshots from seeded URLs or injected fetchers."""

    channel = "free_public_search"

    def __init__(
        self,
        *,
        fetcher: FetchText | None = None,
        seed_pages: Mapping[str, str] | None = None,
        search_command: str | Sequence[str] | None = None,
        timeout_seconds: int = 45,
    ) -> None:
        self.fetcher = fetcher
        self.seed_pages = dict(seed_pages or {})
        raw_command = search_command if search_command is not None else os.getenv("GEO_FREE_SEARCH_CMD")
        if isinstance(raw_command, str):
            self.search_command = tuple(shlex.split(raw_command))
        else:
            self.search_command = tuple(raw_command or ())
        self.timeout_seconds = timeout_seconds

    def collect(self, query: ResearchQuery, urls: Iterable[str] = ()) -> CollectorResult:
        issues: list[CollectorIssue] = []
        search_leads: list[ResearchArtifact] = []
        urls_tuple = tuple(urls) or tuple(self.seed_pages)
        if not urls_tuple and self.search_command:
            search = self._run_search_command(query)
            search_leads.extend(search.artifacts)
            issues.extend(search.issues)
            urls_tuple = tuple(item.url for item in search.artifacts if item.url)
        if not urls_tuple:
            return CollectorResult(
                status="partial",
                issues=(
                    CollectorIssue(
                        "free_search_seed_required",
                        "warn",
                        "No free/public URLs were supplied. Early mode uses seeded URLs, official pages, exports, or self-hosted search.",
                    ),
                ),
                next_actions=("seed official site, competitor pages, search exports, or self-hosted SearXNG/Common Crawl candidates",),
                replacement_map=FREE_FIRST_REPLACEMENT_MAP,
            )

        artifacts: list[ResearchArtifact] = []
        for url in urls_tuple:
            try:
                raw = self.seed_pages[url] if url in self.seed_pages else self._fetch(url)
            except Exception as exc:  # pragma: no cover - exercised through behavior, not exception class.
                if url:
                    artifacts.append(
                        ResearchArtifact(
                            channel=self.channel,
                            source_type="search_result_url_lead",
                            query_text=query.text,
                            title=f"Free search URL lead: {url}",
                            text=url,
                            url=url,
                            evidence_tier="lead",
                            metadata={"fetch_status": "not_fetched", "reason": str(exc)},
                        )
                    )
                issues.append(CollectorIssue("public_page_fetch_failed", "warn", f"{url}: {exc}"))
                continue
            title = extract_title(raw) or url
            text = clean_html_text(raw)
            artifacts.append(
                ResearchArtifact(
                    channel=self.channel,
                    source_type="public_web_snapshot",
                    query_text=query.text,
                    title=title,
                    text=text,
                    raw_output=raw,
                    url=url,
                    evidence_tier="public_candidate",
                    metadata={"brand": query.brand, "market": query.market},
                )
            )

        for lead in search_leads:
            if lead.url not in {item.url for item in artifacts}:
                artifacts.append(lead)
        status = "completed" if artifacts and not any(item.blocking for item in issues) else "partial"
        return CollectorResult(
            status=status,
            artifacts=tuple(artifacts),
            issues=tuple(issues),
            replacement_map=FREE_FIRST_REPLACEMENT_MAP,
        )

    def _fetch(self, url: str) -> str:
        if not self.fetcher:
            raise RuntimeError("fetcher is not configured for live public page collection")
        return self.fetcher(url)

    def _run_search_command(self, query: ResearchQuery) -> CollectorResult:
        prompt = query.text
        cmd = _fill_or_append_query(self.search_command, prompt)
        try:
            completed = subprocess.run(cmd, check=False, capture_output=True, text=True, timeout=self.timeout_seconds)
        except (OSError, subprocess.TimeoutExpired) as exc:
            return CollectorResult(status="partial", issues=(CollectorIssue("free_search_command_failed", "warn", str(exc)),))
        raw = (completed.stdout or "").strip()
        issues: list[CollectorIssue] = []
        if completed.returncode != 0:
            issues.append(CollectorIssue("free_search_nonzero_exit", "warn", (completed.stderr or "").strip() or f"exit={completed.returncode}"))
        artifacts = [
            ResearchArtifact(
                channel=self.channel,
                source_type="search_result_url_lead",
                query_text=query.text,
                title=f"Free search URL lead {index}",
                text=url,
                raw_output=raw,
                url=url,
                evidence_tier="lead",
                metadata={"search_command_configured": True},
            )
            for index, url in enumerate(extract_urls(raw), start=1)
        ]
        if not artifacts:
            issues.append(CollectorIssue("free_search_no_urls", "warn", "Free search command returned no URLs."))
        return CollectorResult(status="completed" if artifacts else "partial", artifacts=tuple(artifacts), issues=tuple(issues))


class ManualFallbackCollector:
    """Turn operator-entered answers into structured, auditable artifacts."""

    channel = "manual_fallback"

    def collect_answer(
        self,
        query: ResearchQuery,
        answer_text: str,
        *,
        platform: str = "unknown",
        screenshot_path: str | None = None,
        page_snapshot_path: str | None = None,
        citations: Iterable[str] = (),
    ) -> CollectorResult:
        capture = record_web_app_capture(
            platform=platform,
            query_text=query.text,
            answer_text=answer_text,
            citations=tuple(citations),
            capture_mode="manual_fallback",
            screenshot_path=screenshot_path,
            page_snapshot_path=page_snapshot_path,
            metadata={"collector": self.channel, "brand": query.brand, "market": query.market},
        )
        artifacts = capture_to_artifacts(capture, channel=self.channel)
        return CollectorResult(
            status="completed",
            artifacts=artifacts,
            captures=(capture,),
            replacement_map=FREE_FIRST_REPLACEMENT_MAP,
        )


class ResearchCollectionOrchestrator:
    """Coordinate GPT CLI, free/public pages, web/app captures, and fallback."""

    def __init__(
        self,
        *,
        gpt_cli: GPTCliResearchCollector | None = None,
        free_search: FreeSearchCollector | None = None,
        manual_fallback: ManualFallbackCollector | None = None,
    ) -> None:
        self.gpt_cli = gpt_cli or GPTCliResearchCollector()
        self.free_search = free_search or FreeSearchCollector()
        self.manual_fallback = manual_fallback or ManualFallbackCollector()

    def collect(
        self,
        query: ResearchQuery,
        *,
        use_gpt_cli: bool = True,
        free_public_urls: Iterable[str] = (),
        web_app_captures: Iterable[WebAppCapture] = (),
        manual_answers: Iterable[Mapping[str, Any] | str] = (),
    ) -> CollectorResult:
        artifacts: list[ResearchArtifact] = []
        captures: list[WebAppCapture] = []
        issues: list[CollectorIssue] = []
        next_actions: list[str] = []

        if use_gpt_cli:
            result = self.gpt_cli.collect(query)
            artifacts.extend(result.artifacts)
            captures.extend(result.captures)
            issues.extend(result.issues)
            next_actions.extend(result.next_actions)

        result = self.free_search.collect(query, free_public_urls)
        artifacts.extend(result.artifacts)
        captures.extend(result.captures)
        issues.extend(result.issues)
        next_actions.extend(result.next_actions)

        for capture in web_app_captures:
            captures.append(capture)
            artifacts.extend(capture_to_artifacts(capture, channel="web_app_capture"))

        for answer in manual_answers:
            if isinstance(answer, str):
                result = self.manual_fallback.collect_answer(query, answer)
            else:
                result = self.manual_fallback.collect_answer(
                    query,
                    str(answer.get("answer_text", "")),
                    platform=str(answer.get("platform", "unknown")),
                    screenshot_path=answer.get("screenshot_path"),
                    page_snapshot_path=answer.get("page_snapshot_path"),
                    citations=answer.get("citations", ()),
                )
            artifacts.extend(result.artifacts)
            captures.extend(result.captures)
            issues.extend(result.issues)
            next_actions.extend(result.next_actions)

        if artifacts or captures:
            status = "partial" if any(item.blocking for item in issues) else "completed"
        else:
            status = "blocked" if any(item.blocking for item in issues) else "partial"
        return CollectorResult(
            status=status,
            artifacts=tuple(artifacts),
            captures=tuple(captures),
            issues=tuple(issues),
            next_actions=tuple(dict.fromkeys(next_actions)),
            replacement_map=FREE_FIRST_REPLACEMENT_MAP,
        )


FREE_FIRST_REPLACEMENT_MAP: dict[str, str] = {
    "gpt_cli": "Replace with governed OpenAI/Responses or enterprise ChatGPT connector when account/API policy is ready.",
    "free_public_search": "Replace seeded public URLs with paid SERP/search APIs, self-hosted SearXNG, Common Crawl pipelines, or crawler queue.",
    "web_app_capture": "Replace operator copy-paste with browser automation, app-device capture, screenshot storage, and session metadata capture.",
    "manual_fallback": "Keep as Human-in-the-loop exception queue for CAPTCHA, login, legal/factual review, and platform policy friction.",
}


def build_free_first_collection_plan() -> dict[str, Any]:
    return {
        "schema_version": "geo.free_first_collection_plan.v1",
        "principle": "GPT CLI + free search + web/app sampling + manual fallback now; production adapters later.",
        "human_model": "Human-in-the-loop, not Human-first",
        "channels": [
            {"channel": "gpt_cli", "current_mode": "local CLI transcript", "evidence": "ai_search_transcript"},
            {"channel": "free_public_search", "current_mode": "seed URLs/public snapshots", "evidence": "public_web_snapshot"},
            {"channel": "web_app_capture", "current_mode": "UI/App answer plus screenshot/page snapshot", "evidence": "web_app_capture"},
            {"channel": "manual_fallback", "current_mode": "operator exception queue", "evidence": "manual_raw_answer"},
        ],
        "replacement_map": dict(FREE_FIRST_REPLACEMENT_MAP),
    }


def build_gpt_cli_research_prompt(query: ResearchQuery) -> str:
    brand_part = f"Brand: {query.brand}\n" if query.brand else ""
    return (
        "You are collecting GEO sampling intelligence. Return concise findings with source URLs. "
        "Separate observed facts from guesses. Do not claim causal ranking effects.\n"
        f"{brand_part}Market: {query.market}\nIntent: {query.intent}\nQuery: {query.text}"
    )


def record_web_app_capture(
    *,
    platform: str,
    query_text: str,
    answer_text: str,
    citations: Iterable[str] = (),
    capture_mode: str = "web_or_app_ui",
    account_label: str = "controlled_account",
    region: str = "unknown",
    language: str = "unknown",
    model_version: str = "unknown",
    screenshot_path: str | None = None,
    page_snapshot_path: str | None = None,
    metadata: Mapping[str, Any] | None = None,
) -> WebAppCapture:
    return WebAppCapture(
        platform=platform,
        query_text=query_text,
        answer_text=answer_text,
        citations=tuple(citations),
        capture_mode=capture_mode,
        account_label=account_label,
        region=region,
        language=language,
        model_version=model_version,
        screenshot_path=screenshot_path,
        page_snapshot_path=page_snapshot_path,
        metadata=dict(metadata or {}),
    )


def capture_to_artifacts(capture: WebAppCapture, *, channel: str = "web_app_capture") -> tuple[ResearchArtifact, ...]:
    artifacts: list[ResearchArtifact] = [
        ResearchArtifact(
            channel=channel,
            source_type="raw_answer",
            query_text=capture.query_text,
            title=f"{capture.platform} answer capture",
            text=capture.answer_text,
            raw_output=capture.answer_text,
            evidence_tier="observed_ui",
            metadata=_capture_metadata(capture),
        )
    ]
    for index, url in enumerate(capture.citations, start=1):
        artifacts.append(
            ResearchArtifact(
                channel=channel,
                source_type="explicit_citation",
                query_text=capture.query_text,
                title=f"{capture.platform} citation {index}",
                text=url,
                url=url,
                evidence_tier="observed_ui",
                metadata={"capture_id": capture.capture_id, "platform": capture.platform},
            )
        )
    if capture.screenshot_path:
        artifacts.append(
            ResearchArtifact(
                channel=channel,
                source_type="screenshot",
                query_text=capture.query_text,
                title=f"{capture.platform} screenshot",
                text=capture.screenshot_path,
                url=None,
                evidence_tier="observed_ui",
                metadata={"capture_id": capture.capture_id, "path": capture.screenshot_path},
            )
        )
    if capture.page_snapshot_path:
        artifacts.append(
            ResearchArtifact(
                channel=channel,
                source_type="page_snapshot",
                query_text=capture.query_text,
                title=f"{capture.platform} page snapshot",
                text=capture.page_snapshot_path,
                url=None,
                evidence_tier="observed_ui",
                metadata={"capture_id": capture.capture_id, "path": capture.page_snapshot_path},
            )
        )
    return tuple(artifacts)


def extract_urls(text: str) -> tuple[str, ...]:
    urls = [match.group(0).rstrip(".,;:") for match in URL_RE.finditer(text or "")]
    return tuple(dict.fromkeys(urls))


def extract_title(raw: str) -> str:
    match = re.search(r"<title[^>]*>(.*?)</title>", raw or "", flags=re.IGNORECASE | re.DOTALL)
    return clean_html_text(match.group(1)) if match else ""


def clean_html_text(raw: str) -> str:
    text = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", raw or "", flags=re.IGNORECASE | re.DOTALL)
    text = re.sub(r"<[^>]+>", " ", text)
    text = html.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def content_hash(value: str) -> str:
    return hashlib.sha256((value or "").encode("utf-8")).hexdigest()


def _fill_or_append_query(command: Sequence[str], prompt: str) -> list[str]:
    filled = [part.replace("{query}", prompt) for part in command]
    if any("{query}" in part for part in command):
        return filled
    return [*filled, prompt]


def _capture_metadata(capture: WebAppCapture) -> dict[str, Any]:
    return {
        "capture_id": capture.capture_id,
        "platform": capture.platform,
        "capture_mode": capture.capture_mode,
        "account_label": capture.account_label,
        "region": capture.region,
        "language": capture.language,
        "model_version": capture.model_version,
        "screenshot_path": capture.screenshot_path,
        "page_snapshot_path": capture.page_snapshot_path,
        **capture.metadata,
    }
