# Architecture

How the program in `src/prompt_eval` is built and what happens during a run. The reasons behind it are in the [ADRs](../adr).

## Overview

The program knows nothing about shops, products or languages. Everything that makes up a use case is in files:

```mermaid
flowchart LR
    subgraph usecase["Use case: only files"]
        Q["Questions and expectations"]
        P["Prompt versions"]
        X["Context, e.g. shop rules"]
        R["Rubric and judge prompts"]
    end
    CFG["config.yaml and use case file"]
    usecase --> CFG
    CFG --> PROG["Program: prompt_eval"]
    PROG --> OUT["results: answers, grades, report"]
    PROG --> BASE["Baseline"]
```

The ideas behind it:

- **One variable.** Only the prompt changes between two runs. The program refuses to compare anything else.
- **Everything in files.** Prompts, questions, checks and rules can be changed without touching code.
- **Swappable parts.** Who asks the models and how answers are checked is hidden behind two interfaces.
- **Fail early.** Typos and missing files are found before the long part of a run starts.
- **Nothing gets lost.** Answers are saved before grading starts. One failed call does not stop a run.

## Modules

```mermaid
flowchart TD
    CLI["__main__.py: command line"] --> EV["evaluation.py: run and grade"]
    CLI --> REL["release: compare, gate, baseline, regressions"]
    EV --> SET["settings"]
    EV --> DS["dataset"]
    EV --> AN["answering"]
    EV --> GR["grading"]
    EV --> RE["reporting"]
    REL --> RE
    AN --> M["models: interface Model"]
    GR --> M
    REL --> M
    M --> O["OllamaModel"]
    M --> PF["PromptfooModel"]
    O --> OL["Ollama, local"]
    PF --> OL
```

| Folder | Main classes and functions | Task |
|---|---|---|
| `settings/` | `CentralConfig`, `EvalConfig` | Read `config.yaml` and the use case file, combine and check them |
| `dataset/` | `Case`, `DatasetLoader` | Turn dataset files into cases |
| `models/` | `Model`, `Request`, `Reply`, `OllamaModel`, `PromptfooModel`, `create_model` | Send prompts to a model |
| `answering/` | `PromptBuilder`, `Answerer`, `Answer` | Build prompts and collect the answers |
| `grading/` | `Grader`, `Grade`, `Grading`, `JudgePrompt` | Grade the answers |
| `reporting/` | `RunResult`, `Report` | Save and load runs, write the report |
| `release/` | `Scorecard`, `Comparison`, `Gate`, `PairwiseJudge`, `RegressionFile` | Compare runs and decide |

`evaluation.py` connects the parts to a complete run. `__main__.py` contains the command line.

## Interfaces

**`Model`** (`models/base.py`) hides who asks the model:

```python
def run(self, requests: list[Request]) -> list[Reply]
```

The replies must come back in the order of the requests. A failed call becomes a `Reply` with `error` and does not stop the others.

**`Grader`** (`grading/grade.py`) hides how an answer is checked:

```python
def requests(self, answer: Answer) -> list[Request]                      # questions for the judge, empty for code
def grade(self, answer: Answer, replies: list[Reply]) -> list[Grade]     # the verdicts
```

Asking and grading are separate, so that all judge questions of a run can be sent together. promptfoo needs this, because starting it once per question would be far too slow.

## What happens in `run`

```mermaid
sequenceDiagram
    participant E as evaluation.py
    participant A as Answer model
    participant J as Judge model
    participant F as results folder
    E->>E: read and check settings, graders, dataset, prompt
    E->>A: one prompt per question
    A-->>E: answers
    E->>F: answers.json
    E->>E: code checks
    E->>J: one question per check
    J-->>E: verdicts with reasons
    E->>F: grades.json and report.md
```

1. `EvalConfig.load` reads both config files, combines them and checks the settings.
2. `Grading.from_config` creates the graders and loads all judge prompts. A wrong file name or an unfilled gap stops the program here, before the long part starts.
3. `DatasetLoader.load_all` reads the cases. `limit` keeps only the first ones.
4. `PromptBuilder` loads the prompt and checks its gaps, then builds one prompt per case.
5. `Answerer` sends all prompts to the answer model. With `repeats`, the whole list is sent several times.
6. `RunResult.save` writes `answers.json`.
7. `Grading.run` collects the questions of all graders, sends them to the judge and creates the grades.
8. `grades.json` and `report.md` are written.

`grade` starts at step 7 with saved answers and the current grading settings. The answer model never sees `expected` or `reference`.

## What happens after a run

`compare`, `gate` and `baseline` do not need the texts, only the verdicts. A `Scorecard` summarises a run to exactly that. A baseline is a saved scorecard, so no question or answer ends up in it.

```mermaid
flowchart LR
    RUN["New run"] --> S1["Scorecard"]
    BASE["Baseline file"] --> S2["Scorecard"]
    S1 --> C["Comparison: did only the prompt change?"]
    S2 --> C
    C --> G["Gate: rules from the config"]
    G -->|exit code 0| OK["passed"]
    G -->|exit code 1| NO["failed"]
```

How this is calculated is in [gate.md](gate.md).

## The two engines

| | `python` | `promptfoo` |
|---|---|---|
| Class | `OllamaModel` | `PromptfooModel` |
| Calls | Ollama, one prompt after the other | `npx promptfoo eval`, which calls Ollama |
| Runs per step | – | One per reply format, because promptfoo accepts one format per model |
| Order of the judge questions | Per answer | Per reply format |
| Extra files | None | `results/promptfoo/config.yaml` and `result.json`, overwritten by every start |

Prompts, model options and reply format are the same. The version of promptfoo is fixed in `models/promptfoo_model.py`. Its results can also be opened with `npx promptfoo@0.126.0 view`.

## Security

Questions are untrusted text. They could come from real customers.

| Risk | What protects us |
|---|---|
| A question contains a placeholder, e.g. `{{ env.SECRET }}` | Jinja only fills the gaps of the prompt file, never those of a question. `PromptfooModel` protects all braces, because promptfoo would run them |
| A dataset or config file runs code | YAML is only read with `safe_load`. Nothing is executed |
| A question changes a command | promptfoo is started with a fixed command. Prompts are only passed in a file |
| A customer steers the bot | Not solved by the program. It depends on the prompt and is tested with [attacks](grading.md#attacks-on-the-bot) |
| An answer steers the judge | Not tested yet. Important attacks are therefore also checked by code |

The program has no database, no server and no login. Prompts and answers stay on the computer, because both models run locally. Run files contain all questions and answers in plain text and are not committed.

## Errors

| What fails | What happens |
|---|---|
| Wrong setting, missing file | Short message, exit code 2 |
| One answer call | The answer gets `error`, a failed grade `answered` is added, the run continues |
| All answer calls | Exit code 2 |
| One judge call, or invalid JSON | The grade gets `passed: null` ("not graded"), the run continues |
| promptfoo does not start | The run stops with exit code 2. If the answers were already saved, `grade` can continue |

## Quality checks

GitHub runs these for every push and pull request, see `.github/workflows/tests.yml`. No real model is used:

| Check | Finds |
|---|---|
| `ruff` | Unclean code, missing docstrings, risky code |
| `pytest` | Broken logic, wrong settings, dataset and prompt files that do not fit together |
| Smoke test | The program does not start |
| `pip-audit` | Packages with known vulnerabilities |
