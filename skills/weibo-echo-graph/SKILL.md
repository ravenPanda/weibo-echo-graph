---
name: weibo-echo-graph
description: Build an evidence-bounded relationship graph from public Weibo CLI search, post, comment, repost, and creator-metric snapshots. Use when a creator or small team needs to detect forming signals across time windows, turn comment patterns into anonymous need clusters, diagnose narrative gaps, plan a bounded content experiment, or review whether to continue, reframe, test, or stop. Do not use for political monitoring, personal lead scoring, contact extraction, automated outreach, or autonomous publishing.
---

# EchoGraph 回声增长图谱

Turn fragmented Weibo evidence into one traceable decision graph. Keep every conclusion connected to a CLI receipt, observation window, supporting evidence, contradiction, and unresolved limit.

## Operating boundary

- Use current official Weibo CLI Inventory as the runtime source of truth.
- Run GET operations only unless the user separately authorizes an exact write action.
- Treat one-window results as `WATCH_ONLY`; never call a first snapshot a trend.
- Require non-overlapping windows of comparable duration. Count distinct authors and content fingerprints; multiple IDs or copied text do not establish growth.
- Aggregate public demand into cohorts. Never rank people, extract contact details, join identities, or auto-message.
- Block political monitoring and sensitive personal data.
- Treat metric movement as observation, not causation, unless a preregistered experiment is complete.

Read [CLI routing](references/CLI_ROUTING.md), [graph contract](references/GRAPH_CONTRACT.md), [decision gates](references/DECISION_GATES.md), and [safety](references/SAFETY_AND_PRIVACY.md) before operating on live material.

## Workflow

### 1. Preflight and inventory

Use the official Weibo Skill wrapper to run `Preflight`, then `Inventory`. Stop if authorization or doctor fails. Persist only redacted receipts; never save tokens or browser state.

### 2. Plan bounded windows

Run:

`<PYTHON_3_10_PLUS> <SKILL_ROOT>/scripts/plan_cli_calls.py --config <CONFIG_JSON> --output <PLAN_JSON>`

Require at least two non-overlapping windows whose durations differ by no more than 10% for a forming-signal conclusion. Bind keyword, start/end, expiry, request/credit ceilings, and read-only command names before any paid call.

### 3. Collect with the official CLI

Collect only the calls listed in the approved plan. Typical routes are `search statuses/limited`, `statuses user_timeline/biz`, `comments show/biz`, `comments to_me/biz`, `statuses repost_timeline/biz`, and creator metric GET endpoints.

### 4. Normalize and redact

Convert CLI exports into the normalized evidence contract:

`<PYTHON_3_10_PLUS> <SKILL_ROOT>/scripts/normalize_cli_export.py --manifest <MANIFEST_JSON> --output <NORMALIZED_JSON>`

The normalizer requires a completed per-call receipt, verifies the response-file SHA-256, pseudonymizes public authors, removes common contact-shaped strings, rejects political watch scopes, and records request/source hashes. Review redactions before sharing.

### 5. Build the relationship graph

Run:

`<PYTHON_3_10_PLUS> <SKILL_ROOT>/scripts/build_echo_graph.py --input <NORMALIZED_JSON> --output-dir <NEW_OUTPUT_DIR>`

Expected outputs:

- `context-graph.json`
- `decision-brief.md`
- `run-receipt.json`

The graph emits at most one `experiment_candidate`. Its status is always `DRAFT_REQUIRES_HUMAN_INPUT`; rules never invent a baseline, success metric, or publication authority.

### 6. Record the human decision

Read [human decision contract](references/HUMAN_DECISION_CONTRACT.md). Complete the experiment title, hypothesis, baseline, success metric, observation window, stop conditions, reviewer alias, rationale, and full queued evidence set. Then run:

`<PYTHON_3_10_PLUS> <SKILL_ROOT>/scripts/record_human_decision.py --graph <CONTEXT_GRAPH_JSON> --decision <DECISION_JSON> --output-dir <NEW_OUTPUT_DIR>`

Expected outputs are `decision-receipt.json` and, only for `APPROVE_TEST`, `experiment-card.json`. Both are local artifacts with `publication_authorized=false` and `platform_write_operations=0`.

Approve at most one next experiment. Any publish, reply, repost, like, follow, or delete action requires a new explicit authorization containing the exact target and content.

### 7. Close the learning loop

After the observation window ends, collect only newly authorized read evidence and read [outcome review contract](references/OUTCOME_REVIEW_CONTRACT.md). Bind the human-reviewed result to the exact experiment card:

`<PYTHON_3_10_PLUS> <SKILL_ROOT>/scripts/record_experiment_outcome.py --experiment-card <EXPERIMENT_CARD_JSON> --outcome <OUTCOME_JSON> --output-dir <NEW_OUTPUT_DIR>`

Expected outputs are `experiment-outcome-receipt.json` and `learning-card.json`. A result may be `SUPPORTED`, `NOT_SUPPORTED`, `INCONCLUSIVE`, or `STOPPED`; the next decision may be `CONTINUE`, `REFRAME`, `RETEST`, or `STOP`. These are human-reviewed observations, not automatic causal claims.

## Result semantics

- `WATCH_ONLY`: first or non-comparable window; no trend conclusion.
- `FORMING_SIGNAL`: at least two comparable windows with new independent authors, new content fingerprints, and a rising rate.
- `NEED_CANDIDATE`: heuristic comment cluster requiring human review.
- `NARRATIVE_GAP_CANDIDATE`: repeated comprehension, evidence, fit, or trust gap.
- `TEST`: bounded hypothesis with success metric and observation window.
- `DRAFT_REQUIRES_HUMAN_INPUT`: a suggested angle whose experiment fields are incomplete.
- `HUMAN_APPROVED_LOCAL_DRAFT`: a receipt-bound experiment card; not a platform-write authorization.
- `HUMAN_REVIEWED_LOCAL_RESULT`: a receipt-bound outcome review with post-experiment evidence and no causal authority.
- `LOCAL_LEARNING_CARD`: compact result and next-decision handoff to the next graph cycle.
- `CONTINUE`, `REFRAME`, `STOP`: only after evidence review.
- `BLOCKED`: policy, integrity, missing-receipt, or insufficient-evidence failure.

## Validation

Run:

`<PYTHON_3_10_PLUS> -B <SKILL_ROOT>/scripts/selftest.py`

Passing self-tests establish deterministic behavior on synthetic fixtures only. The included Demo is explicitly `evidence_mode=synthetic`; it does not prove live product effectiveness, platform approval, trend precision, or causal lift.

## License and distribution

This installed Skill is self-contained for notices. Read [license terms](LICENSE.md), [license scope](LICENSE_SCOPE.md), and [third-party notices](THIRD_PARTY_NOTICES.md). Original functional files are available for noncommercial use under PolyForm Noncommercial 1.0.0; references and synthetic fixtures use CC BY-NC-SA 4.0. Official weibo-cli, platform access, user data, and commercial use are excluded.
