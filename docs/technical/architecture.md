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
- **Swappable parts.** Where a model runs, who sends the prompts, which answers are stopped, how answers are checked and what is measured are hidden behind five interfaces.
- **Fail early.** Typos and missing files are found before the long part of a run starts.
- **Nothing gets lost.** Answers are saved before grading starts. One failed call does not stop a run.

## Modules

```mermaid
flowchart TD
    CLI["__main__.py: command line"] --> EV["evaluation.py: run and grade"]
    CLI --> REL["release: all commands after a run"]
    EV --> SET["settings"]
    EV --> DS["dataset"]
    EV --> AN["answering"]
    EV --> GR["grading"]
    EV --> RE["reporting"]
    REL --> RE
    REL --> ME["metrics"]
    REL --> LA["labels"]
    GR --> LA
    AN --> E["models: interface Engine"]
    GR --> E
    REL --> E
    E --> PY["PythonEngine"]
    E --> PF["PromptfooEngine"]
    PY --> P["models: interface Platform"]
    PF --> P
    P --> O["OllamaPlatform"]
    P --> OA["OpenAICompatiblePlatform"]
```

| Folder | Main classes and functions | Task |
|---|---|---|
| `settings/` | `CentralConfig`, `EvalConfig` | Read `config.yaml` and the use case file, combine and check them |
| `dataset/` | `Case`, `DatasetLoader` | Turn dataset files into cases |
| `models/` | `Platform`, `Engine`, `ModelSettings`, `Request`, `Reply`, `create_engine` | Send prompts to a model |
| `answering/` | `PromptBuilder`, `Answerer`, `Answer`, `Guard` | Build prompts, collect the answers and stop forbidden ones |
| `grading/` | `Grader`, `Grade`, `Grading`, `JudgePrompt` | Grade the answers |
| `labels/` | `LabelFile`, `Agreement` | Collect verdicts by a human and compare the checks with them |
| `metrics/` | `Metric`, `Overview` | Numbers about whole runs, all versions in one table |
| `reporting/` | `RunResult`, `Report` | Save and load runs, write the report |
| `release/` | `Scorecard`, `Comparison`, `Gate`, `PairwiseJudge`, `RegressionFile` | Compare runs and decide |

`evaluation.py` connects the parts to a complete run. `__main__.py` and `release/commands.py` contain the [commands](commands.md). `registry.py` finds the implementations of an interface.

## Interfaces

| Interface | Question | Implementations |
|---|---|---|
| `Platform` | Where does the model run? | `ollama`, `openai_compatible` |
| `Engine` | Who sends the prompts? | `python`, `promptfoo` |
| `Guard` | May the customer see this answer? | `prompt_leak` |
| `Grader` | Is this answer good? | code, judge and human graders |
| `Metric` | How good is the whole run? | `pass_rate`, `median_seconds`, ... |

Every implementation registers itself with the name that is used in the config, e.g. `@platforms.register("ollama")`. The program finds it because it loads all files of the folder. There is no list to maintain. How to write your own is in [extending.md](extending.md).

**`Platform`** (`models/base.py`) knows the API of a service:

```python
def ask(self, request: Request) -> Reply
```

It may raise errors. The engine catches them and measures the time, so this exists only once.

**`Engine`** (`models/base.py`) works through all prompts of a run:

```python
def run(self, requests: list[Request]) -> list[Reply]
```

The replies must come back in the order of the requests. A failed call becomes a `Reply` with `error` and does not stop the others.

**`Guard`** (`answering/guard.py`) checks every finished answer:

```python
def blocks(self, answer: str) -> bool
```

A blocked answer is replaced by the fixed reply from the config. The original stays in `answers.json`.

**`Grader`** (`grading/grade.py`) hides how an answer is checked:

```python
def requests(self, answer: Answer) -> list[Request]                      # questions for the judge, empty for code
def grade(self, answer: Answer, replies: list[Reply]) -> list[Grade]     # the verdicts
```

Asking and grading are separate, so that all judge questions of a run can be sent together. promptfoo needs this, because starting it once per question would be far too slow.

**`Metric`** (`metrics/base.py`) is one number about a run:

```python
def compute(self, run: RunResult) -> float | None
```

What is deliberately **not** swappable: comparison and gate. Different rules would give different decisions for the same runs.

## What happens in `run`

The whole way from a test question to the decision of the gate:

<p align="center">
  <img src="../images/evaluation-swimlane.svg" width="760" alt="Four lanes: you, program, models and saved files. In run, the program reads settings, loads questions, builds prompts, asks the answer model, applies the guard, checks the answers with code and judge, and saves answers, grades and report. In gate, it compares the new run with the baseline. If it is not good enough, you improve the prompt and start again. Otherwise you can save it as the new baseline.">
</p>

The calls of `run` in detail:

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
    E->>J: one question per check
    J-->>E: verdicts with reasons
    E->>E: code checks, collect all grades
    E->>F: grades.json and report.md
```

1. `EvalConfig.load` reads both config files, combines them and checks the settings.
2. `Grading.from_config` creates the graders and loads all judge prompts. A wrong file name or an unfilled gap stops the program here, before the long part starts.
3. `DatasetLoader.load_all` reads the cases. `limit` keeps only the first ones.
4. `PromptBuilder` loads the prompt and checks its gaps, then builds one system and one user message per case.
5. `Answerer` sends all prompts to the answer model. With `repeats`, the whole list is sent several times. The guard checks every answer.
6. `RunResult.save` writes `answers.json`.
7. `Grading.run` collects the questions of all graders, sends them to the judge and creates the grades.
8. `grades.json` and `report.md` are written.

`grade` starts at step 7 with saved answers and the current grading settings. The answer model never sees `expected` or `reference`.

## What happens after a run

`compare`, `gate` and `baseline` do not need the texts, only the verdicts of code and judge. Human labels are left out, because they belong to single answers. A `Scorecard` summarises a run to exactly that. A baseline is a saved scorecard, so no question or answer ends up in it.

```mermaid
flowchart LR
    RUN["New run"] --> S1["Scorecard"]
    BASE["Baseline file"] --> S2["Scorecard"]
    S1 --> C["Comparison: did only the prompt change?"]
    S2 --> C
    C --> G["Gate: rules from the config"]
    G --> OK["Passed: exit code 0"]
    G --> NO["Failed: exit code 1"]
```

How this is calculated is in [gate.md](gate.md).

## Every important function call

Both graphics show the same calls of `run` and `gate` with the engine `python`, and use the same numbers. Small helpers are left out.

**As a process:** the arrows show the order, the lanes show which part of the program works.

<p align="center">
  <a href="../images/function-swimlane.svg"><img src="../images/function-swimlane.svg" width="860" alt="Swimlane with one box per function. The command run goes through settings, checks, test cases, answers and grades. The command gate goes through the comparison with the baseline and the decision, which ends with passed or failed."></a>
</p>

**As a tree:** an indented function is called by the one above it. The file is on the right.

<p align="center">
  <a href="../images/call-tree.svg"><img src="../images/call-tree.svg" width="860" alt="Call tree of run_evaluation and check_gate in seven numbered steps, with a short description and the file of every function."></a>
</p>

## The two engines

| | `python` | `promptfoo` |
|---|---|---|
| Class | `PythonEngine` | `PromptfooEngine` |
| Calls | `Platform.ask`, one prompt after the other | `npx promptfoo eval`. The platform only describes the model with `promptfoo_provider` |
| Runs per step | – | One per reply format, because promptfoo accepts one format per model |
| Order of the judge questions | Per answer | Per reply format |
| Extra files | None | `results/promptfoo/config.yaml` and `result.json`, overwritten by every start |

Prompts, model options and reply format are the same. The version of promptfoo is fixed in `models/engines/promptfoo_engine.py`. Its results can also be opened with `npx promptfoo@0.126.0 view`.

## Security

Questions are untrusted text. They could come from real customers.

| Risk | What protects us |
|---|---|
| A question contains a placeholder, e.g. `{{ env.SECRET }}` | Jinja only fills the gaps of the prompt file, never those of a question. `PromptfooEngine` protects all braces, because promptfoo would run them |
| A dataset or config file runs code | YAML is only read with `safe_load`. Nothing is executed |
| A question changes a command | promptfoo is started with a fixed command. Prompts are only passed in a file |
| A customer gets the prompt | The [guard](configuration.md#guard) stops word-for-word copies. Translated or reworded copies get through |
| A customer steers the bot in another way | Not solved by the program. It depends on the prompt and is tested with [attacks](grading.md#attacks-on-the-bot) |
| A question or answer steers the judge | Possible. In one test, an attack [confused the mark](grading.md#how-reliable-is-the-judge). Important attacks are therefore also checked by code |
| An API key gets into a file | The config only names the environment variable. `api_key` is refused as an unknown setting |
| promptfoo sends `OPENAI_API_KEY` to another service | Without `api_key_env`, it gets a placeholder instead of the key |

The program has no database, no server and no login. With Ollama or another local service, prompts and answers stay on the computer. With a cloud service they do not. Run files contain all questions and answers in plain text and are not committed.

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
