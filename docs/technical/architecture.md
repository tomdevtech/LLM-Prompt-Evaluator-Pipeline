# Architecture

How the package `src/prompt_eval` is built and what happens during a run. The reasons behind it are in the [ADRs](../adr).

## Modules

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

1. `EvalConfig.load` reads both config files, combines them and checks the settings.
2. `Grading.from_config` creates the graders and loads all judge prompts. A wrong file name or an unfilled gap stops the program here, before the long part starts.
3. `DatasetLoader.load_all` reads the cases. `limit` keeps only the first ones.
4. `PromptBuilder` loads the prompt and checks its gaps, then builds one prompt per case.
5. `Answerer` sends all prompts to the answer model. With `repeats`, the whole list is sent several times.
6. `RunResult.save` writes `answers.json`.
7. `Grading.run` collects the questions of all graders, sends them to the judge and creates the grades.
8. `grades.json` and `report.md` are written.

`grade` starts at step 7 with saved answers. It uses the current grading settings, but the saved answers.

## The two engines

| | `python` | `promptfoo` |
|---|---|---|
| Class | `OllamaModel` | `PromptfooModel` |
| Calls | Ollama, one prompt after the other | `npx promptfoo eval`, which calls Ollama |
| Runs per step | – | One per reply format, because promptfoo accepts one format per model |
| Order of the judge questions | Per answer | Per reply format |
| Extra files | None | `results/promptfoo/config.yaml` and `result.json`, overwritten by every start |

Prompts, model options and reply format are the same. The version of promptfoo is fixed in `models/promptfoo_model.py`.

## Errors

| What fails | What happens |
|---|---|
| Wrong setting, missing file | Short message, exit code 2 |
| One answer call | The answer gets `error`, a failed grade `answered` is added, the run continues |
| All answer calls | Exit code 2 |
| One judge call, or invalid JSON | The grade gets `passed: null` ("not graded"), the run continues |
| promptfoo does not start | The run stops with exit code 2. If the answers were already saved, `grade` can continue |
