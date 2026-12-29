# 0003: Python and promptfoo side by side

Status: superseded by [0007](0007-one-package-with-swappable-engine.md)
Date: 2026-12-29

## Context
This project is for learning. promptfoo does a lot automatically, which hides how an evaluation works.

## Decision
Steps 3 and 4 exist twice: in plain Python and with promptfoo. Both also exist as a notebook (to understand) and as normal code (to use).

## Alternatives
- Only promptfoo: less code, but less insight.
- Only Python: full insight, but we would have to build features like the result view ourselves.

## Consequences
- \+ We see what promptfoo does for us.
- \+ Both variants can be checked against each other.
- \- Some settings, like the model name, exist in several places and must be kept in sync.
