# Human decision contract

## Decision input

Use one JSON object with:

- `decision`: `APPROVE_TEST`, `REJECT`, or `CONTINUE_WATCHING`;
- `candidate_id`: the exact current graph candidate ID, or null when no candidate exists;
- `reviewer_alias`: a non-sensitive operator alias;
- `rationale`: why the evidence supports or does not support the decision;
- `decided_at`: an ISO-8601 timestamp with timezone;
- `evidence_ids`: the complete evidence set from the single decision queue item.

For `APPROVE_TEST`, also require `experiment` with `title`, `hypothesis`, `content_format`, `target_audience`, `success_metric`, `baseline`, `falsification_condition`, `observation_window_hours` from 1 to 168, one to ten `stop_conditions`, and the complete `risk_acknowledgements` set: `evidence_scope_reviewed`, `observational_not_causal`, and `publication_requires_new_authorization`.

## Outputs

`decision-receipt.json` binds the graph SHA-256, candidate ID, full evidence set hash, reviewer alias, rationale, decision, and time. `experiment-card.json` is emitted only for an approved TEST-ready graph.

Both files must say:

- `platform_write_operations: 0`
- `publication_authorized: false`

The graph hash and experiment ID use canonical JSON so the browser preview and Skill CLI can reproduce the same identifiers. Operational use must still reproduce the result with `record_human_decision.py`; a browser-only receipt is not the authoritative Skill receipt.
