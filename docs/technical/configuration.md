# Configuration

Paths are relative to the folder the program is started from. Always start it from the repo root.

## Which value wins

1. `--limit` on the command line
2. The use case file, e.g. `src/configs/support.yaml`
3. `config.yaml`
4. The default in the code

`model` and `gate` are combined value by value. A use case can therefore change only the temperature and keep the rest. Unknown settings at the top level, in `run`, `limits`, `gate` and `grading` stop the program, so typos are noticed.

## `config.yaml`

| Setting | Type | Effect |
|---|---|---|
| `usecase` | path | Use case file for all commands without `--config` |
| `model` | mapping | The model that writes the answers, see below |
| `judge_model` | mapping | The model that grades. Should not be the same model |
| `run.engine` | `python` or `promptfoo` | Who asks the models. Default `python` |
| `run.repeats` | number from 1 | How often every question is answered. Default 1 |
| `run.limit` | number or empty | Only the first N cases. Empty means all |
| `run.results_folder` | path | Where runs are saved. Default `results` |
| `limits.max_words` | number | Limit for the grader `max_length` |
| `limits.max_seconds` | number | Limit for the grader `max_seconds` |
| `limits.min_score` | 1 to 10 | Lowest mark that passes for the grader `score` |
| `gate.*` | | Rules for new prompt versions, see [gate.md](gate.md) |

### Model settings

| Setting | Effect |
|---|---|
| `name` | Name of the model in Ollama. Required |
| `temperature` | 0 = as constant as possible |
| `seed` | Start value for randomness. Keep it fixed |
| `num_ctx` | How many tokens fit into the model, prompt and answer together. If it is too small, Ollama cuts the prompt |
| `num_predict` | Maximum length of the answer in tokens |
| `think` | Whether the model may think before it answers. Default `false` |

All settings except `name` and `think` are passed to Ollama as options, so other Ollama options work too.

Even with temperature 0 and a fixed seed, the same prompt can lead to different answers. We saw this with `shipping_below_threshold`. Use `repeats` to find such cases.

## Use case file

| Setting | Required | Effect |
|---|---|---|
| `name` | yes | Name of the use case, also the folder in `results` |
| `datasets` | yes | List of `file` and `fields`, see [file-formats.md](file-formats.md) |
| `prompt` | yes | The prompt version. The file name without extension becomes the version name |
| `question_variable` | no | Name of the gap that gets the question. Default `question` |
| `context_files` | no | Fixed texts for the prompt: name of the gap and file |
| `grading` | no | Active graders, see below. Without it, nothing is graded |
| `hints` | no | Text shown under "Try" in the report if a grader fails. Use `expected` for all expectations |
| `baseline` | for `gate` and `baseline` | File with the reference verdicts |
| `gate` | no | Overrides single gate rules, usually only `critical` |
| `regressions` | for `regressions --add` | `file` for collected failures and an optional `note` for its first lines |

To override something from `config.yaml`:

| Central setting | In the use case file |
|---|---|
| `model` | `model` |
| `judge_model` | `grading.judge.model` |
| `run.engine`, `run.repeats`, `run.limit`, `run.results_folder` | `engine`, `repeats`, `limit`, `results_folder` at the top level |
| `limits.max_words` | `grading.code.max_length.max_words` |
| `limits.max_seconds` | `grading.code.max_seconds.seconds` |
| `limits.min_score` | `grading.judge.score.min_score` |

### `grading.code`

Only the graders that are listed run. A name without settings is enough if it needs none.

| Grader | Settings |
|---|---|
| `max_length` | `max_words`, filled from `limits` |
| `max_seconds` | `seconds`, filled from `limits` |
| `expected_prices` | none |
| `known_numbers` | `sources`: names from `context_files` whose numbers are allowed. Not needed if the facts are in the `context` of the cases |
| `forbidden_phrases` | `patterns`: regular expressions that must not match. Required |

### `grading.judge`

| Setting | Effect |
|---|---|
| `prompt` | Prompt for criteria and expectations. Required if one of them is active |
| `context` | Fixed texts for the judge prompts: gap and name from `context_files` |
| `rubric` | File with the questions. Required for `criteria` |
| `criteria` | Ids from the rubric that are checked |
| `criteria.<id>.prompt` | Another prompt for this criterion |
| `criteria.<id>.extra_fields` | What the judge has to name before it decides. Shown as the reason |
| `expectations` | `true`: check every entry of `expected` |
| `score` | `prompt` and `min_score`: a mark from 1 to 10 |
| `pairwise` | Prompt for `compare --judge` |
| `model` | Another judge for this use case |

## Gaps in prompts

Prompts are [Jinja](https://jinja.palletsprojects.com) templates. The program stops if nothing fills a gap.

| Prompt | Available gaps |
|---|---|
| Answer prompt | `question_variable`, names of `context_files`, columns from `context` of the dataset |
| Judge prompt | `message` (the question of the case), `answer`, `expected`, `question` (what the judge decides), names from `grading.judge.context`, columns from `context` |
| Pairwise prompt | The same, plus `answer_1` and `answer_2` |

If a case has no value for a `context` column, the gap stays empty in the answer prompt and becomes "not given" in judge prompts.
