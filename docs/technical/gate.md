# Comparison and gate

## When two runs can be compared

Only the prompt may differ. The program refuses (exit code 2) if one of these is different:

- use case, model settings, guard settings or grading settings
- cases of the old run that are missing or were edited
- graders of the old run that are missing or changed between must-pass and quality

Human labels never count, because they belong to single answers.

New cases and new graders are only left out, with a warning. A run with `--limit` can therefore not be checked against a complete baseline.

**Not noticed:** changes inside files that keep their name, e.g. the shop rules, the rubric or a judge prompt. Always create a new version of such a file.

## How verdicts are counted

1. **Repeats:** a grader passes a case if more than half of the repeats passed. Repeats that were not graded do not count.
2. **Cases:** a case passes if none of its must-pass graders failed. A missing verdict does not fail it.
3. **Per grader:** only cases that were graded in both runs count.

The numbers of the command `metrics` are not part of the gate. There, every answer counts on its own, also with repeats.

## Rules

| Rule | The gate fails if |
|---|---|
| `min_pass_rate` | Fewer than this share of all cases pass |
| `max_drop` | The number of passed cases falls by more than this share of all cases |
| `max_drop_per_grader` | A must-pass grader loses more than this share of its cases. One case is always allowed |
| `max_ungraded` | More verdicts than this are missing that the baseline has |
| `critical` | A critical case newly fails. With repeats, every repeat has to pass. `*` is allowed, e.g. `payment_issue_*` |
| `critical_must_pass` | If `true`: any critical case fails, even if it failed before |

"Loses" means the difference: three newly failed and two newly fixed cases are a loss of one.

A pattern in `critical` that matches no case fails the gate as well, because it is probably a typo. A critical case with a missing must-pass verdict fails it too.

## Example

The baseline has 120 cases, 65 passed. With the rules from `config.yaml`:

| Rule | Calculation | Result |
|---|---|---|
| `min_pass_rate: 0.4` | 0.4 × 120 = 48 | At least 48 cases must pass |
| `max_drop: 0.03` | 0.03 × 120 = 3.6 | At most 3 fewer, so at least 62 |
| `max_drop_per_grader: 0.05` | 0.05 × 120 = 6 | A grader with 120 cases may lose 6 |
| | 0.05 × 8 = 0.4 | A grader with 8 cases may lose 1 |

A new version with 93 passed cases still fails if a single critical case newly fails.

The values are starting values. Adjust them once there are a few real runs.

## Baseline

`baseline` saves the verdicts of a run. If there already is a baseline, the run has to pass the gate first. `--force` skips this, e.g. after a change of model, judge or cases, when a comparison is not possible.

Commit the file to make it official. Git keeps the older versions.
