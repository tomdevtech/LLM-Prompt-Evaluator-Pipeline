# 0005: Swappable code and judge graders

Status: accepted
Date: 2026-12-29

## Context
Code is fast and always gives the same result, but only sees patterns. A judge understands meaning, but is slow and can be wrong. We want to try out different graders easily.

## Decision
We use both. Code checks what can be counted or searched, the judge checks what must be understood.

All Python graders share the same base class. `src/configs/support_graders.yaml` switches them on and off for both variants.

## Alternatives
- Only code: cannot check language, tone or correct use of the shop rules.
- Only a judge: slower and less reliable for things like prices and length.

## Consequences
- \+ A grader can be switched off without changing code.
- \- A new Python grader must also be added to `grader_factory.py`, and to `promptfoo_grading.py` for promptfoo.
