# 0001: Evaluate prompts, not models

Status: accepted
Date: 2026-12-29 (recorded afterwards, the decision is older)

## Context
A result can change because of the prompt, the model, the settings or the test data. If several of them change at once, nobody knows which one made the difference.

## Decision
The prompt version is the only variable. Model, temperature (0), test data, shop rules and judge stay fixed.

## Alternatives
- Compare models with the same prompt. This answers a different question.

## Consequences
- \+ A difference between two runs can be traced back to the prompt.
- \- The results only apply to the model we used. After a model change, a new baseline is needed.
