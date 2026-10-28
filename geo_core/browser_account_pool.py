"""Account pool, profile leases, and parallel browser sampling for AI entries."""

from __future__ import annotations

import json
import re
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Mapping, Sequence

from .browser_ui_executor import (
    AI_PORTALS,
    BrowserCaptureResult,
    BrowserExecutionConfig,
    load_campaign_tasks_csv,
    output_dir_for,
    profile_dir_for,
    run_browser_login_prepare_task,
    run_browser_conversation_task,
    run_browser_sampling_task,
)
from .models import utc_now_iso


SENSITIVE_KEY_RE = re.compile(
    r"(password|secret|token|api[_-]?key|cookie|sms|otp|phone|email|mobile|验证码|密码|密钥|令牌|手机号|邮箱)",
    re.I,
)
EMAIL_RE = re.compile(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}")
CN_PHONE_RE = re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)")

ACTIVE_ACCOUNT_STATUSES = {"active", "ready", "warming", "canary"}

SAFETY_STAGE_RUN_LIMITS = {
    "canary": 3,
    "new": 3,
    "warming": 20,
    "active": 80,
    "trusted": 120,
}

PLATFORM_WORKER_LIMITS = {
    "doubao": 3,
    "yuanbao": 2,
    "deepseek": 2,
    "kimi": 6,
    "chatgpt": 2,
    "perplexity": 2,
    "gemini": 2,
}

ACCOUNT_PAUSE_STATUSES = {
    "manual_intervention_required",
    "account_suspended",
    "browser_error",
    "submitted_no_answer_detected",
}


@dataclass(frozen=True)
class BrowserAccount:
    account_id: str
    platform: str
    label: str = ""
    status: str = "active"
    profile_dir: str = ""
    region: str = "CN"
    language: str = "zh-CN"
    max_concurrent_sessions: int = 1
    daily_task_limit: int = 80
    cooldown_seconds: int = 60
    safety_stage: str = "active"
    per_run_task_limit: int = 0
    browser_error_pause_threshold: int = 1
    submitted_no_answer_pause_threshold: int = 1
    login_state: str = "unknown"
    notes: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class AccountTaskAssignment:
    task: Mapping[str, Any]
    account: BrowserAccount
    profile_dir: str
    output_dir: str
    lease_id: str
    turns: tuple[Mapping[str, Any], ...] = ()

    def to_row(self) -> dict[str, Any]:
        row = dict(self.task)
        row["account_id"] = self.account.account_id
        row["profile_dir"] = self.profile_dir
        row["session_id"] = self.lease_id
        return row

    def to_turn_rows(self) -> tuple[dict[str, Any], ...]:
        source_rows = self.turns or (self.task,)
        rows: list[dict[str, Any]] = []
        session_id = str(self.task.get("session_id") or self.lease_id)
        for row in source_rows:
            enriched = dict(row)
            enriched["account_id"] = self.account.account_id
            enriched["profile_dir"] = self.profile_dir
            enriched["session_id"] = session_id
            rows.append(enriched)
        return tuple(rows)

    def to_dict(self) -> dict[str, Any]:
        return {
            "task_id": self.task.get("task_id"),
            "session_id": self.task.get("session_id") or self.lease_id,
            "platform": self.task.get("platform"),
            "query_text": self.task.get("query_text"),
            "account_id": self.account.account_id,
            "profile_dir": self.profile_dir,
            "output_dir": self.output_dir,
            "lease_id": self.lease_id,
            "turn_count": len(self.turns) if self.turns else 1,
            "turn_task_ids": [item.get("task_id") for item in self.turns],
        }


@dataclass(frozen=True)
class AccountHealthEvent:
    account_id: str
    platform: str
    task_id: str
    status: str
    reason_code: str
    recommended_action: str
    reason_excerpt: str = ""
    detected_at: str = field(default_factory=utc_now_iso)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class AccountPoolRunReport:
    schema_version: str
    status: str
    task_count: int
    account_count: int
    max_workers: int
    attempted_count: int
    completed_count: int
    manual_intervention_count: int
    dry_run: bool
    assignments: tuple[AccountTaskAssignment, ...]
    results: tuple[BrowserCaptureResult, ...]
    account_health_events: tuple[AccountHealthEvent, ...] = ()
    missing_account_platforms: tuple[str, ...] = ()
    safety_summary: Mapping[str, Any] = field(default_factory=dict)
    generated_at: str = field(default_factory=utc_now_iso)

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "status": self.status,
            "task_count": self.task_count,
            "account_count": self.account_count,
            "max_workers": self.max_workers,
            "attempted_count": self.attempted_count,
            "completed_count": self.completed_count,
            "manual_intervention_count": self.manual_intervention_count,
            "dry_run": self.dry_run,
            "assignments": [item.to_dict() for item in self.assignments],
            "results": [item.to_dict() for item in self.results],
            "account_health_events": [item.to_dict() for item in self.account_health_events],
            "missing_account_platforms": list(self.missing_account_platforms),
            "safety_summary": dict(self.safety_summary),
            "generated_at": self.generated_at,
            "truth_policy": (
                "Each AI account owns exactly one persistent browser profile lease at a time. "
                "Parallelism comes from more accounts/profiles, not multiple concurrent tasks on one account. "
                "Account-health controls must use compliant cooldowns, health checks, and Human-in-the-loop pauses; "
                "do not add unrelated filler prompts to imitate a human user or evade platform protections."
            ),
        }


def account_pool_template(
    *,
    platforms: Sequence[str],
    accounts_per_platform: int,
    user_data_root: Path,
) -> dict[str, Any]:
    accounts: list[dict[str, Any]] = []
    for platform in platforms:
        normalized = platform.lower()
        if normalized not in AI_PORTALS:
            continue
        for index in range(1, accounts_per_platform + 1):
            account_id = f"{normalized}_a{index:02d}"
            accounts.append(
                BrowserAccount(
                    account_id=account_id,
                    platform=normalized,
                    label=f"{normalized} account {index}",
                    profile_dir=str(user_data_root / normalized / account_id),
                    status="needs_login",
                    safety_stage="canary",
                    per_run_task_limit=3,
                    cooldown_seconds=_default_platform_cooldown(normalized),
                    login_state="manual_login_required",
                    notes="After human login, set status to ready; keep safety_stage canary until healthcheck and small-batch pass.",
                ).to_dict()
            )
    return {
        "schema_version": "hedgehog.browser_account_pool.v1",
        "generated_at": utc_now_iso(),
        "accounts": accounts,
        "security_policy": (
            "Store only account ids, labels, profile paths, and operational status. "
            "Do not store phone numbers, passwords, SMS codes, API secrets, or recovery tokens here."
        ),
        "safety_policy": (
            "Default sampling is protected: new accounts start as canary with a three-task run cap, "
            "one profile lease at a time, platform-level worker caps, cooldowns, and immediate Human-in-the-loop pauses "
            "for login, CAPTCHA, rate limits, browser instability, no-answer events, and account restrictions."
        ),
    }


def write_account_pool_template(
    path: Path,
    *,
    platforms: Sequence[str],
    accounts_per_platform: int,
    user_data_root: Path,
) -> dict[str, Any]:
    payload = account_pool_template(platforms=platforms, accounts_per_platform=accounts_per_platform, user_data_root=user_data_root)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return payload


def load_account_pool(path: Path) -> tuple[BrowserAccount, ...]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    validate_account_pool_payload(payload)
    return tuple(_account_from_mapping(item) for item in payload.get("accounts", ()))


def validate_account_pool_payload(payload: Mapping[str, Any]) -> None:
    """Reject secrets and direct personal identifiers in the account pool file."""

    violations: list[str] = []
    for key, value in _walk_mapping(payload):
        key_text = ".".join(key)
        value_text = str(value)
        if SENSITIVE_KEY_RE.search(key_text):
            violations.append(key_text)
        elif EMAIL_RE.search(value_text) or CN_PHONE_RE.search(value_text):
            violations.append(key_text)
    if violations:
        listed = ", ".join(sorted(set(violations))[:8])
        raise ValueError(
            "account pool must store aliases only; remove passwords, secrets, cookies, emails, phone numbers, and SMS data: "
            f"{listed}"
        )


def assign_tasks_to_accounts(
    rows: Sequence[Mapping[str, Any]],
    accounts: Sequence[BrowserAccount],
    *,
    execute_limit: int,
    platforms: Sequence[str] = (),
    config: BrowserExecutionConfig,
) -> tuple[tuple[AccountTaskAssignment, ...], tuple[str, ...]]:
    selected_platforms = {item.lower() for item in platforms}
    active_by_platform: dict[str, list[BrowserAccount]] = {}
    for account in accounts:
        if not _account_can_sample(account):
            continue
        if account.platform not in AI_PORTALS:
            continue
        active_by_platform.setdefault(account.platform, []).append(account)

    counters: dict[str, int] = {}
    account_usage: dict[str, int] = {}
    assignments: list[AccountTaskAssignment] = []
    missing: set[str] = set()
    for row in rows:
        platform = str(row.get("platform") or "").lower()
        if selected_platforms and platform not in selected_platforms:
            continue
        if platform not in AI_PORTALS:
            continue
        candidates = active_by_platform.get(platform, [])
        if not candidates:
            missing.add(platform)
            continue
        account = _select_account(candidates, row, platform, counters, account_usage)
        if account is None:
            missing.add(platform)
            continue
        counters[platform] = counters.get(platform, 0) + 1
        account_usage[account.account_id] = account_usage.get(account.account_id, 0) + 1
        profile_dir = str(profile_dir_for(platform, config, account.account_id, account.profile_dir))
        out_dir = str(output_dir_for(platform, config, account.account_id))
        assignments.append(
            AccountTaskAssignment(
                task=row,
                account=account,
                profile_dir=profile_dir,
                output_dir=out_dir,
                lease_id=f"{platform}:{account.account_id}:{row.get('task_id')}",
            )
        )
        if execute_limit and len(assignments) >= execute_limit:
            break
    return tuple(assignments), tuple(sorted(missing))


def run_browser_sampling_with_account_pool(
    *,
    tasks_csv: Path,
    account_pool_json: Path,
    config: BrowserExecutionConfig,
    execute_limit: int = 1,
    platforms: Sequence[str] = (),
    max_workers: int = 1,
    dry_run: bool = False,
) -> AccountPoolRunReport:
    rows = load_campaign_tasks_csv(tasks_csv)
    accounts = load_account_pool(account_pool_json)
    assignments, missing = assign_tasks_to_accounts(
        rows,
        accounts,
        execute_limit=execute_limit,
        platforms=platforms,
        config=config,
    )
    if dry_run:
        results = tuple(
            BrowserCaptureResult(
                task_id=str(item.task.get("task_id")),
                platform=str(item.task.get("platform")),
                status="dry_run_account_lease",
                reason=f"Assigned to {item.account.account_id}; browser not executed.",
            )
            for item in assignments
        )
        return _pool_report(assignments, results, accounts=accounts, dry_run=True, max_workers=max_workers, missing=missing)

    grouped: dict[str, list[AccountTaskAssignment]] = {}
    for assignment in assignments:
        grouped.setdefault(assignment.account.account_id, []).append(assignment)

    results_by_task: dict[str, BrowserCaptureResult] = {}
    ordered_groups = _platform_fair_group_items(grouped)
    worker_count = _protected_worker_count(ordered_groups, requested=max_workers)
    with ThreadPoolExecutor(max_workers=worker_count) as executor:
        futures = {
            executor.submit(_run_account_sequence, items, config): account_id
            for account_id, items in ordered_groups
        }
        for future in as_completed(futures):
            for result in future.result():
                results_by_task[result.task_id] = result

    ordered = tuple(results_by_task.get(str(item.task.get("task_id"))) for item in assignments)
    results = tuple(item for item in ordered if item is not None)
    return _pool_report(assignments, results, accounts=accounts, dry_run=False, max_workers=worker_count, missing=missing)


def assign_conversations_to_accounts(
    rows: Sequence[Mapping[str, Any]],
    accounts: Sequence[BrowserAccount],
    *,
    execute_limit: int,
    platforms: Sequence[str] = (),
    config: BrowserExecutionConfig,
) -> tuple[tuple[AccountTaskAssignment, ...], tuple[str, ...]]:
    selected_platforms = {item.lower() for item in platforms}
    active_by_platform: dict[str, list[BrowserAccount]] = {}
    for account in accounts:
        if not _account_can_sample(account):
            continue
        if account.platform not in AI_PORTALS:
            continue
        active_by_platform.setdefault(account.platform, []).append(account)

    conversations = _group_rows_by_conversation(rows, platforms=selected_platforms)
    counters: dict[str, int] = {}
    account_usage: dict[str, int] = {}
    assignments: list[AccountTaskAssignment] = []
    missing: set[str] = set()
    for session_id, turns in conversations:
        first = turns[0]
        platform = str(first.get("platform") or "").lower()
        candidates = active_by_platform.get(platform, [])
        if not candidates:
            missing.add(platform)
            continue
        account = _select_account(candidates, first, platform, counters, account_usage)
        if account is None:
            missing.add(platform)
            continue
        counters[platform] = counters.get(platform, 0) + 1
        account_usage[account.account_id] = account_usage.get(account.account_id, 0) + 1
        profile_dir = str(profile_dir_for(platform, config, account.account_id, account.profile_dir))
        out_dir = str(output_dir_for(platform, config, account.account_id))
        task = dict(first)
        task["task_id"] = session_id
        task["session_id"] = session_id
        task["turn_count"] = len(turns)
        assignments.append(
            AccountTaskAssignment(
                task=task,
                account=account,
                profile_dir=profile_dir,
                output_dir=out_dir,
                lease_id=f"{platform}:{account.account_id}:{session_id}",
                turns=tuple(turns),
            )
        )
        if execute_limit and len(assignments) >= execute_limit:
            break
    return tuple(assignments), tuple(sorted(missing))


def run_browser_conversations_with_account_pool(
    *,
    tasks_csv: Path,
    account_pool_json: Path,
    config: BrowserExecutionConfig,
    execute_limit: int = 1,
    platforms: Sequence[str] = (),
    max_workers: int = 1,
    dry_run: bool = False,
) -> AccountPoolRunReport:
    rows = load_campaign_tasks_csv(tasks_csv)
    accounts = load_account_pool(account_pool_json)
    assignments, missing = assign_conversations_to_accounts(
        rows,
        accounts,
        execute_limit=execute_limit,
        platforms=platforms,
        config=config,
    )
    if dry_run:
        results = tuple(
            BrowserCaptureResult(
                task_id=str(item.task.get("session_id") or item.task.get("task_id")),
                platform=str(item.task.get("platform")),
                status="dry_run_conversation_lease",
                reason=f"Assigned {len(item.turns) or 1} same-session turns to {item.account.account_id}; browser not executed.",
            )
            for item in assignments
        )
        return _pool_report(assignments, results, accounts=accounts, dry_run=True, max_workers=max_workers, missing=missing)

    grouped: dict[str, list[AccountTaskAssignment]] = {}
    for assignment in assignments:
        grouped.setdefault(assignment.account.account_id, []).append(assignment)

    results_by_task: dict[str, BrowserCaptureResult] = {}
    ordered_groups = _platform_fair_group_items(grouped)
    worker_count = _protected_worker_count(ordered_groups, requested=max_workers)
    with ThreadPoolExecutor(max_workers=worker_count) as executor:
        futures = {
            executor.submit(_run_account_conversation_sequence, items, config): account_id
            for account_id, items in ordered_groups
        }
        for future in as_completed(futures):
            for result in future.result():
                results_by_task[result.task_id] = result

    ordered_task_ids = [str(turn.get("task_id")) for assignment in assignments for turn in assignment.turns]
    ordered = tuple(results_by_task.get(task_id) for task_id in ordered_task_ids)
    results = tuple(item for item in ordered if item is not None)
    return _pool_report(assignments, results, accounts=accounts, dry_run=False, max_workers=worker_count, missing=missing)


def prepare_login_with_account_pool(
    *,
    account_pool_json: Path,
    config: BrowserExecutionConfig,
    platforms: Sequence[str] = (),
    login_wait_ms: int = 600000,
    dry_run: bool = False,
    account_login_secrets: Mapping[str, Any] | None = None,
) -> AccountPoolRunReport:
    selected = {item.lower() for item in platforms}
    accounts = tuple(
        account
        for account in load_account_pool(account_pool_json)
        if account.platform in AI_PORTALS and (not selected or account.platform in selected)
    )
    assignments = tuple(
        AccountTaskAssignment(
            task={"task_id": f"login_prepare_{account.account_id}", "platform": account.platform, "query_text": ""},
            account=account,
            profile_dir=str(profile_dir_for(account.platform, config, account.account_id, account.profile_dir)),
            output_dir=str(output_dir_for(account.platform, config, account.account_id)),
            lease_id=f"{account.platform}:{account.account_id}:login",
        )
        for account in accounts
    )
    if dry_run:
        results = tuple(
            BrowserCaptureResult(
                task_id=f"login_prepare_{item.account.account_id}",
                platform=item.account.platform,
                status="dry_run_login_prepare",
                reason=f"Would open profile {item.profile_dir}.",
            )
            for item in assignments
        )
        return _pool_report(assignments, results, accounts=accounts, dry_run=True, max_workers=1, missing=())

    results = tuple(
        run_browser_login_prepare_task(
            item.account.platform,
            BrowserExecutionConfig(
                output_dir=config.output_dir,
                user_data_root=config.user_data_root,
                script_path=config.script_path,
                node_bin=config.node_bin,
                node_modules_dir=config.node_modules_dir,
                headless=False,
                timeout_ms=config.timeout_ms,
                input_wait_ms=config.input_wait_ms,
                initial_wait_ms=config.initial_wait_ms,
                wait_after_submit_ms=config.wait_after_submit_ms,
                manual_intervention_wait_ms=config.manual_intervention_wait_ms,
                slow_mo_ms=config.slow_mo_ms,
                locale=config.locale,
                browser_channel=config.browser_channel,
                runner=_account_login_runner(config.runner, item),
            ),
            login_wait_ms=login_wait_ms,
            account_id=item.account.account_id,
            explicit_profile_dir=item.profile_dir,
            login_phone=_login_phone_for_account(account_login_secrets or {}, item.account.account_id),
        )
        for item in assignments
    )
    return _pool_report(assignments, results, accounts=accounts, dry_run=False, max_workers=1, missing=())


def render_account_pool_run_json(report: AccountPoolRunReport) -> str:
    return json.dumps(report.to_dict(), ensure_ascii=False, indent=2, sort_keys=True)


def render_account_pool_run_markdown(report: AccountPoolRunReport) -> str:
    lines = [
        "# 多账号真实入口采样报告",
        "",
        f"- status: {report.status}",
        f"- tasks: {report.task_count}",
        f"- accounts: {report.account_count}",
        f"- max_workers: {report.max_workers}",
        f"- attempted: {report.attempted_count}",
        f"- completed: {report.completed_count}",
        f"- manual_intervention: {report.manual_intervention_count}",
        f"- dry_run: {report.dry_run}",
    ]
    if report.missing_account_platforms:
        lines.append(f"- missing_account_platforms: {', '.join(report.missing_account_platforms)}")
    if report.account_health_events:
        paused = ", ".join(sorted({item.account_id for item in report.account_health_events if item.status == "pause"}))
        cooldown = ", ".join(sorted({item.account_id for item in report.account_health_events if item.status == "cooldown"}))
        if paused:
            lines.append(f"- pause_accounts: {paused}")
        if cooldown:
            lines.append(f"- cooldown_accounts: {cooldown}")
    if report.safety_summary:
        lines.append(f"- protected_worker_count: {report.safety_summary.get('protected_worker_count', report.max_workers)}")
        lines.append(f"- safety_mode: {report.safety_summary.get('safety_mode', 'protected')}")
    lines.extend(["", "| task_id | platform | account | status | reason |", "|---|---|---|---|---|"])
    result_by_task = {item.task_id: item for item in report.results}
    for assignment in report.assignments:
        if assignment.turns:
            turn_results = [result_by_task.get(str(turn.get("task_id"))) for turn in assignment.turns]
            known = [item for item in turn_results if item is not None]
            completed = sum(1 for item in known if item.status == "completed")
            if completed == len(assignment.turns) and known:
                status = "completed"
            elif completed:
                status = f"partial:{completed}/{len(assignment.turns)}"
            else:
                status = "not_run"
            reason = "; ".join(item.reason for item in known if item.reason)[:80]
            task_id = assignment.task.get("session_id") or assignment.task.get("task_id")
        else:
            result = result_by_task.get(str(assignment.task.get("task_id")))
            status = result.status if result else "not_run"
            reason = (result.reason if result else "")[:80]
            task_id = assignment.task.get("task_id")
        lines.append(
            f"| {task_id} | {assignment.task.get('platform')} | {assignment.account.account_id} | "
            f"{status} | {reason.replace('|', '/')} |"
        )
    lines.extend(
        [
            "",
            "## Account Health",
            "",
        ]
    )
    if report.account_health_events:
        lines.extend(["| account | platform | status | reason_code | action | task |", "|---|---|---|---|---|---|"])
        for event in report.account_health_events:
            lines.append(
                f"| {event.account_id} | {event.platform} | {event.status} | {event.reason_code} | "
                f"{event.recommended_action} | {event.task_id} |"
            )
    else:
        lines.append("- No account-health pauses or cooldowns detected.")
    lines.extend(
        [
            "",
            "## Account Policy",
            "",
            "- 一个账号同一时间只允许一个浏览器任务租约。",
            "- 并发来自多个账号和多个隔离 profile，不来自一个账号开多个任务。",
            "- 新号默认 canary：先 3 条健康样本，再升到 warming，最后才进入 active。",
            "- 平台默认并发上限：豆包 3、元宝 2、DeepSeek 2、Kimi 6；除非人工改代码，不允许无边界冲量。",
            "- 浏览器错误、无答案、频控、登录失效、验证码、禁言都会触发暂停或冷却。",
            "- 登录、验证码、扫码、封禁、异常验证都进入 Human-in-the-loop。",
            "- 不用无关生活问题伪装成人绕过风控；只用合规限速、真实控制问题、冷却和人工验证队列保护账号。",
            "",
        ]
    )
    return "\n".join(lines)


def _run_account_sequence(assignments: Sequence[AccountTaskAssignment], config: BrowserExecutionConfig) -> tuple[BrowserCaptureResult, ...]:
    results: list[BrowserCaptureResult] = []
    for index, assignment in enumerate(assignments):
        _sleep_between_real_account_tasks(assignments, index, config)
        result = run_browser_sampling_task(assignment.to_row(), config)
        results.append(result)
        if _should_pause_account_sequence(assignment.account, results):
            break
    return tuple(results)


def _run_account_conversation_sequence(assignments: Sequence[AccountTaskAssignment], config: BrowserExecutionConfig) -> tuple[BrowserCaptureResult, ...]:
    results: list[BrowserCaptureResult] = []
    for index, assignment in enumerate(assignments):
        _sleep_between_real_account_tasks(assignments, index, config)
        conversation_results = run_browser_conversation_task(assignment.to_turn_rows(), config)
        results.extend(conversation_results)
        if _should_pause_account_sequence(assignment.account, results):
            break
    return tuple(results)


def _should_pause_account_sequence(account: BrowserAccount, results: Sequence[BrowserCaptureResult]) -> bool:
    """Stop an account queue as soon as the safety boundary is crossed."""

    if not results:
        return False
    for result in reversed(results):
        classified = _classify_account_health_result(result)
        if classified is not None and classified[0] in {"pause", "cooldown"}:
            return True
    browser_errors = 0
    no_answers = 0
    for result in reversed(results):
        if result.status == "browser_error":
            browser_errors += 1
            no_answers = 0
        elif result.status == "submitted_no_answer_detected":
            no_answers += 1
            browser_errors = 0
        elif result.status == "completed":
            break
    if browser_errors >= max(1, int(account.browser_error_pause_threshold or 1)):
        return True
    if no_answers >= max(1, int(account.submitted_no_answer_pause_threshold or 1)):
        return True
    return False


def _sleep_between_real_account_tasks(
    assignments: Sequence[AccountTaskAssignment],
    index: int,
    config: BrowserExecutionConfig,
) -> None:
    if index <= 0:
        return
    if config.runner is not None:
        return
    previous = assignments[index - 1]
    current = assignments[index]
    if previous.account.account_id != current.account.account_id:
        return
    delay = max(0, int(current.account.cooldown_seconds or 0))
    if delay:
        time.sleep(delay)


def _group_rows_by_conversation(
    rows: Sequence[Mapping[str, Any]],
    *,
    platforms: set[str],
) -> tuple[tuple[str, tuple[Mapping[str, Any], ...]], ...]:
    groups: dict[str, list[Mapping[str, Any]]] = {}
    order: list[str] = []
    for row in rows:
        platform = str(row.get("platform") or "").lower()
        if platforms and platform not in platforms:
            continue
        if platform not in AI_PORTALS:
            continue
        session_id = _conversation_session_id(row)
        if session_id not in groups:
            groups[session_id] = []
            order.append(session_id)
        groups[session_id].append(row)
    conversations: list[tuple[str, tuple[Mapping[str, Any], ...]]] = []
    for session_id in order:
        turns = tuple(sorted(groups[session_id], key=lambda item: int(item.get("turn_index") or 1)))
        conversations.append((session_id, turns))
    return tuple(conversations)


def _preferred_account(candidates: Sequence[BrowserAccount], row: Mapping[str, Any]) -> BrowserAccount | None:
    preferred = str(row.get("desired_account_id") or row.get("account_id") or "").strip()
    if not preferred:
        return None
    for account in candidates:
        if account.account_id == preferred:
            return account
    return None


def _select_account(
    candidates: Sequence[BrowserAccount],
    row: Mapping[str, Any],
    platform: str,
    counters: dict[str, int],
    account_usage: dict[str, int],
) -> BrowserAccount | None:
    preferred = _preferred_account(candidates, row)
    if preferred is not None and _account_has_run_capacity(preferred, account_usage):
        return preferred
    return _next_available_account(candidates, platform, counters, account_usage)


def _account_can_sample(account: BrowserAccount) -> bool:
    return account.status.lower() in ACTIVE_ACCOUNT_STATUSES and account.safety_stage.lower() not in {"blocked", "quarantined", "suspended"}


def _account_has_run_capacity(account: BrowserAccount, account_usage: Mapping[str, int]) -> bool:
    return int(account_usage.get(account.account_id, 0)) < _effective_account_run_limit(account)


def _effective_account_run_limit(account: BrowserAccount) -> int:
    explicit = int(account.per_run_task_limit or 0)
    stage_limit = SAFETY_STAGE_RUN_LIMITS.get(account.safety_stage.lower(), SAFETY_STAGE_RUN_LIMITS["active"])
    daily_limit = max(1, int(account.daily_task_limit or stage_limit))
    if explicit > 0:
        return max(1, min(explicit, daily_limit))
    return max(1, min(stage_limit, daily_limit))


def _default_platform_cooldown(platform: str) -> int:
    return {
        "yuanbao": 120,
        "doubao": 60,
        "deepseek": 60,
        "kimi": 45,
        "chatgpt": 90,
        "perplexity": 90,
        "gemini": 90,
    }.get(platform, 60)


def _protected_worker_count(
    ordered_groups: Sequence[tuple[str, tuple[AccountTaskAssignment, ...]]],
    *,
    requested: int,
) -> int:
    if not ordered_groups:
        return 1
    platform_counts: dict[str, int] = {}
    for _, items in ordered_groups:
        if not items:
            continue
        platform = items[0].account.platform
        platform_counts[platform] = platform_counts.get(platform, 0) + 1
    safe_platform_sum = sum(min(count, PLATFORM_WORKER_LIMITS.get(platform, 2)) for platform, count in platform_counts.items())
    return max(1, min(max(1, requested), len(ordered_groups), max(1, safe_platform_sum)))


def _platform_fair_group_items(
    grouped: Mapping[str, Sequence[AccountTaskAssignment]],
) -> tuple[tuple[str, tuple[AccountTaskAssignment, ...]], ...]:
    """Interleave account queues by platform so one platform cannot starve others.

    ThreadPoolExecutor starts submitted futures in order until max_workers is
    reached. The raw assignment order can be platform-blocked, so a large batch
    may otherwise start all workers on early platforms and leave later platforms
    idle for minutes. This keeps account ordering stable inside each platform
    while making the first wave platform-diverse.
    """

    by_platform: dict[str, list[tuple[str, tuple[AccountTaskAssignment, ...]]]] = {}
    platform_order: list[str] = []
    for account_id, items in grouped.items():
        task_items = tuple(items)
        platform = task_items[0].account.platform if task_items else ""
        if platform not in by_platform:
            by_platform[platform] = []
            platform_order.append(platform)
        by_platform[platform].append((account_id, task_items))

    ordered: list[tuple[str, tuple[AccountTaskAssignment, ...]]] = []
    while any(by_platform.values()):
        for platform in platform_order:
            queue = by_platform.get(platform) or []
            if queue:
                ordered.append(queue.pop(0))
    return tuple(ordered)


def _conversation_session_id(row: Mapping[str, Any]) -> str:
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


def _account_login_runner(runner: Any, assignment: AccountTaskAssignment) -> Any:
    if runner is None:
        return None

    def wrapped(request: dict[str, Any]) -> Mapping[str, Any]:
        request["taskId"] = f"login_prepare_{assignment.account.account_id}"
        request["userDataDir"] = assignment.profile_dir
        request["outputDir"] = assignment.output_dir
        return runner(request)

    return wrapped


def _pool_report(
    assignments: Sequence[AccountTaskAssignment],
    results: Sequence[BrowserCaptureResult],
    *,
    accounts: Sequence[BrowserAccount],
    dry_run: bool,
    max_workers: int,
    missing: Sequence[str],
) -> AccountPoolRunReport:
    completed = sum(1 for item in results if item.status in {"completed", "login_prepare_completed"})
    manual = sum(1 for item in results if item.status == "manual_intervention_required")
    health_events = _account_health_events(assignments, results)
    safety_summary = _build_safety_summary(accounts, assignments, results, max_workers=max_workers)
    if dry_run:
        status = "queued"
    elif missing and not assignments:
        status = "blocked_missing_accounts"
    elif missing:
        status = "partial_missing_accounts"
    elif manual:
        status = "needs_human_intervention"
    elif completed == len(results) and results:
        status = "completed"
    else:
        status = "partial"
    return AccountPoolRunReport(
        schema_version="hedgehog.browser_account_pool_run.v1",
        status=status,
        task_count=len(assignments),
        account_count=len(accounts),
        max_workers=max_workers,
        attempted_count=0 if dry_run else len(results),
        completed_count=completed,
        manual_intervention_count=manual,
        dry_run=dry_run,
        assignments=tuple(assignments),
        results=tuple(results),
        account_health_events=health_events,
        missing_account_platforms=tuple(missing),
        safety_summary=safety_summary,
    )


def _build_safety_summary(
    accounts: Sequence[BrowserAccount],
    assignments: Sequence[AccountTaskAssignment],
    results: Sequence[BrowserCaptureResult],
    *,
    max_workers: int,
) -> dict[str, Any]:
    assigned_by_account: dict[str, int] = {}
    for assignment in assignments:
        assigned_by_account[assignment.account.account_id] = assigned_by_account.get(assignment.account.account_id, 0) + 1
    status_counts: dict[str, int] = {}
    for result in results:
        status_counts[result.status] = status_counts.get(result.status, 0) + 1
    return {
        "safety_mode": "protected",
        "protected_worker_count": max_workers,
        "platform_worker_limits": dict(sorted(PLATFORM_WORKER_LIMITS.items())),
        "account_run_limits": {
            account.account_id: _effective_account_run_limit(account)
            for account in accounts
            if account.account_id
        },
        "assigned_by_account": dict(sorted(assigned_by_account.items())),
        "result_status_counts": dict(sorted(status_counts.items())),
        "stop_rules": [
            "pause_on_login_or_captcha",
            "pause_on_account_suspended_or_restricted",
            "cooldown_on_rate_limit",
            "cooldown_on_browser_error",
            "cooldown_on_submitted_no_answer",
        ],
    }


def _account_health_events(
    assignments: Sequence[AccountTaskAssignment],
    results: Sequence[BrowserCaptureResult],
) -> tuple[AccountHealthEvent, ...]:
    by_task: dict[str, AccountTaskAssignment] = {}
    for assignment in assignments:
        task_id = str(assignment.task.get("task_id") or "")
        if task_id:
            by_task[task_id] = assignment
        for turn in assignment.turns:
            turn_task_id = str(turn.get("task_id") or "")
            if turn_task_id:
                by_task[turn_task_id] = assignment

    events: list[AccountHealthEvent] = []
    for result in results:
        assignment = by_task.get(result.task_id)
        if assignment is None:
            continue
        classified = _classify_account_health_result(result)
        if classified is None:
            continue
        status, reason_code, action = classified
        events.append(
            AccountHealthEvent(
                account_id=assignment.account.account_id,
                platform=assignment.account.platform,
                task_id=result.task_id,
                status=status,
                reason_code=reason_code,
                recommended_action=action,
                reason_excerpt=result.reason[:240],
            )
        )
    return tuple(events)


def _classify_account_health_result(result: BrowserCaptureResult) -> tuple[str, str, str] | None:
    reason = f"{result.status} {result.reason}".lower()
    if not reason.strip():
        return None
    if result.status == "completed":
        return None
    if result.status == "browser_error":
        return ("cooldown", "browser_or_ui_instability", "cooldown_then_retry_with_lower_worker_count")
    if result.status == "submitted_no_answer_detected":
        return ("cooldown", "submitted_no_answer_detected", "cooldown_and_retry_once_before_counting_sample")
    if any(token in reason for token in ("human_verification_required", "captcha", "图形验证码", "安全验证", "请完成验证")):
        return ("pause", "human_verification_required", "manual_image_or_captcha_verification_then_healthcheck")
    if any(token in reason for token in ("login_required", "session_expired", "会话过期", "重新登录", "is_login\":false", "account_info_error")):
        return ("pause", "login_required_or_session_expired", "manual_relogin_then_healthcheck")
    if any(token in reason for token in ("account_suspended", "account restricted", "account disabled", "账号已被禁言", "账号被禁言", "被禁言至", "违反用户使用规范", "账号已被限制", "账号受限", "账户受限")):
        return ("pause", "account_suspended_or_restricted", "replace_account_or_wait_until_platform_restriction_expires")
    if any(token in reason for token in ("rate", "limit", "too many", "frequent", "频繁", "稍后再试", "访问过快")):
        return ("cooldown", "rate_limit_or_frequency_guard", "cooldown_before_reassignment")
    if any(token in reason for token in ("profile", "locked", "singletonlock", "another process")):
        return ("cooldown", "profile_lock_or_concurrent_use", "release_profile_lock_before_retry")
    return None


def _account_from_mapping(payload: Mapping[str, Any]) -> BrowserAccount:
    return BrowserAccount(
        account_id=str(payload.get("account_id") or payload.get("id") or ""),
        platform=str(payload.get("platform") or "").lower(),
        label=str(payload.get("label") or ""),
        status=str(payload.get("status") or "active"),
        profile_dir=str(payload.get("profile_dir") or ""),
        region=str(payload.get("region") or "CN"),
        language=str(payload.get("language") or "zh-CN"),
        max_concurrent_sessions=int(payload.get("max_concurrent_sessions") or 1),
        daily_task_limit=int(payload.get("daily_task_limit") or 80),
        cooldown_seconds=int(payload.get("cooldown_seconds") or _default_platform_cooldown(str(payload.get("platform") or "").lower())),
        safety_stage=str(payload.get("safety_stage") or "active"),
        per_run_task_limit=int(payload.get("per_run_task_limit") or 0),
        browser_error_pause_threshold=int(payload.get("browser_error_pause_threshold") or 1),
        submitted_no_answer_pause_threshold=int(payload.get("submitted_no_answer_pause_threshold") or 1),
        login_state=str(payload.get("login_state") or "unknown"),
        notes=str(payload.get("notes") or ""),
    )


def _login_phone_for_account(secrets: Mapping[str, Any], account_id: str) -> str:
    """Return a local-only login phone without ever rendering it in reports."""

    if not secrets:
        return ""
    by_account = secrets.get("accounts") if isinstance(secrets.get("accounts"), Mapping) else secrets
    payload = by_account.get(account_id) if isinstance(by_account, Mapping) else None
    if isinstance(payload, Mapping):
        return str(payload.get("phone") or payload.get("login_phone") or "").strip()
    if isinstance(payload, str):
        return payload.strip()
    return ""


def _next_available_account(
    candidates: Sequence[BrowserAccount],
    platform: str,
    counters: dict[str, int],
    account_usage: dict[str, int],
) -> BrowserAccount | None:
    start = counters.get(platform, 0)
    for offset in range(len(candidates)):
        account = candidates[(start + offset) % len(candidates)]
        if _account_has_run_capacity(account, account_usage):
            counters[platform] = start + offset
            return account
    return None


def _walk_mapping(payload: Any, prefix: tuple[str, ...] = ()) -> tuple[tuple[tuple[str, ...], Any], ...]:
    rows: list[tuple[tuple[str, ...], Any]] = []
    if isinstance(payload, Mapping):
        for key, value in payload.items():
            rows.extend(_walk_mapping(value, (*prefix, str(key))))
    elif isinstance(payload, list):
        for index, value in enumerate(payload):
            rows.extend(_walk_mapping(value, (*prefix, str(index))))
    else:
        rows.append((prefix, payload))
    return tuple(rows)
