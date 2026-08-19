from __future__ import annotations

import argparse
from collections import OrderedDict
from datetime import datetime
from pathlib import Path
from typing import Any

from _common import alias, atomic_write_json, load_object, redact, reject_political, require_sha256, sha256_file, sha256_text

COMMAND_KINDS = {
    "search statuses/limited": "status",
    "statuses user_timeline/biz": "own_status",
    "statuses user_timeline/other": "status",
    "comments show/biz": "own_comment",
    "comments to_me/biz": "own_comment",
    "comments mentions/biz": "own_comment",
    "comments show/all": "public_comment",
    "statuses repost_timeline/biz": "repost",
    "attitudes show/biz": "attitude",
    "users statistic/biz": "metric",
    "users behavior_trend": "metric",
    "users receive_like_count": "metric",
}


def parse_time(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def find_records(value: Any) -> list[dict]:
    found: list[dict] = []
    if isinstance(value, dict):
        if ("id" in value or "idstr" in value) and any(key in value for key in ("text", "content", "comment")):
            found.append(value)
        else:
            for child in value.values():
                found.extend(find_records(child))
    elif isinstance(value, list):
        for child in value:
            found.extend(find_records(child))
    return found


def find_metric_records(value: Any) -> list[dict]:
    """Find dated aggregate rows without guessing a timestamp for an undated metric."""
    found: list[dict] = []
    if isinstance(value, dict):
        time_key = next((key for key in ("created_at", "date", "day", "stat_date") if value.get(key)), None)
        numeric = {key: child for key, child in value.items() if isinstance(child, (int, float)) and not isinstance(child, bool) and key not in {"id", "uid", "user_id"}}
        if time_key and numeric:
            found.append({"observed_at": value[time_key], "metrics": numeric})
        else:
            for child in value.values():
                found.extend(find_metric_records(child))
    elif isinstance(value, list):
        for child in value:
            found.extend(find_metric_records(child))
    return found


def metric_time(value: Any, start_at: str, end_at: str) -> tuple[str, str]:
    text = str(value)
    if len(text) == 10 and text[4] == "-" and text[7] == "-":
        start, end = parse_time(start_at), parse_time(end_at)
        observed_date = datetime.fromisoformat(text).date()
        if not start.date() <= observed_date <= end.date():
            raise ValueError("dated metric falls outside its observation window")
        return (start + (end - start) / 2).isoformat(), "day"
    parse_time(text)
    return text, "timestamp"


def validate_receipt(item: dict, path: Path) -> tuple[str, str]:
    command = str(item.get("command", ""))
    if command not in COMMAND_KINDS or item.get("method") != "GET":
        raise ValueError("only approved GET commands are accepted")
    receipt = item.get("receipt")
    if not isinstance(receipt, dict) or receipt.get("status") != "COMPLETED":
        raise ValueError("a completed collection receipt is required")
    for field in ("receipt_id", "requested_at", "completed_at", "request_sha256", "response_sha256"):
        if not receipt.get(field):
            raise ValueError(f"receipt missing {field}")
    requested, completed = parse_time(receipt["requested_at"]), parse_time(receipt["completed_at"])
    if completed < requested:
        raise ValueError("receipt completed_at precedes requested_at")
    request_hash = require_sha256(receipt["request_sha256"], "request_sha256")
    response_hash = require_sha256(receipt["response_sha256"], "response_sha256")
    actual = sha256_file(path)
    if actual != response_hash:
        raise ValueError("response SHA-256 does not match the collection receipt")
    return request_hash, actual


def normalize(manifest: dict, base: Path) -> dict:
    salt, subject = str(manifest.get("author_salt", "")), str(manifest.get("subject", ""))
    keywords = [str(value) for value in manifest.get("keywords", [])]
    reject_political(subject + " " + " ".join(keywords))
    inputs = manifest.get("inputs")
    if not isinstance(inputs, list) or not inputs:
        raise ValueError("manifest inputs are required")
    window_map: OrderedDict[str, dict] = OrderedDict()
    evidence: list[dict] = []
    seen_records: set[tuple[str, str, str]] = set()
    seen_receipts: set[str] = set()
    for item in inputs:
        relative = Path(str(item["path"]))
        path = (base / relative).resolve()
        if path == base or base not in path.parents:
            raise ValueError("input path escapes manifest directory")
        command = str(item.get("command", ""))
        request_hash, response_hash = validate_receipt(item, path)
        receipt_id = str(item["receipt"]["receipt_id"])
        if receipt_id in seen_receipts:
            raise ValueError("receipt ids must be unique")
        seen_receipts.add(receipt_id)
        window_id = str(item["window_id"])
        window_identity = (str(item["start_at"]), str(item["end_at"]))
        if window_id in window_map and (window_map[window_id]["start_at"], window_map[window_id]["end_at"]) != window_identity:
            raise ValueError("duplicate window id has inconsistent boundaries")
        window_map.setdefault(window_id, {"id": window_id, "start_at": window_identity[0], "end_at": window_identity[1], "receipt_ids": []})
        window_map[window_id]["receipt_ids"].append(receipt_id)
        kind = COMMAND_KINDS[command]
        payload = load_object(path)
        if kind == "metric":
            metric_rows = find_metric_records(payload)
            if not metric_rows:
                raise ValueError("metric response has no dated numeric observations")
            for row_index, row in enumerate(metric_rows):
                created_at, time_precision = metric_time(row["observed_at"], window_identity[0], window_identity[1])
                for metric_name, metric_value in sorted(row["metrics"].items()):
                    record_id = f"{receipt_id}:{row_index}:{metric_name}"
                    record_key = (window_id, command, record_id)
                    if record_key in seen_records:
                        continue
                    seen_records.add(record_key)
                    evidence_id = "ev-" + sha256_text(f"{window_id}|{command}|{record_id}|{response_hash}")[:16]
                    evidence.append({"id": evidence_id, "source_id": record_id, "kind": "metric", "window_id": window_id, "author_alias": "current-account-aggregate", "text": "", "text_sha256": sha256_text(""), "created_at": created_at, "source_observed_at": str(row["observed_at"]), "time_precision": time_precision, "metric_name": f"{command}:{metric_name}", "metric_value": metric_value, "source_command": command, "receipt_id": receipt_id, "request_sha256": request_hash, "source_file_sha256": response_hash})
            continue
        for record in find_records(payload):
            record_id = str(record.get("idstr") or record.get("id"))
            record_key = (window_id, command, record_id)
            if record_key in seen_records:
                continue
            seen_records.add(record_key)
            user = record.get("user") if isinstance(record.get("user"), dict) else {}
            author_value = str(user.get("idstr") or user.get("id") or record.get("user_id") or "unknown")
            text = redact(str(record.get("text") or record.get("content") or record.get("comment") or ""))[:1000]
            created_at = str(record.get("created_at") or "")
            if not created_at:
                raise ValueError("evidence created_at is required")
            evidence_id = "ev-" + sha256_text(f"{window_id}|{command}|{record_id}|{response_hash}")[:16]
            evidence.append({"id": evidence_id, "source_id": record_id, "kind": kind, "window_id": window_id, "author_alias": alias(author_value, salt), "text": text, "text_sha256": sha256_text(text), "created_at": created_at, "source_command": command, "receipt_id": receipt_id, "request_sha256": request_hash, "source_file_sha256": response_hash})
    return {"schema_version": 2, "evidence_mode": "live_cli", "subject": subject, "keywords": keywords, "claims": manifest.get("claims", []), "windows": list(window_map.values()), "evidence": evidence, "privacy": {"authors": "pseudonymized", "contacts": "redacted", "platform_writes": 0}}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    manifest_path = args.manifest.resolve()
    atomic_write_json(args.output.resolve(), normalize(load_object(manifest_path), manifest_path.parent))
    print(f"NORMALIZED {args.output.resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
