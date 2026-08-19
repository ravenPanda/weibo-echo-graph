from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime
from pathlib import Path
from typing import Any

from _common import atomic_write_json, canonical_json, load_object, sha256_file, sha256_text

ALLOWED_DECISIONS = {"APPROVE_TEST", "REJECT", "CONTINUE_WATCHING"}
REQUIRED_ACKNOWLEDGEMENTS = {
    "observational_not_causal",
    "publication_requires_new_authorization",
    "evidence_scope_reviewed",
}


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


def validate_decision(graph: dict, request: dict, graph_sha256: str) -> tuple[dict, dict | None]:
    queue = graph.get("decision_queue")
    if not isinstance(queue, list) or len(queue) != 1 or not isinstance(queue[0], dict):
        raise ValueError("graph must contain exactly one decision queue item")
    queue_item = queue[0]
    action = require_text(request.get("decision"), "decision", maximum=32)
    if action not in ALLOWED_DECISIONS:
        raise ValueError("unsupported decision")
    reviewer = require_text(request.get("reviewer_alias"), "reviewer_alias", minimum=3, maximum=64)
    rationale = require_text(request.get("rationale"), "rationale", minimum=8, maximum=1000)
    decided_at = require_time(request.get("decided_at"), "decided_at")
    candidate = queue_item.get("candidate")
    candidate_id = request.get("candidate_id")
    if candidate is not None:
        if candidate_id != candidate.get("id"):
            raise ValueError("candidate_id does not match the graph")
    elif candidate_id not in {None, ""}:
        raise ValueError("graph has no experiment candidate")
    evidence_ids = request.get("evidence_ids")
    if not isinstance(evidence_ids, list) or not evidence_ids or len(set(evidence_ids)) != len(evidence_ids):
        raise ValueError("evidence_ids must be a non-empty unique list")
    available = {item.get("id") for item in graph.get("evidence", [])}
    if not set(evidence_ids) <= available:
        raise ValueError("decision references unknown evidence")
    if set(evidence_ids) != set(queue_item.get("evidence_ids", [])):
        raise ValueError("decision must bind the full queued evidence set")

    receipt = {
        "schema_version": 1,
        "status": "COMPLETED",
        "decision": action,
        "decided_at": decided_at,
        "reviewer_alias": reviewer,
        "rationale": rationale,
        "graph_sha256": graph_sha256,
        "candidate_id": candidate_id,
        "evidence_ids": sorted(evidence_ids),
        "evidence_set_sha256": sha256_text("\n".join(sorted(evidence_ids))),
        "platform_write_operations": 0,
        "publication_authorized": False,
    }
    experiment_card = None
    if action == "APPROVE_TEST":
        if queue_item.get("decision") != "TEST" or not candidate:
            raise ValueError("APPROVE_TEST requires a TEST-ready graph candidate")
        experiment = request.get("experiment")
        if not isinstance(experiment, dict):
            raise ValueError("experiment object is required for APPROVE_TEST")
        title = require_text(experiment.get("title"), "experiment.title", minimum=8, maximum=200)
        hypothesis = require_text(experiment.get("hypothesis"), "experiment.hypothesis", minimum=12, maximum=1000)
        content_format = require_text(experiment.get("content_format"), "experiment.content_format", maximum=100)
        target_audience = require_text(experiment.get("target_audience"), "experiment.target_audience", minimum=4, maximum=300)
        success_metric = require_text(experiment.get("success_metric"), "experiment.success_metric", minimum=8, maximum=500)
        baseline = require_text(experiment.get("baseline"), "experiment.baseline", minimum=4, maximum=500)
        falsification_condition = require_text(experiment.get("falsification_condition"), "experiment.falsification_condition", minimum=8, maximum=500)
        hours = experiment.get("observation_window_hours")
        if not isinstance(hours, int) or not 1 <= hours <= 168:
            raise ValueError("experiment.observation_window_hours must be an integer from 1 to 168")
        stop_conditions = experiment.get("stop_conditions")
        if not isinstance(stop_conditions, list) or not 1 <= len(stop_conditions) <= 10:
            raise ValueError("experiment.stop_conditions must contain 1..10 items")
        stop_conditions = [require_text(item, "experiment.stop_conditions[]", minimum=4, maximum=300) for item in stop_conditions]
        acknowledgements = experiment.get("risk_acknowledgements")
        if not isinstance(acknowledgements, list) or set(acknowledgements) != REQUIRED_ACKNOWLEDGEMENTS:
            raise ValueError("experiment.risk_acknowledgements must contain the complete required set")
        normalized_experiment = {
            "title": title,
            "hypothesis": hypothesis,
            "content_format": content_format,
            "target_audience": target_audience,
            "success_metric": success_metric,
            "baseline": baseline,
            "falsification_condition": falsification_condition,
            "observation_window_hours": hours,
            "stop_conditions": stop_conditions,
            "risk_acknowledgements": sorted(acknowledgements),
        }
        canonical = canonical_json({"candidate_id": candidate_id, "graph_sha256": graph_sha256, "experiment": normalized_experiment})
        experiment_card = {
            "schema_version": 1,
            "experiment_id": "exp-" + hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:16],
            "status": "HUMAN_APPROVED_LOCAL_DRAFT",
            "candidate_id": candidate_id,
            "graph_sha256": graph_sha256,
            "evidence_ids": sorted(evidence_ids),
            "title": title,
            "hypothesis": hypothesis,
            "content_format": content_format,
            "target_audience": target_audience,
            "success_metric": success_metric,
            "baseline": baseline,
            "falsification_condition": falsification_condition,
            "observation_window_hours": hours,
            "stop_conditions": stop_conditions,
            "risk_acknowledgements": sorted(acknowledgements),
            "evidence_mode": graph.get("evidence_mode"),
            "reviewer_alias": reviewer,
            "decided_at": decided_at,
            "platform_write_operations": 0,
            "publication_authorized": False,
        }
    return receipt, experiment_card


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--graph", type=Path, required=True)
    parser.add_argument("--decision", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    graph_path, request_path, output_dir = args.graph.resolve(), args.decision.resolve(), args.output_dir.resolve()
    if output_dir.exists() and any(output_dir.iterdir()):
        raise ValueError("output directory must be new or empty")
    graph = load_object(graph_path)
    receipt, card = validate_decision(graph, load_object(request_path), sha256_file(graph_path))
    if card:
        card_path = output_dir / "experiment-card.json"
        atomic_write_json(card_path, card)
        receipt["experiment_card_sha256"] = sha256_file(card_path)
    atomic_write_json(output_dir / "decision-receipt.json", receipt)
    print(f"DECISION_RECORDED {output_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
