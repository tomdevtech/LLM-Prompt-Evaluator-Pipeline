# 0006: The judge mainly answers yes/no questions

Status: accepted
Date: 2026-12-29

## Context
Our first tests and the first full run with 120 answers showed the limits of the judge:

- With the long shop rules in the prompt, it overlooked answers in the wrong language.
- It gave wrong answers a 10 when it did not know what was expected.
- Even with the expectations, some marks were wrong.

## Decision
- The judge gets one yes/no question per call. The questions come from the rubric and from the expectations of the test case.
- The language check only sees the message and the answer, not the shop rules.
- The mark from 1 to 10 stays available, but only as extra information.
- The judge prompts are versioned text files in `src/prompts/judge/`.

## Alternatives
- One mark for everything: does not show what went wrong.
- All questions in one call: faster, but not tested yet.

## Consequences
- \+ Every failure shows which criterion was missed and why.
- \- Many calls per answer, so a full run takes long.
- \- Open: the question "addresses_request" is judged too strictly. The judge still has to be calibrated with our own labels.
