# Outcome review contract

Use this contract only after a human-approved `experiment-card.json` exists and its observation window has ended or a stop condition has fired.

## Input

Provide one JSON object with:

- the exact `experiment_id`;
- `result`: `SUPPORTED`, `NOT_SUPPORTED`, `INCONCLUSIVE`, or `STOPPED`;
- `next_decision`: `CONTINUE`, `REFRAME`, `RETEST`, or `STOP`;
- a non-sensitive `reviewer_alias`, `rationale`, and timezone-aware `reviewed_at`;
- `measurement` with metric name, numeric baseline/observed values, unit, and timezone-aware start/end;
- one to twenty unique evidence items with `id`, `kind`, `receipt_id`, source-file SHA-256, observed time, and a bounded note;
- for a `live_cli` experiment, each outcome evidence item also needs `request_sha256`.

## Outputs

`experiment-outcome-receipt.json` binds the approved experiment-card byte hash, outcome evidence, measurement, reviewer, result, and next decision. `learning-card.json` is the compact handoff to the next graph cycle.

Both artifacts must say:

- `platform_write_operations: 0`;
- `publication_authorized: false` where applicable;
- `causal_claim_authorized: false` on the outcome receipt.

The result is a human-reviewed observation, not an automatic causal conclusion. The browser showcase may preview the same contract in memory; operational use must reproduce it with `record_experiment_outcome.py`.
