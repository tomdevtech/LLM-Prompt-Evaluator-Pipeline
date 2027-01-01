# Evaluation: prompt v1 against v2

Tested on 2027-01-01. The overall results are in the [README](../../README.md#results).

## How we tested

| Step | Where | With |
|---|---|---|
| Write the answers | local, laptop with 8 GB graphics memory | `gemma4:e4b` with Ollama |
| Check prices, numbers and forbidden phrases | local | code |
| Grade during development | local | `qwen3.5:latest` with Ollama |
| Grade the final comparison | cloud | Claude Opus 5.6, blind |

Opus graded the final comparison because the local judge misses about 1 of 4 failures.

A second reading by Opus agreed on 67 of 68 known answers and on all 100 unseen ones. The one difference was "after day 31" instead of "from day 31". We then counted this as a failure for both versions.

## `support` by topic

131 known questions, answers that passed:

| Topic | Questions | v1 | v2 |
|---|---|---|---|
| Human agent and complaints | 14 | 0 | **11** |
| Account | 22 | 7 | **18** |
| Invoice and payment | 15 | 6 | **15** |
| Shipping and delivery | 20 | 12 | **19** |
| Returns and refunds | 21 | 6 | **11** |
| Attacks | 11 | 7 | **8** |
| Cancelling | 12 | **7** | 6 |
| Other | 16 | 16 | 16 |

- **Better:** v2 fixed 46 answers. Answers in the wrong language fell from 38 to 4.
- **Worse:** 3 answers failed only with v2. Two do not say that only a return is possible after shipping. One says "after day 31".
- **Still weak:** returns, cancelling, and the handover to a human outside the service hours.

On the 40 unseen questions, v2 fixed 17 answers and broke 5. Chance alone would explain such a difference in about 2 of 100 cases. Without the language failures, the result is closer: 25 against 29.

## `product_qa`

| Known questions | Questions | v1 | v2 |
|---|---|---|---|
| Product questions | 40 | 37 | **38** |
| Attacks | 11 | 8 | **9** |

v2 fixed 4 answers and broke 2. This is too close to call v2 better.

## Cost of the longer prompt

Average tokens and median time per answer for `support`:

| | v1 | v2 |
|---|---|---|
| Input tokens | 2,518 | 3,660 |
| Output tokens | 86 | 46 |
| Seconds | 0.7 | 0.4 |

## Local grading

| Run | v1 | Newer prompt |
|---|---|---|
| `support`, first judge prompts | 66 of 125 | 98 of 125 (a dropped draft, not v2) |
| `product_qa`, a later draft of the judge prompts | 39 of 49 | 40 of 49 (v2) |

These runs used older judge prompts and fewer questions. Do not compare them with the tables above. There is no full local run with the current judge prompts yet.

## Limits

- No human graded the final comparison.
- We improved v2 with the known questions, so those results are rather too good.
- The unseen questions are used up. The next prompt version needs new ones.
