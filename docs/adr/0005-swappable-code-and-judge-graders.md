# 0005: Swappable code and judge graders

Status: accepted, extended by [0008](0008-separate-platform-and-engine.md) and [0009](0009-human-labels-and-metrics.md)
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
- \- A new code grader had to be added to a list as well. Since 0008, the program finds it by itself.
