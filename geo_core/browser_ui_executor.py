"""Playwright-backed browser/App sampling executor for real AI entry captures."""

from __future__ import annotations

import csv
import json
import os
import signal
import shutil
import subprocess
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence

from .models import utc_now_iso
from .real_project_runner import LiveCaptureRecord, write_capture_record


DOMESTIC_AI_PORTALS: dict[str, str] = {
    "doubao": "https://www.doubao.com/chat/",
    "yuanbao": "https://yuanbao.tencent.com/",
    "kimi": "https://www.kimi.com/",
    "deepseek": "https://chat.deepseek.com/",
}

OVERSEAS_AI_PORTALS: dict[str, str] = {
    "chatgpt": "https://chatgpt.com/",
    "perplexity": "https://www.perplexity.ai/",
    "gemini": "https://gemini.google.com/app",
}

AI_PORTALS: dict[str, str] = {**DOMESTIC_AI_PORTALS, **OVERSEAS_AI_PORTALS}

DEFAULT_NODE_BIN = "/Users/petrarain/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node"
DEFAULT_NODE_MODULES = "/Users/petrarain/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules"
DEFAULT_MANUAL_INTERVENTION_WAIT_MS = 600000

BrowserRunner = Callable[[dict[str, Any]], Mapping[str, Any]]


@dataclass(frozen=True)
class BrowserExecutionConfig:
    output_dir: Path
    user_data_root: Path
    script_path: Path
    node_bin: str = DEFAULT_NODE_BIN
    node_modules_dir: str = DEFAULT_NODE_MODULES
    headless: bool = False
    timeout_ms: int = 45000
    input_wait_ms: int = 12000
    initial_wait_ms: int = 5000
    wait_after_submit_ms: int = 15000
    manual_intervention_wait_ms: int = DEFAULT_MANUAL_INTERVENTION_WAIT_MS
    slow_mo_ms: int = 0
    locale: str = "zh-CN"
    browser_channel: str = ""
    runner: BrowserRunner | None = None


@dataclass(frozen=True)
class BrowserCaptureResult:
    task_id: str
    platform: str
    status: str
    capture_path: str = ""
    screenshot_path: str = ""
    page_snapshot_path: str = ""
    network_log_path: str = ""
    citation_count: int = 0
    reason: str = ""
    answer_excerpt: str = ""
    captured_at: str = field(default_factory=utc_now_iso)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class BrowserSamplingRunReport:
    schema_version: str
    status: str
    task_count: int
    attempted_count: int
    completed_count: int
    manual_intervention_count: int
    dry_run: bool
    results: tuple[BrowserCaptureResult, ...]
    output_dir: str
    generated_at: str = field(default_factory=utc_now_iso)

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "status": self.status,
            "task_count": self.task_count,
            "attempted_count": self.attempted_count,
            "completed_count": self.completed_count,
            "manual_intervention_count": self.manual_intervention_count,
            "dry_run": self.dry_run,
            "results": [item.to_dict() for item in self.results],
            "output_dir": self.output_dir,
            "generated_at": self.generated_at,
            "truth_policy": (
                "Only completed web_or_app_ui/provider_api captures with screenshots or snapshots count as real target-entry evidence. "
                "Login, CAPTCHA, and missing-input cases must stay in the Human-in-the-loop queue."
            ),
        }


def load_campaign_tasks_csv(path: Path) -> tuple[dict[str, str], ...]:
    with path.open("r", encoding="utf-8", newline="") as handle:
        return tuple(dict(row) for row in csv.DictReader(handle))


def run_browser_sampling_from_csv(
    *,
    tasks_csv: Path,
    config: BrowserExecutionConfig,
    execute_limit: int = 1,
    platforms: Sequence[str] = (),
    dry_run: bool = False,
) -> BrowserSamplingRunReport:
    rows = load_campaign_tasks_csv(tasks_csv)
    selected = select_browser_sampling_tasks(rows, execute_limit=execute_limit, platforms=platforms)
    if dry_run:
        results = tuple(
            BrowserCaptureResult(
                task_id=str(row.get("task_id")),
                platform=str(row.get("platform")),
                status="dry_run_selected",
                reason="Task selected for browser sampling but not executed.",
            )
            for row in selected
        )
        return _report(results, task_count=len(selected), dry_run=True, output_dir=config.output_dir)

    results = tuple(run_browser_sampling_task(row, config) for row in selected)
    return _report(results, task_count=len(selected), dry_run=False, output_dir=config.output_dir)


def prepare_browser_login(
    *,
    platforms: Sequence[str],
    config: BrowserExecutionConfig,
    login_wait_ms: int = 600000,
    dry_run: bool = False,
) -> BrowserSamplingRunReport:
    selected = tuple(platform.lower() for platform in (platforms or tuple(DOMESTIC_AI_PORTALS)))
    valid = tuple(platform for platform in selected if platform in AI_PORTALS)
    if dry_run:
        results = tuple(
            BrowserCaptureResult(
                task_id=f"login_prepare_{platform}",
                platform=platform,
                status="dry_run_login_prepare",
                reason="Login preparation selected but not executed.",
            )
            for platform in valid
        )
        return _report(results, task_count=len(valid), dry_run=True, output_dir=config.output_dir)

    results = tuple(run_browser_login_prepare_task(platform, config, login_wait_ms=login_wait_ms) for platform in valid)
    return _report(results, task_count=len(valid), dry_run=False, output_dir=config.output_dir)


def run_browser_login_prepare_task(
    platform: str,
    config: BrowserExecutionConfig,
    *,
    login_wait_ms: int = 600000,
    account_id: str = "",
    explicit_profile_dir: str = "",
    login_phone: str = "",
) -> BrowserCaptureResult:
    portal_url = AI_PORTALS.get(platform, "")
    task_id = f"login_prepare_{account_id or platform}"
    if not portal_url:
        return BrowserCaptureResult(task_id=task_id, platform=platform, status="unsupported_platform", reason="No portal URL configured.")

    output_dir = output_dir_for(platform, config, account_id)
    profile_dir = profile_dir_for(platform, config, account_id, explicit_profile_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    profile_dir.mkdir(parents=True, exist_ok=True)
    request = {
        "taskId": task_id,
        "platform": platform,
        "portalUrl": portal_url,
        "outputDir": str(output_dir),
        "userDataDir": str(profile_dir),
        "headless": False,
        "timeoutMs": config.timeout_ms,
        "inputWaitMs": config.input_wait_ms,
        "initialWaitMs": config.initial_wait_ms,
        "waitAfterSubmitMs": config.wait_after_submit_ms,
        "manualInterventionWaitMs": config.manual_intervention_wait_ms,
        "slowMoMs": config.slow_mo_ms,
        "locale": config.locale,
        "nodeModulesDir": config.node_modules_dir,
        "loginOnly": True,
        "loginWaitMs": login_wait_ms,
    }
    if config.browser_channel:
        request["browserChannel"] = config.browser_channel
    if login_phone:
        request["loginPhone"] = login_phone
    raw = dict(config.runner(request) if config.runner else _run_playwright_sampler(request, config))
    return BrowserCaptureResult(
        task_id=task_id,
        platform=platform,
        status=str(raw.get("status") or "unknown"),
        screenshot_path=str(raw.get("screenshot_path") or ""),
        page_snapshot_path=str(raw.get("page_snapshot_path") or ""),
        network_log_path=str(raw.get("network_log_path") or ""),
        citation_count=len(tuple(raw.get("citations", ()))),
        reason=str(raw.get("reason") or ""),
        answer_excerpt="",
    )


def profile_dir_for(platform: str, config: BrowserExecutionConfig, account_id: str = "", explicit_profile_dir: str = "") -> Path:
    if explicit_profile_dir:
        return Path(explicit_profile_dir)
    if account_id:
        return config.user_data_root / platform / _safe_filename(account_id)
    return config.user_data_root / platform


def output_dir_for(platform: str, config: BrowserExecutionConfig, account_id: str = "") -> Path:
    if account_id:
        return config.output_dir / platform / _safe_filename(account_id)
    return config.output_dir / platform


def select_browser_sampling_tasks(
    rows: Sequence[Mapping[str, Any]],
    *,
    execute_limit: int,
    platforms: Sequence[str] = (),
) -> tuple[Mapping[str, Any], ...]:
    allowed = {item.lower() for item in platforms}
    selected: list[Mapping[str, Any]] = []
    for row in rows:
        platform = str(row.get("platform") or "").lower()
        if allowed and platform not in allowed:
            continue
        if platform not in AI_PORTALS:
            continue
        selected.append(row)
        if execute_limit and len(selected) >= execute_limit:
            break
    return tuple(selected)


def run_browser_sampling_task(row: Mapping[str, Any], config: BrowserExecutionConfig) -> BrowserCaptureResult:
    platform = str(row.get("platform") or "").lower()
    task_id = str(row.get("task_id") or f"{platform}_task")
    account_id = str(row.get("account_id") or "").strip()
    portal_url = AI_PORTALS.get(platform, "")
    if not portal_url:
        return BrowserCaptureResult(task_id=task_id, platform=platform, status="unsupported_platform", reason="No portal URL configured.")

    output_dir = output_dir_for(platform, config, account_id)
    profile_dir = profile_dir_for(platform, config, account_id, str(row.get("profile_dir") or ""))
    output_dir.mkdir(parents=True, exist_ok=True)
    profile_dir.mkdir(parents=True, exist_ok=True)
    request = {
        "taskId": task_id,
        "projectId": row.get("project_id"),
        "platform": platform,
        "portalUrl": portal_url,
        "queryText": row.get("query_text") or "",
        "outputDir": str(output_dir),
        "userDataDir": str(profile_dir),
        "accountId": account_id,
        "headless": config.headless,
        "timeoutMs": config.timeout_ms,
        "inputWaitMs": config.input_wait_ms,
        "initialWaitMs": config.initial_wait_ms,
        "waitAfterSubmitMs": config.wait_after_submit_ms,
        "manualInterventionWaitMs": config.manual_intervention_wait_ms,
        "slowMoMs": config.slow_mo_ms,
        "locale": config.locale,
        "nodeModulesDir": config.node_modules_dir,
    }
    if config.browser_channel:
        request["browserChannel"] = config.browser_channel
    raw = dict(config.runner(request) if config.runner else _run_playwright_sampler(request, config))
    capture = LiveCaptureRecord(
        task_id=task_id,
        project_id=str(row.get("project_id") or "unknown"),
        platform=platform,
        query_text=str(row.get("query_text") or ""),
        answer_text=str(raw.get("answer_text") or raw.get("full_page_text") or ""),
        question_type=str(row.get("query_family") or row.get("question_type") or "unknown"),
        sampling_mode="ui",
        capture_mode="web_or_app_ui" if raw.get("status") == "completed" else "browser_ui_attempt",
        round_index=int(row.get("round_index") or 1),
        session_id=str(row.get("session_id") or row.get("task_id") or ""),
        turn_index=1,
        turn_kind="main_probe",
        probe_family=str(row.get("query_family") or ""),
        variable_under_test=str(row.get("variable_under_test") or ""),
        account_state=f"controlled_browser_profile:{account_id}" if account_id else "controlled_browser_profile",
        region="CN",
        language="zh-CN",
        model_version=str(raw.get("model_version") or "web-ui-live"),
        citations=tuple(str(item) for item in raw.get("citations", ())),
        screenshot_path=raw.get("screenshot_path"),
        page_snapshot_path=raw.get("page_snapshot_path"),
        metadata={
            "browser_sampling_status": raw.get("status"),
            "browser_sampling_reason": raw.get("reason", ""),
            "portal_url": portal_url,
            "input_selector": raw.get("input_selector"),
            "submit_mode": raw.get("submit_mode"),
            "network_log_path": raw.get("network_log_path"),
            "collection_mode": row.get("collection_mode"),
            "account_id": account_id,
            "profile_dir": str(profile_dir),
        },
    )
    capture_path = output_dir / f"{_safe_filename(task_id)}.capture.json"
    write_capture_record(capture, capture_path)
    return BrowserCaptureResult(
        task_id=task_id,
        platform=platform,
        status=str(raw.get("status") or "unknown"),
        capture_path=str(capture_path),
        screenshot_path=str(raw.get("screenshot_path") or ""),
        page_snapshot_path=str(raw.get("page_snapshot_path") or ""),
        network_log_path=str(raw.get("network_log_path") or ""),
        citation_count=len(tuple(raw.get("citations", ()))),
        reason=str(raw.get("reason") or ""),
        answer_excerpt=str(capture.answer_text).replace("\n", " ")[:300],
    )


def run_browser_conversation_task(rows: Sequence[Mapping[str, Any]], config: BrowserExecutionConfig) -> tuple[BrowserCaptureResult, ...]:
    """Run main/source/weight turns in one browser conversation.

    The browser context stays open for the whole row group, so follow-up turns
    can interrogate the exact answer that turn 1 produced.
    """

    ordered = sorted(rows, key=lambda row: int(row.get("turn_index") or 1))
    if not ordered:
        return ()
    first = ordered[0]
    platform = str(first.get("platform") or "").lower()
    session_id = _session_id_for_row(first)
    account_id = str(first.get("account_id") or "").strip()
    portal_url = AI_PORTALS.get(platform, "")
    if not portal_url:
        return (
            BrowserCaptureResult(
                task_id=str(first.get("task_id") or session_id or f"{platform}_conversation"),
                platform=platform,
                status="unsupported_platform",
                reason="No portal URL configured.",
            ),
        )

    output_dir = output_dir_for(platform, config, account_id)
    profile_dir = profile_dir_for(platform, config, account_id, str(first.get("profile_dir") or ""))
    output_dir.mkdir(parents=True, exist_ok=True)
    profile_dir.mkdir(parents=True, exist_ok=True)
    request = {
        "taskId": session_id,
        "projectId": first.get("project_id"),
        "platform": platform,
        "portalUrl": portal_url,
        "outputDir": str(output_dir),
        "userDataDir": str(profile_dir),
        "accountId": account_id,
        "headless": config.headless,
        "timeoutMs": config.timeout_ms,
        "inputWaitMs": config.input_wait_ms,
        "initialWaitMs": config.initial_wait_ms,
        "waitAfterSubmitMs": config.wait_after_submit_ms,
        "manualInterventionWaitMs": config.manual_intervention_wait_ms,
        "slowMoMs": config.slow_mo_ms,
        "locale": config.locale,
        "nodeModulesDir": config.node_modules_dir,
        "freshConversation": True,
        "turns": [
            {
                "taskId": row.get("task_id") or f"{session_id}_turn_{index}",
                "queryText": row.get("query_text") or "",
                "turnIndex": int(row.get("turn_index") or index),
                "turnKind": row.get("turn_kind") or ("main_probe" if index == 1 else "followup_probe"),
            }
            for index, row in enumerate(ordered, start=1)
        ],
    }
    if config.browser_channel:
        request["browserChannel"] = config.browser_channel
    raw = dict(config.runner(request) if config.runner else _run_playwright_sampler(request, config))
    raw_turns = raw.get("turn_results") if isinstance(raw.get("turn_results"), list) else []
    if not raw_turns:
        raw_turns = [
            {
                **raw,
                "task_id": row.get("task_id"),
                "turn_index": int(row.get("turn_index") or index),
                "turn_kind": row.get("turn_kind") or ("main_probe" if index == 1 else "followup_probe"),
            }
            for index, row in enumerate(ordered, start=1)
        ]
    by_task = {str(item.get("task_id") or ""): dict(item) for item in raw_turns if isinstance(item, Mapping)}
    results: list[BrowserCaptureResult] = []
    for index, row in enumerate(ordered, start=1):
        task_id = str(row.get("task_id") or f"{session_id}_turn_{index}")
        turn_raw = by_task.get(task_id, dict(raw_turns[index - 1]) if index - 1 < len(raw_turns) else dict(raw))
        turn_raw.setdefault("task_id", task_id)
        turn_raw.setdefault("turn_index", int(row.get("turn_index") or index))
        turn_raw.setdefault("turn_kind", row.get("turn_kind") or ("main_probe" if index == 1 else "followup_probe"))
        results.append(
            _write_browser_capture_result(
                row,
                turn_raw,
                platform=platform,
                task_id=task_id,
                portal_url=portal_url,
                profile_dir=profile_dir,
                output_dir=output_dir,
                account_id=account_id,
                session_id=session_id,
            )
        )
    return tuple(results)


def _write_browser_capture_result(
    row: Mapping[str, Any],
    raw: Mapping[str, Any],
    *,
    platform: str,
    task_id: str,
    portal_url: str,
    profile_dir: Path,
    output_dir: Path,
    account_id: str,
    session_id: str = "",
) -> BrowserCaptureResult:
    turn_index = int(raw.get("turn_index") or row.get("turn_index") or 1)
    turn_kind = str(raw.get("turn_kind") or row.get("turn_kind") or ("main_probe" if turn_index == 1 else "followup_probe"))
    capture = LiveCaptureRecord(
        task_id=task_id,
        project_id=str(row.get("project_id") or "unknown"),
        platform=platform,
        query_text=str(row.get("query_text") or ""),
        answer_text=str(raw.get("answer_text") or raw.get("full_page_text") or ""),
        question_type=str(row.get("query_family") or row.get("question_type") or "unknown"),
        sampling_mode="ui",
        capture_mode="web_or_app_ui" if raw.get("status") == "completed" else "browser_ui_attempt",
        round_index=int(row.get("round_index") or 1),
        session_id=session_id or str(row.get("session_id") or _session_id_for_row(row)),
        turn_index=turn_index,
        turn_kind=turn_kind,
        probe_family=str(row.get("query_family") or row.get("probe_family") or ""),
        variable_under_test=str(row.get("variable_under_test") or ""),
        account_state=f"controlled_browser_profile:{account_id}" if account_id else "controlled_browser_profile",
        region="CN",
        language="zh-CN",
        model_version=str(raw.get("model_version") or "web-ui-live"),
        citations=tuple(str(item) for item in raw.get("citations", ())),
        screenshot_path=raw.get("screenshot_path"),
        page_snapshot_path=raw.get("page_snapshot_path"),
        metadata={
            "browser_sampling_status": raw.get("status"),
            "browser_sampling_reason": raw.get("reason", ""),
            "portal_url": portal_url,
            "input_selector": raw.get("input_selector"),
            "submit_mode": raw.get("submit_mode"),
            "network_log_path": raw.get("network_log_path"),
            "collection_mode": row.get("collection_mode"),
            "account_id": account_id,
            "profile_dir": str(profile_dir),
            "same_session_conversation": bool(session_id),
            "turn_index": turn_index,
            "turn_kind": turn_kind,
        },
    )
    capture_path = output_dir / f"{_safe_filename(task_id)}.capture.json"
    write_capture_record(capture, capture_path)
    return BrowserCaptureResult(
        task_id=task_id,
        platform=platform,
        status=str(raw.get("status") or "unknown"),
        capture_path=str(capture_path),
        screenshot_path=str(raw.get("screenshot_path") or ""),
        page_snapshot_path=str(raw.get("page_snapshot_path") or ""),
        network_log_path=str(raw.get("network_log_path") or ""),
        citation_count=len(tuple(raw.get("citations", ()))),
        reason=str(raw.get("reason") or ""),
        answer_excerpt=str(capture.answer_text).replace("\n", " ")[:300],
    )


def render_browser_sampling_markdown(report: BrowserSamplingRunReport) -> str:
    lines = [
        "# Browser/App 真实入口采样执行报告",
        "",
        f"- status: {report.status}",
        f"- selected_tasks: {report.task_count}",
        f"- attempted: {report.attempted_count}",
        f"- completed: {report.completed_count}",
        f"- manual_intervention: {report.manual_intervention_count}",
        f"- dry_run: {report.dry_run}",
        "",
        "| task_id | platform | status | citations | reason | capture | network |",
        "|---|---|---|---:|---|---|---|",
    ]
    for result in report.results:
        lines.append(
            f"| {result.task_id} | {result.platform} | {result.status} | {result.citation_count} | "
            f"{result.reason[:80].replace('|', '/')} | {result.capture_path} | {result.network_log_path} |"
        )
    lines.extend(
        [
            "",
            "## Truth Policy",
            "",
            "- Completed web/app UI captures with screenshot/page snapshot are real target-entry evidence.",
            "- Login, CAPTCHA, and missing-input cases are Human-in-the-loop tasks, not failed ranking samples.",
            "",
        ]
    )
    return "\n".join(lines)


def render_browser_sampling_json(report: BrowserSamplingRunReport) -> str:
    return json.dumps(report.to_dict(), ensure_ascii=False, indent=2, sort_keys=True)


def render_browser_login_markdown(report: BrowserSamplingRunReport) -> str:
    lines = [
        "# Browser/App 登录准备报告",
        "",
        f"- status: {report.status}",
        f"- platforms: {report.task_count}",
        f"- attempted: {report.attempted_count}",
        f"- completed: {report.completed_count}",
        f"- manual_intervention: {report.manual_intervention_count}",
        f"- dry_run: {report.dry_run}",
        "",
        "| platform | status | reason | screenshot | snapshot | network |",
        "|---|---|---|---|---|---|",
    ]
    for result in report.results:
        lines.append(
            f"| {result.platform} | {result.status} | {result.reason[:100].replace('|', '/')} | "
            f"{result.screenshot_path} | {result.page_snapshot_path} | {result.network_log_path} |"
        )
    lines.extend(
        [
            "",
            "## Login Policy",
            "",
            "- 登录态只保存在本地浏览器 profile 目录，账号、手机号、验证码、密码不写入报告。",
            "- 登录、验证码、扫码由人完成；采样器只等待并复用已登录状态。",
            "",
        ]
    )
    return "\n".join(lines)


def _run_playwright_sampler(request: Mapping[str, Any], config: BrowserExecutionConfig) -> Mapping[str, Any]:
    node_bin = config.node_bin if Path(config.node_bin).exists() else shutil.which("node")
    if not node_bin:
        return {"status": "browser_error", "reason": "node runtime not found", "answer_text": "", "citations": []}
    env = dict(os.environ)
    env["GEO_NODE_MODULES"] = config.node_modules_dir
    turn_count = len(request.get("turns") or []) or 1
    timeout_seconds = max(
        config.timeout_ms / 1000
        + config.initial_wait_ms / 1000
        + (config.input_wait_ms / 1000 + config.wait_after_submit_ms / 1000 + 15) * turn_count
        + float(request.get("loginWaitMs", 0)) / 1000
        + float(request.get("manualInterventionWaitMs", 0)) / 1000
        + 60,
        90,
    )
    command = [node_bin, str(config.script_path)]
    try:
        process = subprocess.Popen(
            command,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            env=env,
            start_new_session=True,
        )
        stdout, stderr = process.communicate(
            input=json.dumps(dict(request), ensure_ascii=False),
            timeout=timeout_seconds,
        )
    except subprocess.TimeoutExpired as error:
        _terminate_process_group(process.pid)
        stdout = (error.stdout or "").strip() if isinstance(error.stdout, str) else ""
        return {
            "status": "browser_timeout",
            "reason": f"node sampler timed out after {timeout_seconds:.1f}s",
            "answer_text": stdout[-1000:],
            "citations": [],
        }
    stdout = (stdout or "").strip()
    if not stdout:
        return {
            "status": "browser_error",
            "reason": (stderr or f"node sampler exited {process.returncode}").strip(),
            "answer_text": "",
            "citations": [],
        }
    try:
        return json.loads(stdout.splitlines()[-1])
    except json.JSONDecodeError:
        return {
            "status": "browser_error",
            "reason": f"invalid sampler JSON: {stdout[-500:]}",
            "answer_text": "",
            "citations": [],
        }


def _terminate_process_group(pid: int) -> None:
    try:
        os.killpg(pid, signal.SIGTERM)
    except ProcessLookupError:
        return
    except OSError:
        try:
            os.kill(pid, signal.SIGTERM)
        except OSError:
            return


def _report(
    results: Sequence[BrowserCaptureResult],
    *,
    task_count: int,
    dry_run: bool,
    output_dir: Path,
) -> BrowserSamplingRunReport:
    completed = sum(1 for item in results if item.status in {"completed", "login_prepare_completed"})
    manual = sum(1 for item in results if item.status == "manual_intervention_required")
    status = "completed" if completed == len(results) and results else "needs_human_intervention" if manual else "queued" if dry_run else "partial"
    return BrowserSamplingRunReport(
        schema_version="hedgehog.browser_sampling_run.v1",
        status=status,
        task_count=task_count,
        attempted_count=0 if dry_run else len(results),
        completed_count=completed,
        manual_intervention_count=manual,
        dry_run=dry_run,
        results=tuple(results),
        output_dir=str(output_dir),
    )


def _safe_filename(value: str) -> str:
    return "".join(ch if ch.isalnum() or ch in {"-", "_"} else "_" for ch in value)[:160] or "capture"


def _session_id_for_row(row: Mapping[str, Any]) -> str:
    explicit = str(row.get("session_id") or "").strip()
    if explicit:
        return explicit
    task_id = str(row.get("task_id") or "").strip()
    if "_turn_" in task_id:
        return task_id.rsplit("_turn_", 1)[0]
    platform = str(row.get("platform") or "platform").lower()
    session_index = str(row.get("session_index") or row.get("conversation_index") or "1").zfill(3)
    family = str(row.get("probe_family") or row.get("query_family") or "session")
    project_id = str(row.get("project_id") or "project")
    return f"{project_id}_{platform}_session_{session_index}_{family}"
