from __future__ import annotations

import argparse
import hashlib
import math
from datetime import datetime
from pathlib import Path
from typing import Any

from _common import atomic_write_json, canonical_json, load_object, require_sha256, sha256_file

ALLOWED_RESULTS = {"SUPPORTED", "NOT_SUPPORTED", "INCONCLUSIVE", "STOPPED"}
ALLOWED_NEXT = {"CONTINUE", "REFRAME", "RETEST", "STOP"}


def require_text(value: Any, field: str, *, minimum: int = 1, maximum: int = 1000) -> str:
    text = str(value or "").strip()
    if not minimum <= len(text) <= maximum:
        raise ValueError(f"{field} length must be {minimum}..{maximum}")
    return text


def require_time(value: Any, field: str) -> str:
    text = require_text(value, field, maximum=64)
    parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError(f"{field} must include a timezone")
    return text


def require_number(value: Any, field: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)):
        raise ValueError(f"{field} must be a finite number")
    return float(value)


def validate_outcome(card: dict, request: dict, card_sha256: str) -> tuple[dict, dict]:
    if card.get("status") != "HUMAN_APPROVED_LOCAL_DRAFT":
        raise ValueError("experiment card is not a human-approved local draft")
    experiment_id = require_text(request.get("experiment_id"), "experiment_id", maximum=64)
    if experiment_id != card.get("experiment_id"):
        raise ValueError("experiment_id does not match the experiment card")
    result = require_text(request.get("result"), "result", maximum=32)
    if result not in ALLOWED_RESULTS:
        raise ValueError("unsupported result")
    next_decision = require_text(request.get("next_decision"), "next_decision", maximum=32)
    if next_decision not in ALLOWED_NEXT:
        raise ValueError("unsupported next_decision")
    reviewer = require_text(request.get("reviewer_alias"), "reviewer_alias", minimum=3, maximum=64)
    rationale = require_text(request.get("rationale"), "rationale", minimum=8, maximum=1000)
    reviewed_at = require_time(request.get("reviewed_at"), "reviewed_at")

    measurement = request.get("measurement")
    if not isinstance(measurement, dict):
        raise ValueError("measurement object is required")
    started_at = require_time(measurement.get("started_at"), "measurement.started_at")
    ended_at = require_time(measurement.get("ended_at"), "measurement.ended_at")
    if datetime.fromisoformat(ended_at.replace("Z", "+00:00")) <= datetime.fromisoformat(started_at.replace("Z", "+00:00")):
        raise ValueError("measurement.ended_at must be later than started_at")
    normalized_measurement = {
        "metric_name": require_text(measurement.get("metric_name"), "measurement.metric_name", minimum=3, maximum=200),
        "baseline_value": require_number(measurement.get("baseline_value"), "measurement.baseline_value"),
        "observed_value": require_number(measurement.get("observed_value"), "measurement.observed_value"),
        "unit": require_text(measurement.get("unit"), "measurement.unit", maximum=32),
        "started_at": started_at,
        "ended_at": ended_at,
    }

    evidence = request.get("evidence")
    if not isinstance(evidence, list) or not 1 <= len(evidence) <= 20:
        raise ValueError("evidence must contain 1..20 items")
    seen: set[str] = set()
    normalized_evidence: list[dict] = []
    for item in evidence:
        if not isinstance(item, dict):
            raise ValueError("outcome evidence must be objects")
        evidence_id = require_text(item.get("id"), "evidence[].id", maximum=100)
        if evidence_id in seen:
            raise ValueError("outcome evidence ids must be unique")
        seen.add(evidence_id)
        normalized = {
            "id": evidence_id,
            "kind": require_text(item.get("kind"), "evidence[].kind", maximum=64),
            "receipt_id": require_text(item.get("receipt_id"), "evidence[].receipt_id", maximum=200),
            "source_file_sha256": require_sha256(item.get("source_file_sha256"), "evidence[].source_file_sha256"),
            "observed_at": require_time(item.get("observed_at"), "evidence[].observed_at"),
            "note": require_text(item.get("note"), "evidence[].note", minimum=4, maximum=500),
        }
        if card.get("evidence_mode") == "live_cli":
            normalized["request_sha256"] = require_sha256(item.get("request_sha256"), "evidence[].request_sha256")
        normalized_evidence.append(normalized)

    normalized_request = {
        "experiment_id": experiment_id,
        "result": result,
        "next_decision": next_decision,
        "reviewer_alias": reviewer,
        "rationale": rationale,
        "reviewed_at": reviewed_at,
        "measurement": normalized_measurement,
        "evidence": normalized_evidence,
    }
    learning_id = "learn-" + hashlib.sha256(canonical_json({"experiment_card_sha256": card_sha256, **normalized_request}).encode("utf-8")).hexdigest()[:16]
    receipt = {
        "schema_version": 1,
        "status": "HUMAN_REVIEWED_LOCAL_RESULT",
        "learning_id": learning_id,
        "experiment_id": experiment_id,
        "experiment_card_sha256": card_sha256,
        **normalized_request,
        "platform_write_operations": 0,
        "publication_authorized": False,
        "causal_claim_authorized": False,
    }
    learning_card = {
        "schema_version": 1,
        "learning_id": learning_id,
        "status": "LOCAL_LEARNING_CARD",
        "experiment_id": experiment_id,
        "candidate_id": card.get("candidate_id"),
        "title": card.get("title"),
        "hypothesis": card.get("hypothesis"),
        "target_audience": card.get("target_audience"),
        "result": result,
        "measurement": normalized_measurement,
        "rationale": rationale,
        "next_decision": next_decision,
        "evidence_ids": [item["id"] for item in normalized_evidence],
        "reviewer_alias": reviewer,
        "reviewed_at": reviewed_at,
        "limitations": [
            "Human-reviewed observation; does not by itself establish causality.",
            "No platform write operation was performed or authorized.",
        ],
    }
    return receipt, learning_card


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--experiment-card", type=Path, required=True)
    parser.add_argument("--outcome", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    card_path, outcome_path, output_dir = args.experiment_card.resolve(), args.outcome.resolve(), args.output_dir.resolve()
    if output_dir.exists() and any(output_dir.iterdir()):
        raise ValueError("output directory must be new or empty")
    card = load_object(card_path)
    receipt, learning = validate_outcome(card, load_object(outcome_path), sha256_file(card_path))
    atomic_write_json(output_dir / "experiment-outcome-receipt.json", receipt)
    atomic_write_json(output_dir / "learning-card.json", learning)
    print(f"OUTCOME_RECORDED {output_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
