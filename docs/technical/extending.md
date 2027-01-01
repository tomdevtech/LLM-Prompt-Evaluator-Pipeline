# Extending the program

## The rule for all parts

Write a class that inherits from the interface, give it a name and put the file into the right folder. The program finds it there. Nothing else has to be changed.

| New | Inherit from | Folder in `src/prompt_eval` | Decorator | Switch on with |
|---|---|---|---|---|
| Code grader | `CodeGrader` | `grading/graders/` | `@code_graders.register` | `grading.code.<name>` |
| Judge grader | `JudgeGrader` | `grading/graders/` | `@judge_graders.register` | `grading.judge.<name>` |
| Platform | `Platform` | `models/platforms/` | `@platforms.register` | `model.platform` |
| Engine | `Engine` | `models/engines/` | `@engines.register` | `run.engine` |
| Guard | `Guard` | `answering/guards/` | `@guards.register` | `guard.type` |
| Metric | `Metric` | `metrics/` | `@metrics.register` | `metrics` |

## New code grader

```python
from prompt_eval.grading.grade import code_graders
from prompt_eval.grading.graders.code_graders import CodeGrader


@code_graders.register("no_exclamation")
class NoExclamation(CodeGrader):
    """Does the answer avoid exclamation marks?"""

    must_pass = False  # only a hint

    def check(self, answer: Answer) -> tuple[bool | None, str]:
        """Count the exclamation marks."""
        count = answer.text.count("!")
        return count == 0, f"{count} exclamation marks"
```

- Settings from the config are passed to `__init__`, e.g. `no_exclamation: {maximum: 2}`.
- To use context files, override `create`, see `KnownNumbers`.
- Return `None` instead of true or false if there is nothing to check.

## New judge question

No code needed:

1. Add `id` and `question` to the rubric, under `must_pass` or `quality`. Ask so that "yes" is the good answer.
2. Add the id to `grading.judge.criteria` of the use case.

If the question needs its own prompt, set `criteria.<id>.prompt`. The prompt has to ask for `reason` and `passed`.

## New use case

No code needed, see [new-use-case.md](new-use-case.md).

## New platform

First check whether the service has the chat API of OpenAI. Then `platform: openai_compatible` with its `url` is enough, without any code.

Otherwise, this is a complete platform:

```python
@platforms.register("my_service")
class MyPlatform(Platform):
    """Talks to my service."""

    def ask(self, request: Request) -> Reply:
        """Send one prompt."""
        text = ...  # call the service with self.settings
        return Reply(text)
```

- Errors may be raised. The engine notes them and continues.
- If a request has a `schema`, the reply must be JSON in exactly this shape. The judge depends on it.
- Send `request.messages` exactly as they are: an optional system message and the user message. Pass on all settings. `self.settings.given(...)` translates their names.
- Return the tokens if the service names them. The metric `average_tokens` needs them.
- Override `promptfoo_provider` if the platform should also work with the engine `promptfoo`.

## New engine

Implement `run`. `self.platform` is the chosen platform, `self.folder` is a folder for own files.

- Same number and order of replies as requests.
- Catch errors and return them as `Reply("", seconds, error)`.
- Placeholders in a question must not be filled.

## New guard

```python
@guards.register("phone_number")
class PhoneNumber(Guard):
    """Blocks answers with a phone number."""

    def blocks(self, answer: str) -> bool:
        """Look for a long number."""
        return bool(re.search(r"\d{7,}", answer))
```

- `self.prompt` is the prompt version with unfilled gaps.
- Own settings: take them as further arguments in `__init__` after `prompt` and `reply`.

## New metric

```python
@metrics.register("error_rate")
class ErrorRate(Metric):
    """Share of failed calls."""

    template = "{:.0%}"

    def compute(self, run: RunResult) -> float | None:
        """Count the answers with an error."""
        return sum(bool(answer.error) for answer in run.answers) / len(run.answers)
```

## New dataset format

Add a `case` for the file extension in `DatasetLoader._read` in `src/prompt_eval/dataset/loader.py`. It has to return a list of dictionaries, one per case. The mapping and all checks work without changes.

## After every change

Add a test in `tests/`, then run linter and tests:

```powershell
python -m ruff check .
python -m pytest
```

The tests use fake models. Also try the change with the real ones:

```powershell
$env:PYTHONPATH = "src"
python -m prompt_eval run --limit 2
python -m prompt_eval grade
```

If graders changed, the next run cannot be compared with the old baseline. Grade the baseline run again and save it with `baseline --force`.

Record important decisions as a new [ADR](../adr).
