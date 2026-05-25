#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import json
import time
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(description="Monitor one platform-function browser sampling tranche.")
    parser.add_argument("--base-dir", type=Path, default=Path("outputs/intelligence-campaign/platform-function-24k"))
    parser.add_argument("--tranche-csv", type=Path, required=True)
    parser.add_argument("--capture-dir", type=Path, default=None)
    parser.add_argument("--target", type=int, default=None)
    parser.add_argument("--label", default="")
    args = parser.parse_args()

    capture_dir = args.capture_dir or args.base_dir / "round-01-captures"
    tranche_start = args.tranche_csv.stat().st_mtime
    wanted: dict[str, str] = {}
    with args.tranche_csv.open(encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            task_id = str(row.get("task_id") or "")
            if task_id:
                wanted[task_id] = str(row.get("desired_account_id") or "")

    latest: dict[tuple[str, str], tuple[Path, dict]] = {}
    for capture_path in capture_dir.rglob("*.capture.json"):
        if capture_path.stat().st_mtime < tranche_start:
            continue
        try:
            payload = json.loads(capture_path.read_text(encoding="utf-8"))
        except Exception:
            continue
        task_id = str(payload.get("task_id") or "")
        if task_id not in wanted:
            continue
        metadata = payload.get("metadata") or {}
        account_id = str(metadata.get("account_id") or payload.get("account_id") or capture_path.parts[-2])
        if wanted[task_id] and account_id != wanted[task_id]:
            continue
        key = (task_id, account_id)
        if key not in latest or capture_path.stat().st_mtime > latest[key][0].stat().st_mtime:
            latest[key] = (capture_path, payload)

    by_account: dict[str, int] = {}
    statuses: dict[str, int] = {}
    bad: list[tuple[str, str, str, str]] = []
    latest_mtime = 0.0
    for (task_id, account_id), (capture_path, payload) in latest.items():
        metadata = payload.get("metadata") or {}
        status = str(metadata.get("browser_sampling_status") or ("completed" if str(payload.get("answer_text") or "").strip() else "missing_answer"))
        statuses[status] = statuses.get(status, 0) + 1
        by_account[account_id] = by_account.get(account_id, 0) + 1
        latest_mtime = max(latest_mtime, capture_path.stat().st_mtime)
        if status != "completed":
            bad.append((task_id, account_id, status, str(metadata.get("browser_sampling_reason") or "")))

    target = args.target if args.target is not None else len(wanted)
    report = {
        "tranche": args.label or args.tranche_csv.stem,
        "done": len(latest),
        "remaining": target - len(latest),
        "bad": len(bad),
        "statuses": statuses,
        "by": dict(sorted(by_account.items())),
        "latest": time.strftime("%H:%M:%S", time.localtime(latest_mtime)) if latest_mtime else "",
    }
    print(json.dumps(report, ensure_ascii=False, sort_keys=True))
    for item in bad[-8:]:
        print("BAD", item)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
