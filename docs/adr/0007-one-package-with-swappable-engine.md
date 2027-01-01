# 0007: One package with a swappable engine

Status: accepted, the interface `Model` is replaced by [0008](0008-separate-platform-and-engine.md)
Date: 2026-12-29

## Context
Steps 3 and 4 existed twice, in plain Python and with promptfoo (see 0003). Settings were spread over several files. The program should work with any dataset and be controlled from one place.

## Decision
There is one package, `src/prompt_eval`. It is controlled by `config.yaml` plus one file per use case.

Who asks the models is hidden behind the interface `Model` with one method, `run`: prompts in, replies out. There are two implementations:

- `OllamaModel`: our own, asks Ollama directly
- `PromptfooModel`: sends the same prompts through promptfoo

`engine: python` or `engine: promptfoo` in `config.yaml` chooses one. Everything else, like graders and report, is the same for both.

## Alternatives
- Two separate variants, as before: every change has to be made twice.
- An interface for complete runs, so that promptfoo also grades with its own assertions: every grader would exist twice.
- Only one engine: less code, but no free choice.

## Consequences
- \+ Both engines use the same prompts and graders, so their results can be compared.
- \+ Another engine, e.g. LM Studio, only needs one new class.
- \- Most built-in graders of promptfoo are not used. Notebook 04 shows them.
