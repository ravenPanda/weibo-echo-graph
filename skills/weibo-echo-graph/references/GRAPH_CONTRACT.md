# Graph contract

The graph must have `schema_version >= 3`, `evidence_mode`, `nodes`, `edges`, `evidence`, `limits`, and exactly one `decision_queue` item.

Every derived node includes:

- `id`, `type`, `label`, `status`;
- `evidence_ids` pointing to source records;
- `window_ids`;
- `confidence` as `LOW`, `MEDIUM`, or `HIGH`;
- `limitations`;
- `created_by` naming the deterministic rule or human review.

Edges use only: `OBSERVED_IN`, `EMERGES_FROM`, `SUPPORTS`, `CONTRADICTS`, `REVEALS_NEED`, `REVEALS_GAP`, `TARGETED_BY`, `TESTED_BY`, `PRODUCED`, `CHANGED_WITH`, `RESULTED_IN`.

Never replace evidence IDs with prose-only summaries.

Every source record is also represented as an `evidence` node. `OBSERVED_IN` connects evidence to its exact window; `EMERGES_FROM`, `SUPPORTS`, or `CHANGED_WITH` connects each derived conclusion back to evidence nodes. Live evidence additionally carries a completed receipt ID, request SHA-256, and source-file SHA-256.

When every experiment gate passes, the queue may contain one `candidate` object. It must:

- use type `experiment_candidate` and status `DRAFT_REQUIRES_HUMAN_INPUT`;
- bind the exact full queued `evidence_ids` set;
- state focus labels and a suggested content angle;
- leave hypothesis, baseline, success metric, final observation window, and publication authority to the human decision contract;
- never be represented as approved, published, or causally validated.
