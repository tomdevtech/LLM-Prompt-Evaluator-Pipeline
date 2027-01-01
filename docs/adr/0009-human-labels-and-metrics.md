# 0009: Human labels check the checks, metrics describe runs

Status: accepted
Date: 2027-01-01

## Context
The judge can be wrong, but we do not know how often. And with several prompt versions, one comparison of two runs does not show the progress.

## Decision
- A human is a third kind of grader next to code and judge. One verdict per answer: good enough for a customer or not.
- Human labels are only information. They do not change pass rate, comparison, gate or baseline.
- `agreement` shows false alarms and misses instead of one percentage, because these need different fixes.
- A `Metric` is one number about a whole run. `metrics` shows one run per prompt version and marks runs in which more than the prompt changed.

## Alternatives
- One label per check: more precise, but about six times the work.
- Labels decide about the gate: every new version would need new labels first.

## Consequences
- \+ We can say how far the judge can be trusted, and which question is too strict.
- \- Labels belong to one exact answer, so a new prompt version needs new ones.
- \- With 20 labels, the result is only a rough estimate.
