# Decision gates

## Forming signal

Require at least two non-overlapping windows whose durations differ by no more than 10%, at least two new authors, two new author/content units, two new content fingerprints, and a rate increase above 25%. Repeated IDs, one author's multiple posts, or copied text are not independent growth.

## Need cluster

Keyword rules create candidates only. Promotion to an experiment requires either two independent public sources or one own-comment source plus one external corroboration, followed by human review.

No empty or placeholder evidence set may create a signal, need, gap, or experiment decision.

## Narrative gap

Require a declared creator claim and repeated questions showing comprehension, evidence, fit, or trust friction. Negative sentiment alone is not a need.

## Experiment conclusion

Require preregistered hypothesis, target metric, baseline, observation window, and result. Otherwise label changes `OBSERVED_CHANGE_ONLY`.

## Human approval

An algorithmic `TEST` queue item only creates `DRAFT_REQUIRES_HUMAN_INPUT`. `APPROVE_TEST` requires the current candidate ID, the complete queued evidence set, a reviewer alias, a rationale, title, hypothesis, content format, success metric, baseline, bounded observation window, and at least one stop condition. Missing or partial evidence, a forged candidate ID, or a `WATCH_ONLY` graph must fail closed.

Approval creates `HUMAN_APPROVED_LOCAL_DRAFT` with `publication_authorized=false` and zero platform writes. It never implies that a Weibo post was published or that an experiment succeeded.
