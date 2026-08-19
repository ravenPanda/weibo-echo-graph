from __future__ import annotations

import argparse
from datetime import datetime
from pathlib import Path

from _common import atomic_write_json, load_object, reject_political, sha256_text

READ_COMMANDS = {
    "search statuses/limited", "statuses user_timeline/biz", "statuses user_timeline/other",
    "comments show/biz", "comments to_me/biz", "comments mentions/biz", "comments show/all",
    "statuses repost_timeline/biz", "attitudes show/biz", "users statistic/biz",
    "users behavior_trend", "users receive_like_count",
}


def parse_time(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def validate_windows(windows: list[dict]) -> list[dict]:
    if len(windows) < 2:
        raise ValueError("at least two windows are required")
    ordered = sorted(windows, key=lambda item: parse_time(item["start_at"]))
    seen = set()
    durations = []
    previous_end = None
    for window in ordered:
        if window["id"] in seen:
            raise ValueError("window ids must be unique")
        seen.add(window["id"])
        start, end = parse_time(window["start_at"]), parse_time(window["end_at"])
        if end <= start:
            raise ValueError("window end must be after start")
        if previous_end is not None and start < previous_end:
            raise ValueError("observation windows must not overlap")
        previous_end = end
        durations.append((end - start).total_seconds())
    if max(durations) / min(durations) > 1.10:
        raise ValueError("observation windows must be comparable within 10 percent duration")
    return ordered


def add_call(calls: list[dict], stage: str, command: str, window: dict, parameters: dict, paid: bool = False) -> None:
    if command not in READ_COMMANDS:
        raise ValueError(f"unsupported read command: {command}")
    canonical = f"{stage}|{command}|{window['id']}|{sorted(parameters.items())}"
    calls.append({"call_id": "call-" + sha256_text(canonical)[:12], "stage": stage, "command": command, "method": "GET", "window_id": window["id"], "parameters": parameters, "requires_paid_plan": paid})


def build_plan(config: dict) -> dict:
    watches = config.get("watches")
    if not isinstance(watches, list) or not 1 <= len(watches) <= 5:
        raise ValueError("watches must contain 1-5 entries")
    windows = validate_windows(config.get("windows") or [])
    ceiling = config.get("request_ceiling")
    if not isinstance(ceiling, int) or not 1 <= ceiling <= 100:
        raise ValueError("request_ceiling must be 1-100")
    credit_ceiling = config.get("credit_ceiling")
    if not isinstance(credit_ceiling, int) or credit_ceiling < 0:
        raise ValueError("credit_ceiling must be a non-negative integer")
    generated_at = parse_time(config["generated_at"])
    execute_not_after = parse_time(config["execute_not_after"])
    if execute_not_after <= generated_at:
        raise ValueError("execute_not_after must be after generated_at")
    calls: list[dict] = []
    for watch in watches:
        label, query = str(watch.get("label", "")), str(watch.get("query", ""))
        if not label or not query:
            raise ValueError("watch label and query are required")
        reject_political(label + " " + query)
        for window in windows:
            start, end = parse_time(window["start_at"]), parse_time(window["end_at"])
            add_call(calls, "forming_signal", "search statuses/limited", window, {"q": query, "type": 1, "sort": "time", "count": min(int(config.get("count", 20)), 50), "starttime": int(start.timestamp()), "endtime": int(end.timestamp())})
    own_post_ids = config.get("own_post_ids") or []
    if not isinstance(own_post_ids, list) or len(own_post_ids) > 10 or any(not str(value).isdigit() for value in own_post_ids):
        raise ValueError("own_post_ids must contain at most 10 numeric ids")
    for window in windows:
        add_call(calls, "own_content_baseline", "statuses user_timeline/biz", window, {"count": 50, "feature": 0})
        add_call(calls, "received_comments", "comments to_me/biz", window, {"count": 50})
        for post_id in own_post_ids:
            add_call(calls, "comment_product_manager", "comments show/biz", window, {"id": int(post_id), "count": 50})
            add_call(calls, "narrative_reframe", "statuses repost_timeline/biz", window, {"id": int(post_id), "count": 50})
        if config.get("include_growth_metrics", True):
            start_date, end_date = parse_time(window["start_at"]).date().isoformat(), parse_time(window["end_at"]).date().isoformat()
            add_call(calls, "growth_review", "users statistic/biz", window, {"starttime": start_date, "endtime": end_date}, paid=True)
            add_call(calls, "growth_review", "users behavior_trend", window, {"starttime": start_date, "endtime": end_date}, paid=True)
            add_call(calls, "growth_review", "users receive_like_count", window, {"starttime": start_date, "endtime": end_date}, paid=True)
    if len(calls) > ceiling:
        raise ValueError(f"planned calls {len(calls)} exceed request ceiling {ceiling}")
    return {"schema_version": 2, "status": "PLANNED_NOT_EXECUTED", "platform_write_operations": 0, "generated_at": config["generated_at"], "execute_not_after": config["execute_not_after"], "request_ceiling": ceiling, "credit_ceiling": credit_ceiling, "planned_calls": len(calls), "calls": calls, "limitations": ["The platform determines actual credits; reconcile before and after execution.", "The plan expires at execute_not_after and performs no platform writes.", "A completed plan still does not prove a trend or causal effect."]}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    atomic_write_json(args.output.resolve(), build_plan(load_object(args.config.resolve())))
    print(f"PLAN_READY {args.output.resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
