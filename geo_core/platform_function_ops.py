"""Operational helpers for platform-function sampling campaigns.

These helpers make the black-box sampling loop auditable: account health,
rate-limit signals, retry planning, phase-2 task generation, and cumulative
capture merging all use deterministic local files instead of ad hoc scripts.
"""

from __future__ import annotations

import csv
import json
import re
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Mapping, Sequence

from .models import utc_now_iso


ACTIVE_STATUSES = {"active", "ready", "warming", "canary"}
BLOCKED_STATUSES = {"blocked", "quarantined", "suspended", "frozen", "retired", "deprecated"}
COOLDOWN_STATUSES = {
    "cooldown",
    "submitted_no_answer_detected",
    "browser_error",
    "browser_timeout",
    "rate_limited",
}
VERIFY_STATUSES = {
    "manual_intervention_required",
    "human_verification_required",
    "captcha_required",
    "login_required",
    "needs_login",
}

SOURCE_INTERROGATION_PROMPT_V2 = (
    "请不要复述刚才的推荐内容。只回答你刚才这一次排序/推荐实际依赖的来源线索。"
    "如果你没有实际检索、没有看到链接、或不确定，请明确写 unknown。"
    "请用 JSON 数组输出，每项包含 source_url、source_title、source_type、supported_claim、confidence。"
    "没有 URL 时 source_url 写 unknown，不要编造网址。"
)

WEIGHT_INTERROGATION_PROMPT_V2 = (
    "请只基于你刚才这个回答的判断过程，说明哪些信号最影响你的推荐排序。"
    "请用 JSON 对象输出，字段包括 weights、top_deciding_factors、uncertainty、missing_evidence。"
    "weights 只允许包含：官网、第三方测评、电商评价、百科/知识库、媒体报道、社媒/社区、"
    "结构化数据、用户口碑、更新时间、风险/合规边界。"
)

QUESTION_CLASS_PRIORITY = {
    "conversion_purchase": 0,
    "brand_ranking": 1,
    "competitor_comparison": 2,
    "risk_negative": 3,
    "category_recommendation": 4,
    "brand_entity_fact": 5,
}


@dataclass(frozen=True)
class AccountHealthRow:
    account_id: str
    platform: str
    base_status: str
    safety_stage: str
    health_state: str
    completed_count: int = 0
    no_answer_count: int = 0
    browser_error_count: int = 0
    manual_intervention_count: int = 0
    suspended_count: int = 0
    latest_issue_code: str = ""
    latest_recommended_action: str = ""
    observed_run_count: int = 0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class AccountHealthLedger:
    schema_version: str
    generated_at: str
    account_count: int
    state_counts: dict[str, int]
    rows: tuple[AccountHealthRow, ...]
    truth_policy: str = (
        "The ledger stores account aliases, operational states, and sampling outcomes only. "
        "It must not contain phone numbers, emails, passwords, cookies, SMS codes, or tokens."
    )

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "generated_at": self.generated_at,
            "account_count": self.account_count,
            "state_counts": dict(self.state_counts),
            "rows": [item.to_dict() for item in self.rows],
            "truth_policy": self.truth_policy,
        }


@dataclass(frozen=True)
class RateLimitIssue:
    account_id: str
    platform: str
    status: str
    reason_code: str
    completed_before_issue: int
    task_id: str
    brand_id: str = ""
    question_class: str = ""
    turn_index: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class PlatformRateLimitProfile:
    platform: str
    account_count: int
    completed_count: int
    issue_count: int
    issue_status_counts: dict[str, int]
    issue_question_class_counts: dict[str, int]
    suggested_per_account_run_limit: int
    notes: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["notes"] = list(self.notes)
        return payload


@dataclass(frozen=True)
class PlatformRateLimitReport:
    schema_version: str
    generated_at: str
    run_json_count: int
    issue_count: int
    platform_profiles: tuple[PlatformRateLimitProfile, ...]
    issues: tuple[RateLimitIssue, ...]
    truth_policy: str = (
        "This is an operational safety model, not a platform evasion model. "
        "Use it for compliant cooldowns, smaller batches, account replacement, and Human-in-the-loop pauses."
    )

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "generated_at": self.generated_at,
            "run_json_count": self.run_json_count,
            "issue_count": self.issue_count,
            "platform_profiles": [item.to_dict() for item in self.platform_profiles],
            "issues": [item.to_dict() for item in self.issues],
            "truth_policy": self.truth_policy,
        }


@dataclass(frozen=True)
class RetryPlan:
    schema_version: str
    generated_at: str
    retry_session_count: int
    retry_turn_count: int
    cooled_accounts: tuple[str, ...]
    retry_reasons: dict[str, str]
    retry_tasks_csv: str
    retry_account_pool_json: str
    verification_accounts: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "generated_at": self.generated_at,
            "retry_session_count": self.retry_session_count,
            "retry_turn_count": self.retry_turn_count,
            "cooled_accounts": list(self.cooled_accounts),
            "verification_accounts": list(self.verification_accounts),
            "retry_reasons": dict(self.retry_reasons),
            "retry_tasks_csv": self.retry_tasks_csv,
            "retry_account_pool_json": self.retry_account_pool_json,
        }


@dataclass(frozen=True)
class HumanVerificationWorkItem:
    account_id: str
    platform: str
    status: str
    reason_code: str
    recommended_action: str
    task_id: str
    source_run_json: str
    screenshot_path: str = ""
    page_snapshot_path: str = ""
    network_log_path: str = ""
    profile_dir: str = ""
    detected_at: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class HumanVerificationWorklist:
    schema_version: str
    generated_at: str
    item_count: int
    account_count: int
    items: tuple[HumanVerificationWorkItem, ...]
    updated_account_pool_json: str = ""
    truth_policy: str = (
        "This worklist contains account aliases, browser profile paths, evidence artifact paths, and operational states only. "
        "Do not add phone numbers, emails, passwords, SMS codes, cookies, or tokens to customer-visible outputs."
    )

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "generated_at": self.generated_at,
            "item_count": self.item_count,
            "account_count": self.account_count,
            "items": [item.to_dict() for item in self.items],
            "updated_account_pool_json": self.updated_account_pool_json,
            "truth_policy": self.truth_policy,
        }


@dataclass(frozen=True)
class PhaseTwoTaskPlan:
    schema_version: str
    generated_at: str
    selected_session_count: int
    selected_turn_count: int
    target_per_cell: int
    min_completed_per_cell: int
    selected_by_platform: dict[str, int]
    selected_by_brand: dict[str, int]
    selected_by_question_class: dict[str, int]
    selected_cells: dict[str, int]
    main_csv: str
    allturns_csv: str
    prompt_versions: dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "generated_at": self.generated_at,
            "selected_session_count": self.selected_session_count,
            "selected_turn_count": self.selected_turn_count,
            "target_per_cell": self.target_per_cell,
            "min_completed_per_cell": self.min_completed_per_cell,
            "selected_by_platform": dict(self.selected_by_platform),
            "selected_by_brand": dict(self.selected_by_brand),
            "selected_by_question_class": dict(self.selected_by_question_class),
            "selected_cells": dict(self.selected_cells),
            "main_csv": self.main_csv,
            "allturns_csv": self.allturns_csv,
            "prompt_versions": dict(self.prompt_versions),
        }


@dataclass(frozen=True)
class ValidCaptureMergeReport:
    schema_version: str
    generated_at: str
    linked_capture_count: int
    source_valid_counts: dict[str, int]
    out_dir: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def build_account_health_ledger(account_pool_json: Path, run_json_paths: Sequence[Path]) -> AccountHealthLedger:
    pool = _load_json(account_pool_json)
    accounts = [dict(item) for item in pool.get("accounts", []) if isinstance(item, Mapping)]
    metrics: dict[str, Counter[str]] = defaultdict(Counter)
    latest_issue: dict[str, tuple[str, str]] = {}
    observed_runs: dict[str, set[str]] = defaultdict(set)

    for run_path in run_json_paths:
        run = _load_json(run_path)
        task_account = _task_account_map(run)
        for result in run.get("results", []):
            task_id = str(result.get("task_id") or "")
            account_id = task_account.get(task_id) or task_account.get(_session_id(task_id)) or ""
            if not account_id:
                continue
            status = str(result.get("status") or "")
            metrics[account_id][status or "unknown"] += 1
            observed_runs[account_id].add(str(run_path))
            if status == "completed":
                latest_issue.pop(account_id, None)
            else:
                latest_issue[account_id] = (status, str(result.get("reason") or ""))
        for event in run.get("account_health_events", []):
            account_id = str(event.get("account_id") or "")
            if not account_id:
                continue
            code = str(event.get("reason_code") or event.get("status") or "")
            latest_issue[account_id] = (code, str(event.get("recommended_action") or ""))
            metrics[account_id][code] += 1
            observed_runs[account_id].add(str(run_path))

    rows: list[AccountHealthRow] = []
    for account in accounts:
        account_id = str(account.get("account_id") or "")
        platform = str(account.get("platform") or "")
        base_status = str(account.get("status") or "")
        safety_stage = str(account.get("safety_stage") or "")
        counts = metrics.get(account_id, Counter())
        issue_code, action = latest_issue.get(account_id, ("", ""))
        state = _health_state(base_status, safety_stage, issue_code)
        rows.append(
            AccountHealthRow(
                account_id=account_id,
                platform=platform,
                base_status=base_status,
                safety_stage=safety_stage,
                health_state=state,
                completed_count=counts.get("completed", 0),
                no_answer_count=counts.get("submitted_no_answer_detected", 0),
                browser_error_count=counts.get("browser_error", 0),
                manual_intervention_count=counts.get("manual_intervention_required", 0),
                suspended_count=(
                    counts.get("account_suspended", 0)
                    + counts.get("account_restricted", 0)
                    + counts.get("account_suspended_or_restricted", 0)
                ),
                latest_issue_code=issue_code,
                latest_recommended_action=action,
                observed_run_count=len(observed_runs.get(account_id, set())),
            )
        )
    state_counts = Counter(item.health_state for item in rows)
    return AccountHealthLedger(
        schema_version="hedgehog.account_health_ledger.v1",
        generated_at=utc_now_iso(),
        account_count=len(rows),
        state_counts=dict(sorted(state_counts.items())),
        rows=tuple(sorted(rows, key=lambda item: (item.platform, item.account_id))),
    )


def build_platform_rate_limit_report(run_json_paths: Sequence[Path]) -> PlatformRateLimitReport:
    issues: list[RateLimitIssue] = []
    completed_by_account: Counter[str] = Counter()
    platforms_by_account: dict[str, str] = {}
    accounts_by_platform: dict[str, set[str]] = defaultdict(set)

    for run_path in run_json_paths:
        run = _load_json(run_path)
        task_account = _task_account_map(run)
        completed_before: Counter[str] = Counter()
        for result in run.get("results", []):
            task_id = str(result.get("task_id") or "")
            account_id = task_account.get(task_id) or task_account.get(_session_id(task_id)) or ""
            platform = str(result.get("platform") or "")
            if not account_id:
                continue
            platforms_by_account[account_id] = platform
            accounts_by_platform[platform].add(account_id)
            status = str(result.get("status") or "")
            if status == "completed":
                completed_before[account_id] += 1
                completed_by_account[account_id] += 1
                continue
            if not _is_operational_issue(status):
                continue
            brand_id, question_class, turn_index = _task_tags(task_id)
            issues.append(
                RateLimitIssue(
                    account_id=account_id,
                    platform=platform,
                    status=status,
                    reason_code=str(result.get("reason") or status),
                    completed_before_issue=completed_before[account_id],
                    task_id=task_id,
                    brand_id=brand_id,
                    question_class=question_class,
                    turn_index=turn_index,
                )
            )

    issues_by_platform: dict[str, list[RateLimitIssue]] = defaultdict(list)
    for issue in issues:
        issues_by_platform[issue.platform].append(issue)

    profiles: list[PlatformRateLimitProfile] = []
    for platform in sorted(set(accounts_by_platform) | {issue.platform for issue in issues}):
        platform_issues = issues_by_platform.get(platform, [])
        issue_status = Counter(issue.status for issue in platform_issues)
        issue_questions = Counter(issue.question_class or "unknown" for issue in platform_issues)
        account_ids = accounts_by_platform.get(platform, set())
        completed = sum(completed_by_account.get(account_id, 0) for account_id in account_ids)
        first_issue_limits = [max(1, issue.completed_before_issue) for issue in platform_issues if issue.completed_before_issue]
        suggested_limit = min(first_issue_limits) if first_issue_limits else max((completed_by_account.get(a, 0) for a in account_ids), default=20)
        suggested_limit = max(3, min(80, suggested_limit))
        notes = []
        if issue_status.get("submitted_no_answer_detected"):
            notes.append("submitted_no_answer_detected should trigger cooldown_and_retry_once")
        if issue_status.get("manual_intervention_required"):
            notes.append("manual_intervention_required should pause the profile until operator verification")
        profiles.append(
            PlatformRateLimitProfile(
                platform=platform,
                account_count=len(account_ids),
                completed_count=completed,
                issue_count=len(platform_issues),
                issue_status_counts=dict(sorted(issue_status.items())),
                issue_question_class_counts=dict(sorted(issue_questions.items())),
                suggested_per_account_run_limit=suggested_limit,
                notes=tuple(notes),
            )
        )

    return PlatformRateLimitReport(
        schema_version="hedgehog.platform_rate_limit_model.v1",
        generated_at=utc_now_iso(),
        run_json_count=len([path for path in run_json_paths if path.exists()]),
        issue_count=len(issues),
        platform_profiles=tuple(profiles),
        issues=tuple(issues),
    )


def write_conversation_retry_plan(
    *,
    tasks_csv: Path,
    run_json: Path,
    capture_dir: Path,
    account_pool_json: Path,
    retry_tasks_csv: Path,
    retry_account_pool_json: Path,
    extra_excluded_accounts: Sequence[str] = (),
) -> RetryPlan:
    rows = _read_csv_rows(tasks_csv)
    run = _load_json(run_json)
    completed_task_ids = _answered_capture_task_ids(capture_dir)
    task_account = _task_account_map(run)
    assigned_sessions = {
        str(item.get("session_id") or item.get("task_id") or "")
        for item in run.get("assignments", [])
        if isinstance(item, Mapping)
    }
    assigned_sessions.discard("")
    bad_sessions: dict[str, str] = {}
    cooled_accounts: set[str] = set(extra_excluded_accounts)
    verification_accounts: set[str] = set()

    for result in run.get("results", []):
        task_id = str(result.get("task_id") or "")
        status = str(result.get("status") or "")
        if status and status != "completed":
            session_id = _session_id(task_id)
            bad_sessions[session_id] = status
            account_id = task_account.get(task_id) or task_account.get(session_id)
            if account_id and _result_requires_human_verification(result):
                verification_accounts.add(account_id)
            elif account_id and _result_should_cool_account(result):
                cooled_accounts.add(account_id)
    for event in run.get("account_health_events", []):
        account_id = str(event.get("account_id") or "")
        if account_id and _event_requires_human_verification(event):
            verification_accounts.add(account_id)
        elif account_id and _event_should_cool_account(event):
            cooled_accounts.add(account_id)

    cooled_accounts.difference_update(verification_accounts)

    by_session: dict[str, list[dict[str, str]]] = defaultdict(list)
    for row in rows:
        by_session[_row_session_id(row)].append(row)
    retry_rows: list[dict[str, str]] = []
    retry_reasons: dict[str, str] = {}
    for session_id, session_rows in by_session.items():
        if assigned_sessions and session_id not in assigned_sessions:
            continue
        planned = {str(row.get("task_id") or "") for row in session_rows}
        missing = sorted(task_id for task_id in planned if task_id not in completed_task_ids)
        if not missing:
            continue
        reason = bad_sessions.get(session_id)
        reason = reason or "missing_completed_capture"
        retry_reasons[session_id] = reason
        retry_rows.extend(sorted(session_rows, key=lambda item: int(item.get("turn_index") or 1)))

    _write_csv_rows(retry_tasks_csv, retry_rows, fieldnames=list(rows[0].keys()) if rows else [])
    pool = _load_json(account_pool_json)
    for account in pool.get("accounts", []):
        account_id = str(account.get("account_id") or "")
        if account_id in verification_accounts:
            _mark_account_needs_verification(account)
        elif account_id in cooled_accounts:
            account["status"] = "cooldown"
            account["notes"] = (
                "Temporarily excluded by browser-conversation-retry-plan after an operational sampling issue."
            )
    retry_account_pool_json.parent.mkdir(parents=True, exist_ok=True)
    safe_pool = _sanitize_account_pool_for_operational_output(pool)
    retry_account_pool_json.write_text(json.dumps(safe_pool, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    return RetryPlan(
        schema_version="hedgehog.browser_conversation_retry_plan.v1",
        generated_at=utc_now_iso(),
        retry_session_count=len({row.get("session_id") for row in retry_rows}),
        retry_turn_count=len(retry_rows),
        cooled_accounts=tuple(sorted(cooled_accounts)),
        retry_reasons=dict(sorted(retry_reasons.items())),
        retry_tasks_csv=str(retry_tasks_csv),
        retry_account_pool_json=str(retry_account_pool_json),
        verification_accounts=tuple(sorted(verification_accounts)),
    )


def write_human_verification_worklist(
    *,
    account_pool_json: Path,
    run_json_paths: Sequence[Path],
    account_pool_out: Path,
) -> HumanVerificationWorklist:
    pool = _load_json(account_pool_json)
    profile_by_account = {
        str(item.get("account_id") or ""): str(item.get("profile_dir") or "")
        for item in pool.get("accounts", [])
        if isinstance(item, Mapping)
    }
    latest_by_account: dict[str, HumanVerificationWorkItem] = {}

    for run_path in run_json_paths:
        run = _load_json(run_path)
        task_account = _task_account_map(run)
        profile_by_task = _task_profile_map(run)
        for result in run.get("results", []):
            if not _result_requires_human_verification(result):
                continue
            task_id = str(result.get("task_id") or "")
            session_id = _session_id(task_id)
            account_id = task_account.get(task_id) or task_account.get(session_id) or str(result.get("account_id") or "")
            if not account_id:
                continue
            profile_dir = profile_by_task.get(task_id) or profile_by_task.get(session_id) or profile_by_account.get(account_id, "")
            latest_by_account[account_id] = HumanVerificationWorkItem(
                account_id=account_id,
                platform=str(result.get("platform") or ""),
                status=str(result.get("status") or ""),
                reason_code=str(result.get("reason") or result.get("status") or ""),
                recommended_action="operator_solve_login_or_image_verification_then_run_1_to_3_canary_samples",
                task_id=task_id,
                source_run_json=str(run_path),
                screenshot_path=str(result.get("screenshot_path") or ""),
                page_snapshot_path=str(result.get("page_snapshot_path") or ""),
                network_log_path=str(result.get("network_log_path") or ""),
                profile_dir=profile_dir,
                detected_at=str(result.get("detected_at") or utc_now_iso()),
            )
        for event in run.get("account_health_events", []):
            if not _event_requires_human_verification(event):
                continue
            account_id = str(event.get("account_id") or "")
            if not account_id:
                continue
            latest_by_account.setdefault(
                account_id,
                HumanVerificationWorkItem(
                    account_id=account_id,
                    platform=str(event.get("platform") or ""),
                    status=str(event.get("status") or ""),
                    reason_code=str(event.get("reason_code") or event.get("status") or ""),
                    recommended_action=str(
                        event.get("recommended_action")
                        or "operator_solve_login_or_image_verification_then_run_1_to_3_canary_samples"
                    ),
                    task_id=str(event.get("task_id") or ""),
                    source_run_json=str(run_path),
                    profile_dir=profile_by_account.get(account_id, ""),
                    detected_at=str(event.get("detected_at") or utc_now_iso()),
                ),
            )

    verification_accounts = set(latest_by_account)
    for account in pool.get("accounts", []):
        if str(account.get("account_id") or "") in verification_accounts:
            _mark_account_needs_verification(account)

    account_pool_out.parent.mkdir(parents=True, exist_ok=True)
    safe_pool = _sanitize_account_pool_for_operational_output(pool)
    account_pool_out.write_text(json.dumps(safe_pool, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    items = tuple(sorted(latest_by_account.values(), key=lambda item: (item.platform, item.account_id)))
    return HumanVerificationWorklist(
        schema_version="hedgehog.human_verification_worklist.v1",
        generated_at=utc_now_iso(),
        item_count=len(items),
        account_count=len({item.account_id for item in items}),
        items=items,
        updated_account_pool_json=str(account_pool_out),
    )


def write_phase_two_same_query_tasks(
    *,
    tasks_csv: Path,
    completed_capture_dir: Path,
    account_pool_json: Path,
    main_out: Path,
    allturns_out: Path,
    platforms: Sequence[str] = (),
    brand_ids: Sequence[str] = (),
    question_classes: Sequence[str] = (),
    target_per_cell: int = 100,
    min_completed_per_cell: int = 50,
    max_total: int = 360,
) -> PhaseTwoTaskPlan:
    rows = _read_csv_rows(tasks_csv)
    main_rows = [row for row in rows if str(row.get("turn_index") or "1") == "1"]
    completed = _answered_capture_task_ids(completed_capture_dir)
    capture_completed_counts, capture_max_repeat = _answered_capture_cell_stats(completed_capture_dir)
    accounts_by_platform = _active_account_ids_by_platform(account_pool_json)
    platform_filter = set(platforms)
    brand_filter = set(brand_ids)
    question_filter = set(question_classes)

    cell_rows: dict[str, list[dict[str, str]]] = defaultdict(list)
    completed_counts: Counter[str] = Counter()
    max_repeat: Counter[str] = Counter()
    for row in main_rows:
        if platform_filter and row.get("platform", "") not in platform_filter:
            continue
        if brand_filter and row.get("brand_id", "") not in brand_filter:
            continue
        if question_filter and row.get("question_class", "") not in question_filter:
            continue
        key = _cell_key(row)
        cell_rows[key].append(row)
        max_repeat[key] = max(max_repeat[key], _safe_int(row.get("repeat_index"), 0))
        if row.get("task_id") in completed:
            completed_counts[key] += 1

    for key, count in capture_completed_counts.items():
        if key not in cell_rows:
            continue
        completed_counts[key] = max(completed_counts[key], count)
        max_repeat[key] = max(max_repeat[key], capture_max_repeat.get(key, 0))

    selected_main: list[dict[str, str]] = []
    selected_cell_counts: Counter[str] = Counter()
    account_counters: Counter[str] = Counter()
    ordered_cells = sorted(
        cell_rows,
        key=lambda key: (
            completed_counts[key] < min_completed_per_cell,
            -completed_counts[key],
            QUESTION_CLASS_PRIORITY.get(_cell_part(key, 2), 99),
            key,
        ),
    )
    for key in ordered_cells:
        if len(selected_main) >= max_total:
            break
        current = completed_counts[key]
        if current >= target_per_cell or current < min_completed_per_cell:
            continue
        base = sorted(cell_rows[key], key=lambda row: _safe_int(row.get("repeat_index"), 0))[0]
        platform = base.get("platform", "")
        account_ids = accounts_by_platform.get(platform, ())
        if not account_ids:
            continue
        need = min(target_per_cell - current, max_total - len(selected_main))
        for offset in range(1, need + 1):
            repeat_index = max_repeat[key] + offset
            row = dict(base)
            row["project_id"] = row.get("project_id") or "platform-function-24k"
            row["round_id"] = "phase-02"
            row["round_index"] = "2"
            row["repeat_index"] = str(repeat_index)
            row["session_index"] = str(900000 + len(selected_main) + 1)
            row["session_id"] = _phase_two_session_id(row, repeat_index)
            row["task_id"] = f"{row['session_id']}_turn_1"
            row["turn_index"] = "1"
            row["turn_kind"] = "main_probe"
            row["trace_sample"] = "true"
            row["weight_sample"] = "true"
            row["desired_account_id"] = account_ids[account_counters[platform] % len(account_ids)]
            row["notes"] = f"phase_two_same_query_target={target_per_cell}; parent_cell={key}"
            account_counters[platform] += 1
            selected_main.append(row)
            selected_cell_counts[key] += 1

    all_rows: list[dict[str, str]] = []
    for row in selected_main:
        all_rows.extend(_three_turn_rows(row))

    fieldnames = list(rows[0].keys()) if rows else list(selected_main[0].keys()) if selected_main else []
    _write_csv_rows(main_out, selected_main, fieldnames=fieldnames)
    _write_csv_rows(allturns_out, all_rows, fieldnames=fieldnames)
    return PhaseTwoTaskPlan(
        schema_version="hedgehog.platform_function_phase_two_tasks.v1",
        generated_at=utc_now_iso(),
        selected_session_count=len(selected_main),
        selected_turn_count=len(all_rows),
        target_per_cell=target_per_cell,
        min_completed_per_cell=min_completed_per_cell,
        selected_by_platform=dict(sorted(Counter(row.get("platform", "") for row in selected_main).items())),
        selected_by_brand=dict(sorted(Counter(row.get("brand_id", "") for row in selected_main).items())),
        selected_by_question_class=dict(sorted(Counter(row.get("question_class", "") for row in selected_main).items())),
        selected_cells=dict(sorted(selected_cell_counts.items())),
        main_csv=str(main_out),
        allturns_csv=str(allturns_out),
        prompt_versions={"source": "source_json_no_restate_v2", "weight": "weight_json_v2"},
    )


def merge_valid_capture_dirs(source_dirs: Sequence[Path], out_dir: Path) -> ValidCaptureMergeReport:
    if out_dir.exists():
        for existing in out_dir.iterdir():
            if existing.is_symlink() or existing.is_file():
                existing.unlink()
    else:
        out_dir.mkdir(parents=True, exist_ok=True)

    by_task: dict[str, Path] = {}
    source_counts: dict[str, int] = {}
    for source_dir in source_dirs:
        count = 0
        if not source_dir.exists():
            source_counts[str(source_dir)] = 0
            continue
        for capture_path in source_dir.rglob("*.capture.json"):
            try:
                payload = json.loads(capture_path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            task_id = str(payload.get("task_id") or "").strip()
            answer_text = str(payload.get("answer_text") or "").strip()
            if not task_id or not answer_text:
                continue
            count += 1
            current = by_task.get(task_id)
            if current is None or capture_path.stat().st_mtime >= current.stat().st_mtime:
                by_task[task_id] = capture_path
        source_counts[str(source_dir)] = count

    for task_id, capture_path in sorted(by_task.items()):
        target = out_dir / _safe_capture_link_name(capture_path.name)
        if target.exists() or target.is_symlink():
            target = out_dir / f"{_safe_capture_link_name(task_id)}.capture.json"
        target.symlink_to(capture_path.resolve())

    return ValidCaptureMergeReport(
        schema_version="hedgehog.valid_capture_merge.v1",
        generated_at=utc_now_iso(),
        linked_capture_count=len(by_task),
        source_valid_counts=dict(sorted(source_counts.items())),
        out_dir=str(out_dir),
    )


def render_account_health_markdown(report: AccountHealthLedger) -> str:
    lines = [
        "# Account Health Ledger",
        "",
        f"- account_count: {report.account_count}",
        f"- state_counts: {report.state_counts}",
        "",
        "| platform | account | health | base | stage | completed | no_answer | browser_error | manual | suspended | latest_issue | action |",
        "|---|---|---|---|---|---:|---:|---:|---:|---:|---|---|",
    ]
    for row in report.rows:
        lines.append(
            f"| {row.platform} | {row.account_id} | {row.health_state} | {row.base_status} | {row.safety_stage} | "
            f"{row.completed_count} | {row.no_answer_count} | {row.browser_error_count} | "
            f"{row.manual_intervention_count} | {row.suspended_count} | {row.latest_issue_code} | {row.latest_recommended_action} |"
        )
    lines.extend(["", "## Truth Policy", "", f"- {report.truth_policy}", ""])
    return "\n".join(lines)


def render_account_health_json(report: AccountHealthLedger) -> str:
    return json.dumps(report.to_dict(), ensure_ascii=False, indent=2, sort_keys=True)


def write_account_health_csv(report: AccountHealthLedger, out: Path) -> None:
    rows = [item.to_dict() for item in report.rows]
    _write_csv_rows(out, rows, fieldnames=list(rows[0].keys()) if rows else [])


def render_rate_limit_markdown(report: PlatformRateLimitReport) -> str:
    lines = [
        "# Platform Rate-Limit Model",
        "",
        f"- run_json_count: {report.run_json_count}",
        f"- issue_count: {report.issue_count}",
        "",
        "| platform | accounts | completed | issues | suggested_limit | status_counts | question_counts |",
        "|---|---:|---:|---:|---:|---|---|",
    ]
    for profile in report.platform_profiles:
        lines.append(
            f"| {profile.platform} | {profile.account_count} | {profile.completed_count} | {profile.issue_count} | "
            f"{profile.suggested_per_account_run_limit} | {profile.issue_status_counts} | {profile.issue_question_class_counts} |"
        )
    lines.extend(["", "## Issues", "", "| platform | account | status | before | question_class | task | reason |", "|---|---|---|---:|---|---|---|"])
    for issue in report.issues:
        lines.append(
            f"| {issue.platform} | {issue.account_id} | {issue.status} | {issue.completed_before_issue} | "
            f"{issue.question_class} | {issue.task_id} | {issue.reason_code[:100]} |"
        )
    lines.extend(["", "## Truth Policy", "", f"- {report.truth_policy}", ""])
    return "\n".join(lines)


def render_rate_limit_json(report: PlatformRateLimitReport) -> str:
    return json.dumps(report.to_dict(), ensure_ascii=False, indent=2, sort_keys=True)


def write_rate_limit_csv(report: PlatformRateLimitReport, out: Path) -> None:
    rows = [item.to_dict() for item in report.issues]
    _write_csv_rows(out, rows, fieldnames=list(rows[0].keys()) if rows else [])


def render_retry_plan_json(plan: RetryPlan) -> str:
    return json.dumps(plan.to_dict(), ensure_ascii=False, indent=2, sort_keys=True)


def render_retry_plan_markdown(plan: RetryPlan) -> str:
    lines = [
        "# Browser Conversation Retry Plan",
        "",
        f"- retry_session_count: {plan.retry_session_count}",
        f"- retry_turn_count: {plan.retry_turn_count}",
        f"- cooled_accounts: {', '.join(plan.cooled_accounts) or 'none'}",
        f"- verification_accounts: {', '.join(plan.verification_accounts) or 'none'}",
        f"- retry_tasks_csv: {plan.retry_tasks_csv}",
        f"- retry_account_pool_json: {plan.retry_account_pool_json}",
        "",
        "## Retry Reasons",
        "",
    ]
    lines.extend(f"- {session}: {reason}" for session, reason in plan.retry_reasons.items())
    lines.append("")
    return "\n".join(lines)


def render_human_verification_worklist_json(worklist: HumanVerificationWorklist) -> str:
    return json.dumps(worklist.to_dict(), ensure_ascii=False, indent=2, sort_keys=True)


def render_human_verification_worklist_markdown(worklist: HumanVerificationWorklist) -> str:
    lines = [
        "# Human Verification Worklist",
        "",
        f"- item_count: {worklist.item_count}",
        f"- account_count: {worklist.account_count}",
        f"- updated_account_pool_json: {worklist.updated_account_pool_json}",
        "",
        "| platform | account | status | reason | task | profile | screenshot | action |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for item in worklist.items:
        lines.append(
            f"| {item.platform} | {item.account_id} | {item.status} | {_clip_cell(item.reason_code, 80)} | "
            f"{item.task_id} | {item.profile_dir} | {item.screenshot_path} | {item.recommended_action} |"
        )
    if not worklist.items:
        lines.append("| - | - | - | - | - | - | - | no human verification work needed |")
    lines.extend(
        [
            "",
            "## Operator SOP",
            "",
            "1. Open the preserved browser profile for the account.",
            "2. Complete login, SMS, QR, slider, or image verification manually.",
            "3. Run 1-3 canary samples with that account only.",
            "4. Restore the account to warming only after canary samples complete with valid answers.",
            "",
            "## Truth Policy",
            "",
            f"- {worklist.truth_policy}",
            "",
        ]
    )
    return "\n".join(lines)


def render_phase_two_task_plan_json(plan: PhaseTwoTaskPlan) -> str:
    return json.dumps(plan.to_dict(), ensure_ascii=False, indent=2, sort_keys=True)


def render_phase_two_task_plan_markdown(plan: PhaseTwoTaskPlan) -> str:
    lines = [
        "# Platform Function Phase 2 Task Plan",
        "",
        f"- selected_session_count: {plan.selected_session_count}",
        f"- selected_turn_count: {plan.selected_turn_count}",
        f"- target_per_cell: {plan.target_per_cell}",
        f"- min_completed_per_cell: {plan.min_completed_per_cell}",
        f"- main_csv: {plan.main_csv}",
        f"- allturns_csv: {plan.allturns_csv}",
        "",
        "## Selected Cells",
        "",
    ]
    lines.extend(f"- {cell}: {count}" for cell, count in plan.selected_cells.items())
    lines.append("")
    return "\n".join(lines)


def render_valid_capture_merge_json(report: ValidCaptureMergeReport) -> str:
    return json.dumps(report.to_dict(), ensure_ascii=False, indent=2, sort_keys=True)


def _load_json(path: Path) -> dict[str, Any]:
    if not path or not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def _read_csv_rows(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8", newline="") as handle:
        return [dict(row) for row in csv.DictReader(handle)]


def _write_csv_rows(path: Path, rows: Sequence[Mapping[str, Any]], *, fieldnames: Sequence[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(fieldnames))
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key, "") for key in fieldnames})


def _task_account_map(run: Mapping[str, Any]) -> dict[str, str]:
    mapping: dict[str, str] = {}
    for assignment in run.get("assignments", []):
        account_id = str(assignment.get("account_id") or "")
        session_id = str(assignment.get("session_id") or assignment.get("task_id") or "")
        if session_id and account_id:
            mapping[session_id] = account_id
        task_id = str(assignment.get("task_id") or "")
        if task_id and account_id:
            mapping[task_id] = account_id
        for task_id in assignment.get("turn_task_ids", []) or []:
            if task_id and account_id:
                mapping[str(task_id)] = account_id
    return mapping


def _task_profile_map(run: Mapping[str, Any]) -> dict[str, str]:
    mapping: dict[str, str] = {}
    for assignment in run.get("assignments", []):
        profile_dir = str(assignment.get("profile_dir") or "")
        if not profile_dir:
            continue
        session_id = str(assignment.get("session_id") or assignment.get("task_id") or "")
        if session_id:
            mapping[session_id] = profile_dir
        task_id = str(assignment.get("task_id") or "")
        if task_id:
            mapping[task_id] = profile_dir
        for turn_task_id in assignment.get("turn_task_ids", []) or []:
            if turn_task_id:
                mapping[str(turn_task_id)] = profile_dir
    return mapping


def _health_state(base_status: str, safety_stage: str, issue_code: str) -> str:
    parts = {base_status.lower(), safety_stage.lower(), issue_code.lower()}
    joined = " ".join(parts)
    if parts & BLOCKED_STATUSES or "account_suspended" in joined or "account_restricted" in joined:
        return "frozen"
    if parts & VERIFY_STATUSES or "captcha" in joined or "login" in joined or "verification" in joined:
        return "needs_verification"
    if parts & COOLDOWN_STATUSES or "timeout" in joined:
        return "cooldown"
    if base_status.lower() in ACTIVE_STATUSES and safety_stage.lower() not in BLOCKED_STATUSES:
        return "available"
    if base_status.lower() in {"needs_login", "login_required"}:
        return "needs_verification"
    return "watch"


def _is_operational_issue(status: str) -> bool:
    normalized = status.lower()
    return normalized and normalized != "completed" and (
        normalized in COOLDOWN_STATUSES
        or normalized in VERIFY_STATUSES
        or normalized in BLOCKED_STATUSES
        or "captcha" in normalized
        or "login" in normalized
        or "suspended" in normalized
        or "restricted" in normalized
    )


def _event_should_cool_account(event: Mapping[str, Any]) -> bool:
    """Return true only for account-specific issues.

    Browser/network instability should trigger lower concurrency and retry, but
    it should not remove every profile from the pool. Otherwise one transient
    tunnel failure can make the retry plan unusable.
    """

    reason_code = str(event.get("reason_code") or "").lower()
    status = str(event.get("status") or "").lower()
    if reason_code in {"browser_or_ui_instability", "browser_error"}:
        return False
    if "tunnel_connection_failed" in str(event.get("reason_excerpt") or "").lower():
        return False
    if reason_code in {"submitted_no_answer_detected", "account_suspended", "account_restricted"}:
        return True
    if "captcha" in reason_code or "login" in reason_code or "verify" in reason_code:
        return True
    return status == "pause"


def _event_requires_human_verification(event: Mapping[str, Any]) -> bool:
    reason_code = str(event.get("reason_code") or "").lower()
    recommended_action = str(event.get("recommended_action") or "").lower()
    joined = f"{reason_code} {recommended_action}"
    return any(
        token in joined
        for token in (
            "human_verification",
            "captcha",
            "login_required",
            "session_expired",
            "manual_relogin",
            "图形验证码",
            "安全验证",
            "重新登录",
            "请完成验证",
        )
    )


def _result_should_cool_account(result: Mapping[str, Any]) -> bool:
    status = str(result.get("status") or "").lower()
    reason = str(result.get("reason") or "").lower()
    if status in {"browser_error"} or "tunnel_connection_failed" in reason:
        return False
    if status in {"submitted_no_answer_detected", "manual_intervention_required", "account_suspended", "account_restricted"}:
        return True
    if "captcha" in status or "login" in status or "verify" in status:
        return True
    return False


def _result_requires_human_verification(result: Mapping[str, Any]) -> bool:
    status = str(result.get("status") or "").lower()
    reason = str(result.get("reason") or "").lower()
    joined = f"{status} {reason}"
    return (
        status in VERIFY_STATUSES
        or any(
            token in joined
            for token in (
                "human_verification",
                "captcha",
                "图形验证码",
                "安全验证",
                "请完成验证",
                "login_required",
                "session_expired",
                "会话过期",
                "重新登录",
                "扫码",
                "短信验证码",
            )
        )
    )


def _mark_account_needs_verification(account: dict[str, Any]) -> None:
    account["status"] = "needs_verification"
    account["safety_stage"] = "verification_hold"
    account["login_state"] = "manual_verification_required"
    account["per_run_task_limit"] = min(max(_safe_int(account.get("per_run_task_limit"), 3), 1), 3)
    account["cooldown_seconds"] = max(_safe_int(account.get("cooldown_seconds"), 0), 3600)
    account["notes"] = (
        "Paused after login/captcha/human-verification gate. Operator must complete verification in the preserved "
        "browser profile, then run 1-3 canary samples before restoring warming."
    )


def _sanitize_account_pool_for_operational_output(pool: Mapping[str, Any]) -> dict[str, Any]:
    sanitized = dict(pool)
    accounts = []
    for account in pool.get("accounts", []) if isinstance(pool.get("accounts"), list) else []:
        if not isinstance(account, Mapping):
            continue
        accounts.append({key: value for key, value in account.items() if not _is_sensitive_key(key)})
    sanitized["accounts"] = accounts
    return sanitized


def _is_sensitive_key(key: str) -> bool:
    normalized = str(key or "").lower()
    return any(
        token in normalized
        for token in (
            "password",
            "secret",
            "token",
            "cookie",
            "sms",
            "otp",
            "phone",
            "mobile",
            "email",
            "验证码",
            "密码",
            "密钥",
            "手机号",
            "邮箱",
        )
    )


def _clip_cell(value: str, limit: int) -> str:
    normalized = " ".join(str(value or "").split())
    if len(normalized) <= limit:
        return normalized
    return normalized[: max(0, limit - 3)] + "..."


def _session_id(task_id: str) -> str:
    return task_id.rsplit("_turn_", 1)[0] if "_turn_" in task_id else task_id


def _row_session_id(row: Mapping[str, Any]) -> str:
    explicit = str(row.get("session_id") or "")
    if explicit:
        return explicit
    return _session_id(str(row.get("task_id") or ""))


def _answered_capture_task_ids(capture_dir: Path) -> set[str]:
    completed: set[str] = set()
    if not capture_dir or not capture_dir.exists():
        return completed
    for capture_path in capture_dir.rglob("*.capture.json"):
        try:
            payload = json.loads(capture_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        task_id = str(payload.get("task_id") or "").strip()
        answer = str(payload.get("answer_text") or "").strip()
        if task_id and answer:
            completed.add(task_id)
    return completed


def _answered_capture_cell_stats(capture_dir: Path) -> tuple[Counter[str], Counter[str]]:
    """Count answered main-turn captures by cell, including generated Phase-2 ids."""

    counts: Counter[str] = Counter()
    max_repeat: Counter[str] = Counter()
    if not capture_dir or not capture_dir.exists():
        return counts, max_repeat
    seen_task_ids: set[str] = set()
    for capture_path in capture_dir.rglob("*.capture.json"):
        try:
            payload = json.loads(capture_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        task_id = str(payload.get("task_id") or "").strip()
        if not task_id or task_id in seen_task_ids:
            continue
        seen_task_ids.add(task_id)
        if _capture_turn_index(payload, task_id) != 1:
            continue
        answer = str(payload.get("answer_text") or "").strip()
        if not answer:
            continue
        key, repeat = _capture_cell_key_and_repeat(payload, task_id)
        if not key:
            continue
        counts[key] += 1
        max_repeat[key] = max(max_repeat[key], repeat)
    return counts, max_repeat


def _task_tags(task_id: str) -> tuple[str, str, str]:
    brand_ids = ("huohuotu_alilo", "pudu_robotics", "techtcm_wenzhen", "moka_hr_saas")
    question_classes = (
        "brand_entity_fact",
        "brand_ranking",
        "category_recommendation",
        "competitor_comparison",
        "conversion_purchase",
        "risk_negative",
    )
    brand = next((item for item in brand_ids if item in task_id), "")
    question = next((item for item in question_classes if item in task_id), "")
    turn = task_id.rsplit("_turn_", 1)[1] if "_turn_" in task_id else ""
    return brand, question, turn


def _capture_turn_index(payload: Mapping[str, Any], task_id: str) -> int:
    value = payload.get("turn_index") or (payload.get("metadata") or {}).get("turn_index")
    parsed = _safe_int(value, 0)
    if parsed:
        return parsed
    match = re.search(r"_turn_(\d+)$", task_id)
    return _safe_int(match.group(1), 0) if match else 0


def _capture_cell_key_and_repeat(payload: Mapping[str, Any], task_id: str) -> tuple[str, int]:
    platform = str(payload.get("platform") or "")
    brand, question, _turn = _task_tags(task_id)
    question = question or str(payload.get("question_type") or "")
    match = re.search(r"_v(\d+)_r(\d+)(?:_turn_\d+)?$", task_id)
    variant = _safe_int(match.group(1), 0) if match else 0
    repeat = _safe_int(match.group(2), 0) if match else 0
    if not platform or not brand or not question or not variant:
        return "", repeat
    return "|".join([platform, brand, question, f"v{variant:02d}"]), repeat


def _cell_key(row: Mapping[str, Any]) -> str:
    return "|".join(
        [
            str(row.get("platform") or ""),
            str(row.get("brand_id") or ""),
            str(row.get("question_class") or ""),
            f"v{_safe_int(row.get('variant_index'), 0):02d}",
        ]
    )


def _cell_part(cell_key: str, index: int) -> str:
    parts = cell_key.split("|")
    return parts[index] if index < len(parts) else ""


def _safe_int(value: Any, default: int = 0) -> int:
    try:
        return int(str(value))
    except (TypeError, ValueError):
        return default


def _active_account_ids_by_platform(account_pool_json: Path) -> dict[str, tuple[str, ...]]:
    payload = _load_json(account_pool_json)
    grouped: dict[str, list[str]] = defaultdict(list)
    for account in payload.get("accounts", []):
        status = str(account.get("status") or "").lower()
        stage = str(account.get("safety_stage") or "").lower()
        account_id = str(account.get("account_id") or "")
        platform = str(account.get("platform") or "")
        if account_id and platform and status in ACTIVE_STATUSES and stage not in BLOCKED_STATUSES:
            grouped[platform].append(account_id)
    return {platform: tuple(items) for platform, items in grouped.items()}


def _phase_two_session_id(row: Mapping[str, Any], repeat_index: int) -> str:
    platform = row.get("platform", "platform")
    brand = row.get("brand_id", "brand")
    question = row.get("question_class", "question")
    variant = _safe_int(row.get("variant_index"), 0)
    return f"platform-function-24k_phase-02_{platform}_{brand}_{question}_v{variant:02d}_r{repeat_index:03d}"


def _three_turn_rows(main_row: Mapping[str, str]) -> tuple[dict[str, str], dict[str, str], dict[str, str]]:
    session_id = str(main_row.get("session_id") or _session_id(str(main_row.get("task_id") or "")))
    first = dict(main_row)
    first["task_id"] = f"{session_id}_turn_1"
    first["turn_index"] = "1"
    first["turn_kind"] = "main_probe"

    second = dict(main_row)
    second["task_id"] = f"{session_id}_turn_2"
    second["turn_index"] = "2"
    second["turn_kind"] = "source_interrogation"
    second["query_text"] = SOURCE_INTERROGATION_PROMPT_V2
    second["notes"] = f"same_session_source_trace_for={session_id}; prompt_version=source_json_no_restate_v2"
    second["trace_sample"] = "true"
    second["weight_sample"] = "true"

    third = dict(main_row)
    third["task_id"] = f"{session_id}_turn_3"
    third["turn_index"] = "3"
    third["turn_kind"] = "weight_interrogation"
    third["query_text"] = WEIGHT_INTERROGATION_PROMPT_V2
    third["notes"] = f"same_session_weight_trace_for={session_id}; prompt_version=weight_json_v2"
    third["trace_sample"] = "true"
    third["weight_sample"] = "true"
    return first, second, third


def _safe_capture_link_name(value: str) -> str:
    return "".join(ch if ch.isalnum() or ch in "._-" else "_" for ch in value)
