from __future__ import annotations

import argparse
import hashlib
import re
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any

from _common import atomic_write_json, atomic_write_text, load_object, reject_political, require_sha256, sha256_file, sha256_text

NEEDS = {
    "friction": re.compile(r"(?:问题|麻烦|太慢|不好用|失败|卡住|难用)"),
    "request": re.compile(r"(?:希望|能不能|有没有|需要|想要|支持|求一个)"),
    "workaround": re.compile(r"(?:只能|我现在用|替代|绕过|手动|先用)"),
    "evidence": re.compile(r"(?:证据|数据|案例|对比|实测|靠谱吗|真的)"),
}
GAPS = {
    "comprehension": re.compile(r"(?:什么意思|没看懂|怎么用|具体怎么|步骤呢)"),
    "proof": re.compile(r"(?:证据|数据|案例|实测|凭什么|靠谱吗|真的)"),
    "fit": re.compile(r"(?:适合谁|适用|我的情况|什么场景|门槛)"),
    "trust": re.compile(r"(?:安全吗|隐私|收费|版权|可信|风险)"),
}
NEGATION = re.compile(r"(?:没有|没啥|无需|不需要|不想要|不是问题|无问题).{0,10}(?:问题|需要|诉求|功能)")
ALLOWED_KINDS = {"status", "own_status", "own_comment", "public_comment", "repost", "attitude", "metric"}


def parse_time(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def validate_windows(windows: Any) -> tuple[list[dict], dict[str, dict]]:
    if not isinstance(windows, list) or not windows:
        raise ValueError("at least one observation window is required")
    ordered = sorted(windows, key=lambda item: parse_time(item["start_at"]))
    lookup, durations = {}, []
    previous_end = None
    for window in ordered:
        wid = str(window["id"])
        if wid in lookup:
            raise ValueError("window ids must be unique")
        start, end = parse_time(window["start_at"]), parse_time(window["end_at"])
        if end <= start:
            raise ValueError("window end must be after start")
        if previous_end is not None and start < previous_end:
            raise ValueError("observation windows must not overlap")
        previous_end = end
        durations.append((end - start).total_seconds())
        lookup[wid] = {**window, "start": start, "end": end}
    if len(durations) >= 2 and max(durations) / min(durations) > 1.10:
        raise ValueError("observation windows must be comparable within 10 percent duration")
    return ordered, lookup


def validate_evidence(data: dict, windows: dict[str, dict]) -> list[dict]:
    evidence = data.get("evidence")
    if not isinstance(evidence, list) or not evidence:
        raise ValueError("evidence is required; window-local placeholder records are not accepted")
    ids = set()
    validated = []
    for item in evidence:
        required = {"id", "source_id", "kind", "window_id", "author_alias", "created_at", "receipt_id", "source_file_sha256"}
        missing = required - set(item)
        if missing:
            raise ValueError(f"evidence missing fields: {sorted(missing)}")
        if item["id"] in ids:
            raise ValueError("evidence ids must be unique")
        ids.add(item["id"])
        if item["kind"] not in ALLOWED_KINDS:
            raise ValueError(f"unsupported evidence kind: {item['kind']}")
        wid = str(item["window_id"])
        if wid not in windows:
            raise ValueError("evidence references unknown window")
        created = parse_time(str(item["created_at"]))
        if not windows[wid]["start"] <= created <= windows[wid]["end"]:
            raise ValueError("evidence timestamp falls outside its observation window")
        require_sha256(item["source_file_sha256"], "source_file_sha256")
        if data.get("evidence_mode") == "live_cli":
            require_sha256(item.get("request_sha256"), "request_sha256")
        text = str(item.get("text", ""))
        if item["kind"] != "metric" and not text:
            raise ValueError("text evidence cannot be empty")
        text_hash = require_sha256(item.get("text_sha256") or sha256_text(text), "text_sha256")
        if text_hash != sha256_text(text):
            raise ValueError("text_sha256 does not match evidence text")
        validated.append({**item, "window_id": wid, "text_sha256": text_hash})
    return validated


def evidence_node(item: dict) -> dict:
    label = item.get("metric_name") if item["kind"] == "metric" else str(item.get("text", ""))[:48]
    return {"id": item["id"], "type": "evidence", "label": label or item["kind"], "status": "OBSERVED", "confidence": "HIGH", "evidence_ids": [item["id"]], "window_ids": [item["window_id"]], "created_by": "validated_evidence_import", "limitations": ["Public observation; does not establish causality."], "receipt_id": item["receipt_id"], "source_file_sha256": item["source_file_sha256"]}


def build_graph(data: dict) -> dict:
    subject = str(data.get("subject", ""))
    keywords = [str(value) for value in data.get("keywords", [])]
    reject_political(subject + " " + " ".join(keywords))
    ordered, window_lookup = validate_windows(data.get("windows"))
    evidence = validate_evidence(data, window_lookup)
    nodes = [{"id": "watch-1", "type": "watch", "label": subject, "status": "ACTIVE", "confidence": "HIGH", "evidence_ids": [], "window_ids": [str(item["id"]) for item in ordered], "created_by": "user_watch_scope", "limitations": []}]
    edges: list[dict] = []
    by_window: dict[str, list[dict]] = defaultdict(list)
    for item in evidence:
        by_window[item["window_id"]].append(item)
        nodes.append(evidence_node(item))
        edges.append({"from": item["id"], "to": f"window-{item['window_id']}", "type": "OBSERVED_IN"})
    for window in ordered:
        wid = str(window["id"])
        nodes.append({"id": f"window-{wid}", "type": "window", "label": wid, "status": "OBSERVED", "confidence": "HIGH", "evidence_ids": [item["id"] for item in by_window[wid]], "window_ids": [wid], "created_by": "validated_window", "limitations": [], "start_at": window["start_at"], "end_at": window["end_at"]})
        edges.append({"from": "watch-1", "to": f"window-{wid}", "type": "OBSERVED_IN"})

    rates, prior_units, prior_authors, prior_texts, signal_evidence = [], set(), set(), set(), []
    for window in ordered:
        wid = str(window["id"])
        signal_items = [item for item in by_window[wid] if item["kind"] in {"status", "repost"}]
        units = {(item["author_alias"], item["text_sha256"]) for item in signal_items}
        authors = {item["author_alias"] for item in signal_items}
        texts = {item["text_sha256"] for item in signal_items}
        hours = (window_lookup[wid]["end"] - window_lookup[wid]["start"]).total_seconds() / 3600
        rates.append({"window_id": wid, "independent_source_units": len(units), "new_source_units": len(units - prior_units), "new_independent_authors": len(authors - prior_authors), "new_content_fingerprints": len(texts - prior_texts), "rate_per_hour": round(len(units) / hours, 4)})
        prior_units |= units
        prior_authors |= authors
        prior_texts |= texts
        signal_evidence.extend(item["id"] for item in signal_items)
    signal_status, confidence = "WATCH_ONLY", "LOW"
    if len(rates) >= 2:
        previous, current = rates[-2], rates[-1]
        if current["new_source_units"] >= 2 and current["new_independent_authors"] >= 2 and current["new_content_fingerprints"] >= 2 and current["rate_per_hour"] > previous["rate_per_hour"] * 1.25:
            signal_status, confidence = "FORMING_SIGNAL", "MEDIUM"
    signal_id = "signal-" + hashlib.sha256(subject.encode("utf-8")).hexdigest()[:10]
    nodes.append({"id": signal_id, "type": "signal", "label": subject, "status": signal_status, "confidence": confidence, "evidence_ids": signal_evidence, "window_ids": [metric["window_id"] for metric in rates], "created_by": "forming_signal_v2", "window_metrics": rates, "limitations": ["Rule-based early signal; requires human interpretation."]})
    for evidence_id in signal_evidence:
        edges.append({"from": signal_id, "to": evidence_id, "type": "EMERGES_FROM"})

    clusters: dict[str, list[dict]] = defaultdict(list)
    gap_clusters: dict[str, list[dict]] = defaultdict(list)
    for item in evidence:
        text = str(item.get("text", ""))
        if item["kind"] not in {"own_comment", "public_comment", "status", "repost"} or NEGATION.search(text):
            continue
        for label, pattern in NEEDS.items():
            if pattern.search(text):
                clusters[label].append(item)
        if data.get("claims"):
            for label, pattern in GAPS.items():
                if pattern.search(text):
                    gap_clusters[label].append(item)

    def corroborated(items: list[dict]) -> bool:
        authors = {item["author_alias"] for item in items}
        kinds = {item["kind"] for item in items}
        public_authors = {item["author_alias"] for item in items if item["kind"] in {"public_comment", "status", "repost"}}
        return len(authors) >= 2 and (len(public_authors) >= 2 or ("own_comment" in kinds and bool(kinds & {"public_comment", "status", "repost"})))

    for node_type, prefix, values, relation, status in (("need_cluster", "need", clusters, "REVEALS_NEED", "NEED_CANDIDATE"), ("narrative_gap", "gap", gap_clusters, "REVEALS_GAP", "NARRATIVE_GAP_CANDIDATE")):
        for label, items in sorted(values.items()):
            node_id, is_supported = f"{prefix}-{label}", corroborated(items)
            node = {"id": node_id, "type": node_type, "label": label, "status": status, "confidence": "MEDIUM" if is_supported else "LOW", "evidence_ids": [item["id"] for item in items], "window_ids": sorted({item["window_id"] for item in items}), "created_by": f"{node_type}_heuristic_v2", "independent_authors": len({item["author_alias"] for item in items}), "corroborated": is_supported, "limitations": ["Heuristic candidate; human review required."]}
            nodes.append(node)
            edges.append({"from": signal_id, "to": node_id, "type": relation})
            for item in items:
                edges.append({"from": node_id, "to": item["id"], "type": "SUPPORTS"})

    for item in evidence:
        if item["kind"] == "metric":
            node_id = "metric-" + item["id"]
            nodes.append({"id": node_id, "type": "metric_observation", "label": str(item.get("metric_name", "metric")), "status": "OBSERVED_CHANGE_ONLY", "confidence": "MEDIUM", "evidence_ids": [item["id"]], "window_ids": [item["window_id"]], "created_by": "metric_observation_v1", "value": item.get("metric_value"), "limitations": ["Metric observation is not a causal result."]})
            edges.append({"from": node_id, "to": item["id"], "type": "CHANGED_WITH"})

    supported_nodes = [node for node in nodes if node["type"] in {"need_cluster", "narrative_gap"} and node.get("corroborated")]
    supported = bool(supported_nodes)
    can_test = signal_status == "FORMING_SIGNAL" and supported
    decision_evidence = sorted({eid for node in nodes if node["type"] in {"signal", "need_cluster", "narrative_gap"} for eid in node.get("evidence_ids", [])})
    decision: dict[str, Any] = {
        "decision": "TEST" if can_test else "CONTINUE_WATCHING",
        "reason": "A forming signal has corroborated need or narrative-gap evidence." if can_test else "Evidence has not crossed every experiment gate.",
        "human_review_required": True,
        "evidence_ids": decision_evidence,
    }
    if can_test:
        label_map = {
            "evidence": "案例与对比证据",
            "proof": "案例与对比证据",
            "fit": "适用场景",
            "comprehension": "可执行步骤",
            "trust": "风险与失败边界",
            "request": "明确请求",
            "friction": "采用阻力",
            "workaround": "现有替代方案",
        }
        focus_labels = []
        for node in supported_nodes:
            value = label_map.get(str(node["label"]), str(node["label"]))
            if value not in focus_labels:
                focus_labels.append(value)
        candidate_id = "candidate-" + hashlib.sha256((subject + "\n" + "\n".join(decision_evidence)).encode("utf-8")).hexdigest()[:12]
        angle = f"围绕「{subject}」，优先回答：" + "、".join(focus_labels[:3])
        candidate = {
            "id": candidate_id,
            "type": "experiment_candidate",
            "label": angle,
            "status": "DRAFT_REQUIRES_HUMAN_INPUT",
            "confidence": "MEDIUM",
            "evidence_ids": decision_evidence,
            "window_ids": [metric["window_id"] for metric in rates],
            "created_by": "single_experiment_candidate_v1",
            "limitations": [
                "Suggested angle only; hypothesis, baseline, metric, window, and stop conditions require human input.",
                "Approval creates a local draft and never authorizes a platform write.",
            ],
            "focus_labels": focus_labels[:3],
            "content_format": "图文清单",
            "observation_window_hours_suggestion": 24,
        }
        nodes.append(candidate)
        for source_node in supported_nodes:
            edges.append({"from": source_node["id"], "to": candidate_id, "type": "TARGETED_BY"})
        decision["candidate"] = candidate
    decision_queue = [decision]
    return {"schema_version": 3, "product": "EchoGraph 回声增长图谱", "status": "READY_FOR_HUMAN_REVIEW", "evidence_mode": data.get("evidence_mode", "unknown"), "subject": subject, "nodes": nodes, "edges": edges, "evidence": evidence, "decision_queue": decision_queue, "limits": ["No individual lead scoring or automated outreach.", "No causal claim from observational metric changes.", "No platform write operation was performed."]}


def brief(graph: dict) -> str:
    signal = next(node for node in graph["nodes"] if node["type"] == "signal")
    needs = [node for node in graph["nodes"] if node["type"] == "need_cluster"]
    gaps = [node for node in graph["nodes"] if node["type"] == "narrative_gap"]
    decision = graph["decision_queue"][0]
    candidate = decision.get("candidate")
    candidate_lines = [f"- 候选角度：{candidate['label']}", "- 候选状态：`DRAFT_REQUIRES_HUMAN_INPUT`；尚未登记实验指标。"] if candidate else []
    return "\n".join(["# EchoGraph 决策简报", "", f"- 信号状态：`{signal['status']}`（{signal['confidence']}）", f"- 需求候选：{len(needs)}", f"- 叙事缺口候选：{len(gaps)}", f"- 下一步：`{decision['decision']}` — {decision['reason']}", *candidate_lines, "", "## 证据边界", "", f"- 已连接证据节点：{len(graph['evidence'])}", "- 所有规则结果均需人工复核。", "- 未执行发布、评论、回复、转发、点赞或关注。", "- 趋势门依赖非重叠、等跨度窗口与新增独立作者。", ""])


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    input_path, output_dir = args.input.resolve(), args.output_dir.resolve()
    if output_dir.exists() and any(output_dir.iterdir()):
        raise ValueError("output directory must be new or empty")
    graph = build_graph(load_object(input_path))
    graph_path, brief_path = output_dir / "context-graph.json", output_dir / "decision-brief.md"
    atomic_write_json(graph_path, graph)
    atomic_write_text(brief_path, brief(graph))
    atomic_write_json(output_dir / "run-receipt.json", {"status": "COMPLETED", "input_sha256": sha256_file(input_path), "platform_write_operations": 0, "outputs": {"context-graph.json": sha256_file(graph_path), "decision-brief.md": sha256_file(brief_path)}, "limitations": graph["limits"]})
    print(f"GRAPH_READY {output_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
