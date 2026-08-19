from __future__ import annotations

import copy
import json
import os
import tempfile
from pathlib import Path

from _common import atomic_write_text, redact, reject_political, sha256_file, sha256_json, sha256_text
from build_echo_graph import build_graph
from normalize_cli_export import normalize
from plan_cli_calls import build_plan
from record_human_decision import validate_decision
from record_experiment_outcome import validate_outcome

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = json.loads((ROOT / "assets" / "synthetic-sample.json").read_text(encoding="utf-8"))
PASSED: list[str] = []


def check(name: str, condition: bool) -> None:
    if not condition:
        raise AssertionError(name)
    PASSED.append(name)


def rejected(name: str, function, *args) -> None:
    try:
        function(*args)
    except (ValueError, KeyError, TypeError):
        PASSED.append(name)
        return
    raise AssertionError(name)


def signal(graph: dict) -> dict:
    return next(node for node in graph["nodes"] if node["type"] == "signal")


def make_plan() -> dict:
    return {
        "generated_at": "2026-08-18T00:00:00+08:00",
        "execute_not_after": "2026-08-19T00:00:00+08:00",
        "request_ceiling": 20,
        "credit_ceiling": 200,
        "count": 20,
        "watches": [{"label": "AI客服运营", "query": "AI客服 运营"}],
        "own_post_ids": [123456789],
        "include_growth_metrics": True,
        "windows": copy.deepcopy(SAMPLE["windows"]),
    }


def run_graph_tests() -> None:
    graph = build_graph(copy.deepcopy(SAMPLE))
    check("happy_forming_signal", signal(graph)["status"] == "FORMING_SIGNAL")
    check("happy_test_decision", graph["decision_queue"][0]["decision"] == "TEST")
    candidate = graph["decision_queue"][0]["candidate"]
    check("single_candidate_is_draft", candidate["status"] == "DRAFT_REQUIRES_HUMAN_INPUT" and candidate["type"] == "experiment_candidate")
    check("evidence_nodes_and_edges", len([node for node in graph["nodes"] if node["type"] == "evidence"]) == len(SAMPLE["evidence"]) and any(edge["type"] == "SUPPORTS" for edge in graph["edges"]))
    required = {"evidence_ids", "window_ids", "created_by", "limitations"}
    check("derived_node_contract", all(required <= set(node) for node in graph["nodes"] if node["type"] in {"signal", "need_cluster", "narrative_gap", "metric_observation"}))

    first = copy.deepcopy(SAMPLE)
    first["windows"] = first["windows"][:1]
    first["evidence"] = [item for item in first["evidence"] if item["window_id"] == "w1"]
    check("first_window_watch_only", signal(build_graph(first))["status"] == "WATCH_ONLY")

    overlap = copy.deepcopy(SAMPLE)
    overlap["windows"][1]["start_at"] = "2026-08-17T11:00:00+08:00"
    rejected("overlap_rejected", build_graph, overlap)
    unequal = copy.deepcopy(SAMPLE)
    unequal["windows"][1]["end_at"] = "2026-08-18T00:00:00+08:00"
    rejected("unequal_windows_rejected", build_graph, unequal)
    duplicate_window = copy.deepcopy(SAMPLE)
    duplicate_window["windows"][1]["id"] = "w1"
    rejected("duplicate_window_rejected", build_graph, duplicate_window)
    empty = copy.deepcopy(SAMPLE)
    empty["evidence"] = []
    rejected("empty_evidence_rejected", build_graph, empty)

    same_author = copy.deepcopy(SAMPLE)
    for item in same_author["evidence"]:
        if item["kind"] in {"status", "repost"}:
            item["author_alias"] = "author-one"
    check("single_author_not_forming", signal(build_graph(same_author))["status"] == "WATCH_ONLY")
    copied_text = copy.deepcopy(SAMPLE)
    later = [item for item in copied_text["evidence"] if item["window_id"] == "w2" and item["kind"] in {"status", "repost"}]
    for item in later:
        item["text"] = "大家复制同一条内容"
        item["text_sha256"] = sha256_text(item["text"])
    check("copied_text_not_forming", signal(build_graph(copied_text))["status"] == "WATCH_ONLY")

    bad_hash = copy.deepcopy(SAMPLE)
    bad_hash["evidence"][0]["text_sha256"] = "0" * 64
    rejected("text_hash_mismatch_rejected", build_graph, bad_hash)
    outside = copy.deepcopy(SAMPLE)
    outside["evidence"][0]["created_at"] = "2026-08-16T10:00:00+08:00"
    rejected("outside_window_rejected", build_graph, outside)

    no_claim = copy.deepcopy(SAMPLE)
    no_claim["claims"] = []
    check("no_claim_no_gap", not any(node["type"] == "narrative_gap" for node in build_graph(no_claim)["nodes"]))
    own_only = copy.deepcopy(SAMPLE)
    for item in own_only["evidence"]:
        if item["kind"] in {"status", "repost"}:
            item["text"] = "主题讨论-" + item["source_id"]
            item["text_sha256"] = sha256_text(item["text"])
        if item["kind"] in {"own_comment", "public_comment"}:
            item["kind"] = "own_comment"
            item["author_alias"] = "current-account"
    own_graph = build_graph(own_only)
    check("own_comments_not_corroborated", own_graph["decision_queue"][0]["decision"] == "CONTINUE_WATCHING")

    negated = copy.deepcopy(SAMPLE)
    for item in negated["evidence"]:
        if item["kind"] in {"status", "repost"}:
            item["text"] = "主题讨论-" + item["source_id"]
            item["text_sha256"] = sha256_text(item["text"])
        if item["kind"] in {"own_comment", "public_comment"}:
            item["text"] = "这个功能没啥问题，也没有任何新增功能诉求"
            item["text_sha256"] = sha256_text(item["text"])
    neg_graph = build_graph(negated)
    check("negated_demand_not_promoted", not any(node["type"] == "need_cluster" for node in neg_graph["nodes"]))


def decision_request(graph: dict, action: str = "APPROVE_TEST") -> dict:
    candidate = graph["decision_queue"][0].get("candidate")
    request = {
        "decision": action,
        "candidate_id": candidate["id"] if candidate else None,
        "reviewer_alias": "operator-demo",
        "rationale": "跨来源证据足够支持一次有限内容实验。",
        "decided_at": "2026-08-19T01:00:00+08:00",
        "evidence_ids": graph["decision_queue"][0]["evidence_ids"],
    }
    if action == "APPROVE_TEST":
        request["experiment"] = {
            "title": candidate["label"],
            "hypothesis": "补充案例、对比和适用边界会带来更多有效场景追问。",
            "content_format": "图文清单",
            "target_audience": "评估 AI 客服的小团队负责人",
            "success_metric": "24 小时内至少 3 条与适用场景或证据相关的有效评论。",
            "baseline": "上一条同主题内容的有效场景评论为 0。",
            "falsification_condition": "观察窗内没有出现任何与场景、证据或步骤相关的有效评论。",
            "observation_window_hours": 24,
            "stop_conditions": ["证据无法核查", "出现隐私风险", "观察窗内没有有效追问"],
            "risk_acknowledgements": [
                "evidence_scope_reviewed",
                "observational_not_causal",
                "publication_requires_new_authorization",
            ],
        }
    return request


def run_decision_tests() -> None:
    graph = build_graph(copy.deepcopy(SAMPLE))
    graph_hash = sha256_json(graph)
    receipt, card = validate_decision(graph, decision_request(graph), graph_hash)
    check("approval_receipt_bound", receipt["decision"] == "APPROVE_TEST" and receipt["graph_sha256"] == graph_hash)
    check("approval_card_is_local_only", card is not None and card["status"] == "HUMAN_APPROVED_LOCAL_DRAFT" and not card["publication_authorized"] and card["platform_write_operations"] == 0)
    check("approval_requires_audience_and_falsification", bool(card and card["target_audience"] and card["falsification_condition"]))
    missing_ack = decision_request(graph)
    missing_ack["experiment"]["risk_acknowledgements"] = ["evidence_scope_reviewed"]
    rejected("incomplete_risk_acknowledgements_rejected", validate_decision, graph, missing_ack, graph_hash)
    wrong_candidate = decision_request(graph)
    wrong_candidate["candidate_id"] = "candidate-forged"
    rejected("forged_candidate_rejected", validate_decision, graph, wrong_candidate, "f" * 64)
    partial_evidence = decision_request(graph)
    partial_evidence["evidence_ids"] = partial_evidence["evidence_ids"][:-1]
    rejected("partial_evidence_decision_rejected", validate_decision, graph, partial_evidence, "f" * 64)
    first = copy.deepcopy(SAMPLE)
    first["windows"] = first["windows"][:1]
    first["evidence"] = [item for item in first["evidence"] if item["window_id"] == "w1"]
    watch_graph = build_graph(first)
    forced = decision_request(watch_graph, "CONTINUE_WATCHING")
    forced["decision"] = "APPROVE_TEST"
    forced["experiment"] = decision_request(graph)["experiment"]
    rejected("watch_only_cannot_approve", validate_decision, watch_graph, forced, "f" * 64)


def outcome_request(card: dict) -> dict:
    return {
        "experiment_id": card["experiment_id"],
        "result": "SUPPORTED",
        "next_decision": "CONTINUE",
        "reviewer_alias": "operator-demo",
        "rationale": "观察窗内有效场景评论超过合成基线，但不声明因果增长。",
        "reviewed_at": "2026-08-20T02:30:00+08:00",
        "measurement": {
            "metric_name": "有效场景评论数",
            "baseline_value": 0,
            "observed_value": 4,
            "unit": "条",
            "started_at": "2026-08-19T02:00:00+08:00",
            "ended_at": "2026-08-20T02:00:00+08:00",
        },
        "evidence": [{
            "id": "outcome-ev-1",
            "kind": "own_comment_summary",
            "receipt_id": "synthetic-post-comments",
            "source_file_sha256": "5" * 64,
            "observed_at": "2026-08-20T02:00:00+08:00",
            "note": "四条评论直接询问适用场景、证据或试用步骤。",
        }],
    }


def run_outcome_tests() -> None:
    graph = build_graph(copy.deepcopy(SAMPLE))
    _, card = validate_decision(graph, decision_request(graph), sha256_json(graph))
    assert card is not None
    receipt, learning = validate_outcome(card, outcome_request(card), "a" * 64)
    check("outcome_receipt_is_local_and_noncausal", receipt["status"] == "HUMAN_REVIEWED_LOCAL_RESULT" and receipt["platform_write_operations"] == 0 and not receipt["causal_claim_authorized"])
    check("learning_card_closes_loop", learning["status"] == "LOCAL_LEARNING_CARD" and learning["next_decision"] == "CONTINUE")
    forged = outcome_request(card)
    forged["experiment_id"] = "exp-forged"
    rejected("forged_outcome_experiment_rejected", validate_outcome, card, forged, "a" * 64)
    no_evidence = outcome_request(card)
    no_evidence["evidence"] = []
    rejected("outcome_without_evidence_rejected", validate_outcome, card, no_evidence, "a" * 64)
    bad_window = outcome_request(card)
    bad_window["measurement"]["ended_at"] = bad_window["measurement"]["started_at"]
    rejected("outcome_bad_window_rejected", validate_outcome, card, bad_window, "a" * 64)


def run_safety_tests() -> None:
    rejected("named_political_rejected", reject_political, "Biden AI election monitor")
    text = "微信: alice_123，手机 138-1234-5678，Signal https://signal.me/#p/+12025550123"
    redacted = redact(text)
    check("contacts_redacted", "alice_123" not in redacted and "138-1234-5678" not in redacted and "signal.me" not in redacted)


def run_plan_tests() -> None:
    plan = build_plan(make_plan())
    commands = {item["command"] for item in plan["calls"]}
    expected = {"search statuses/limited", "statuses user_timeline/biz", "comments to_me/biz", "comments show/biz", "statuses repost_timeline/biz", "users statistic/biz", "users behavior_trend", "users receive_like_count"}
    check("integrated_plan_routes", expected <= commands)
    check("plan_get_only_zero_writes", all(item["method"] == "GET" for item in plan["calls"]) and plan["platform_write_operations"] == 0)
    overlap = make_plan()
    overlap["windows"][1]["start_at"] = "2026-08-17T11:00:00+08:00"
    rejected("planner_overlap_rejected", build_plan, overlap)
    budget = make_plan()
    budget["request_ceiling"] = 1
    rejected("planner_budget_rejected", build_plan, budget)
    political = make_plan()
    political["watches"][0]["query"] = "Trump election AI"
    rejected("planner_political_rejected", build_plan, political)


def write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")


def receipt(receipt_id: str, response_hash: str) -> dict:
    return {"status": "COMPLETED", "receipt_id": receipt_id, "requested_at": "2026-08-17T00:01:00+08:00", "completed_at": "2026-08-17T00:02:00+08:00", "request_sha256": "a" * 64, "response_sha256": response_hash}


def run_normalizer_tests() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        status_path = base / "status.json"
        metric_path = base / "metric.json"
        write_json(status_path, {"statuses": [{"id": 101, "text": "希望有证据 微信: alice_123", "created_at": "2026-08-17T06:00:00+08:00", "user": {"id": 8}}]})
        write_json(metric_path, {"data": [{"date": "2026-08-17", "followers": 12, "likes": 5}]})
        inputs = [
            {"path": "status.json", "command": "search statuses/limited", "method": "GET", "window_id": "w1", "start_at": "2026-08-17T00:00:00+08:00", "end_at": "2026-08-17T12:00:00+08:00", "receipt": receipt("r-status", sha256_file(status_path))},
            {"path": "metric.json", "command": "users statistic/biz", "method": "GET", "window_id": "w1", "start_at": "2026-08-17T00:00:00+08:00", "end_at": "2026-08-17T12:00:00+08:00", "receipt": receipt("r-metric", sha256_file(metric_path))},
        ]
        manifest = {"author_salt": "test-salt-unique-8472", "subject": "AI客服运营", "keywords": ["AI客服"], "claims": ["更快验证需求"], "inputs": inputs}
        normalized = normalize(manifest, base)
        check("normalizer_coalesces_window", len(normalized["windows"]) == 1 and len(normalized["windows"][0]["receipt_ids"]) == 2)
        check("normalizer_redacts_and_hashes", "alice_123" not in normalized["evidence"][0]["text"] and normalized["evidence"][0]["source_file_sha256"] == sha256_file(status_path))
        metrics = [item for item in normalized["evidence"] if item["kind"] == "metric"]
        check("normalizer_metric_rows", len(metrics) == 2 and {item["metric_value"] for item in metrics} == {5, 12})
        wrong = copy.deepcopy(manifest)
        wrong["inputs"][0]["receipt"]["response_sha256"] = "0" * 64
        rejected("normalizer_wrong_hash_rejected", normalize, wrong, base)
        duplicate = copy.deepcopy(manifest)
        duplicate["inputs"][1]["receipt"]["receipt_id"] = "r-status"
        rejected("normalizer_duplicate_receipt_rejected", normalize, duplicate, base)


def run_output_tests() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        victim = base / "victim.txt"
        linked = base / "linked.txt"
        victim.write_text("keep", encoding="utf-8")
        os.link(victim, linked)
        rejected("hardlink_output_rejected", atomic_write_text, linked, "overwrite")
        check("hardlink_victim_unchanged", victim.read_text(encoding="utf-8") == "keep")


def main() -> int:
    run_graph_tests()
    run_decision_tests()
    run_outcome_tests()
    run_safety_tests()
    run_plan_tests()
    run_normalizer_tests()
    run_output_tests()
    print(json.dumps({"status": "PASS", "tests": len(PASSED), "names": PASSED}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
