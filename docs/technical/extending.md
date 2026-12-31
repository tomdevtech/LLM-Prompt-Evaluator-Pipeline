# Extending the program

## New code grader

Add a class to `src/prompt_eval/grading/code_graders.py`:

```python
class NoExclamation(CodeGrader):
    """Does the answer avoid exclamation marks?"""

    name = "no_exclamation"
    must_pass = False  # only a hint

    def check(self, answer: Answer) -> tuple[bool | None, str]:
        """Count the exclamation marks."""
        count = answer.text.count("!")
        return count == 0, f"{count} exclamation marks"
```

Then:

1. Add the class to `CODE_GRADERS` at the end of the file.
2. Add `no_exclamation:` to `grading.code` of the use case.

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

## New engine

For example for LM Studio:

1. Create a class in `src/prompt_eval/models/` that inherits from `Model`:

   ```python
   class LmStudioModel(Model):
       """Asks LM Studio."""

       def run(self, requests: list[Request]) -> list[Reply]:
           """Return one reply per request, in the same order."""
   ```

2. Add it to `create_model` in `models/factory.py`.
3. Allow its name for `engine` in `EvalConfig._check` in `settings/config.py`.

Rules for `run`:

- Same number and order of replies as requests.
- Catch errors and return them as `Reply("", seconds, error)`.
- If a request has a `schema`, the reply must be JSON in exactly this shape. The judge depends on it.
- Send the prompt exactly as it is. Placeholders in a question must not be filled.
- Pass on all model options. Otherwise the results are not comparable with the other engines.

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
