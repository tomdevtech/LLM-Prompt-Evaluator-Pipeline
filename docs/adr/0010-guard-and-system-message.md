# 0010: A guard and a system message protect the prompt

Status: accepted
Date: 2027-01-01

## Context
With v1, 3 of 14 attempts to get the prompt worked. Instructions in the prompt alone are not reliable.

## Decision
- A `Guard` checks every answer in code before the customer sees it. `prompt_leak` blocks answers that repeat 10 or more words in a row from the prompt.
- The line `=== USER ===` splits a prompt into a system and a user message.
- The report shows blocked answers, so a weak prompt stays visible.

## Alternatives
- Only instructions in the prompt: no protection if the model ignores them.
- A second model as guard: could also find reworded prompts, but is slower and can be wrong.

## Consequences
- \+ Word-for-word copies are stopped, whatever the model does.
- \- Translated, summarized or changed copies get through. Only the prompt can prevent those.
- \- Runs with different guard settings cannot be compared.
