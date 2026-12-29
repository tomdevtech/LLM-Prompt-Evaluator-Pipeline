# 0004: Separate running and grading

Status: accepted
Date: 2026-12-29

## Context
We want to try different graders on the same answers.

## Decision
Step 3 saves the answers to a file in `results/`. Step 4 only reads that file.

In promptfoo, the provider `echo` repeats the saved answers, so it can grade them without creating new ones.

## Alternatives
- Run and grade in one go, which is the promptfoo default.

## Consequences
- \+ New graders can be tested without creating new answers.
- \+ All graders see exactly the same answers.
- \- Two commands instead of one.
