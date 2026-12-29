# 0005: Swappable code and judge graders

Status: accepted
Date: 2026-12-29

## Context
Code is fast and always gives the same result, but only sees patterns. A judge understands meaning, but is slow and can be wrong. We want to try out different graders easily.

## Decision
We use both. Code checks what can be counted or searched, the judge checks what must be understood.

All Python graders share the same base class. The section `grading` in the use case file, e.g. `src/configs/support.yaml`, switches them on and off.

## Alternatives
- Only code: cannot check language, tone or correct use of the shop rules.
- Only a judge: slower and less reliable for things like prices and length.

## Consequences
- \+ A grader can be switched off without changing code.
- \- A new code grader must also be added to the list `CODE_GRADERS` in `src/prompt_eval/grading/code_graders.py`.
