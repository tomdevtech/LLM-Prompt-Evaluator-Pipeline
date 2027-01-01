# Configuration

Paths are relative to the folder the program is started from. Always start it from the repo root.

## Which value wins

1. `--limit` on the command line
2. The use case file, e.g. `src/configs/support.yaml`
3. `config.yaml`
4. The default in the code

`model` (also its `options`) and `gate` are combined value by value. A use case can therefore change only the temperature and keep the rest. If it chooses another `platform`, nothing is taken over from the central model. Unknown settings at the top level, in `run`, `limits`, `gate` and `grading` stop the program, so typos are noticed.

## `config.yaml`

| Setting | Type | Effect |
|---|---|---|
| `usecase` | path | Use case file for all commands without `--config` |
| `model` | mapping | The model that writes the answers, see below |
| `judge_model` | mapping | The model that grades. Should not be the same model |
| `run.engine` | `python` or `promptfoo` | Who sends the prompts. Default `python` |
| `run.repeats` | number from 1 | How often every question is answered. Default 1 |
| `run.limit` | number or empty | Only the first N cases. Empty means all |
| `run.results_folder` | path | Where runs are saved. Default `results` |
| `limits.max_words` | number | Limit for the grader `max_length` |
| `limits.max_seconds` | number | Limit for the grader `max_seconds` |
| `limits.min_score` | 1 to 10 | Lowest mark that passes for the grader `score` |
| `gate.*` | | Rules for new prompt versions, see [gate.md](gate.md) |
| `metrics` | list | Numbers shown by the command `metrics`, see below |

### Model settings

| Setting | Effect |
|---|---|
| `name` | Name of the model on the platform. Required |
| `platform` | Where the model runs: `ollama` (default) or `openai_compatible` |
| `url` | Address of the platform. Required for `openai_compatible`, e.g. `http://localhost:1234/v1` |
| `api_key_env` | Name of the environment variable with the API key, only for `openai_compatible`. Never write the key itself into a file |
| `temperature` | 0 = as constant as possible |
| `seed` | Start value for randomness. Keep it fixed |
| `max_tokens` | Maximum length of the answer in tokens |
| `options` | Settings that only this platform knows, passed on unchanged |

Useful `options`:

| Platform | Option | Effect |
|---|---|---|
| `ollama` | `num_ctx` | How many tokens fit into the model, prompt and answer together. If it is too small, Ollama cuts the prompt |
| `ollama` | `think` | Whether the model may think before it answers. Default `false` |
| `openai_compatible` | any field of the request | E.g. `max_completion_tokens` for models that refuse `max_tokens`. Leave out `max_tokens` then |

Not every service supports everything. `openai_compatible` needs two things: the address `<url>/chat/completions`, and for the judge replies in a fixed JSON format (`response_format` with `json_schema`). Some services ignore `seed`. There is no automatic retry, so a service with a limit per minute can refuse some calls. Try a new platform with `run --limit 5` first.

Do not change platform or model between two prompt versions. Such runs are not comparable, and the program refuses it.

Even with temperature 0 and a fixed seed, the same prompt can lead to different answers. We saw this with `shipping_below_threshold`. Use `repeats` to find such cases.

## Use case file

| Setting | Required | Effect |
|---|---|---|
| `name` | yes | Name of the use case, also the folder in `results` |
| `datasets` | yes | List of `file` and `fields`, see [file-formats.md](file-formats.md) |
| `prompt` | yes | The prompt version. The file name without extension becomes the version name |
| `question_variable` | no | Name of the gap that gets the question. Default `question` |
| `context_files` | no | Fixed texts for the prompt: name of the gap and file |
| `guard` | no | Stops an answer before the customer sees it, see below. Without it, nothing is stopped |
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
| `metrics` | `metrics` at the top level |

### `guard`

| Setting | Effect |
|---|---|
| `type` | Which guard, e.g. `prompt_leak`. Required |
| `reply` | What the customer gets instead. Required |
| `min_words` | Only `prompt_leak`: so many words in a row must be the same as in the prompt. Default 10 |

`prompt_leak` blocks answers that repeat the prompt word for word. Filled gaps (e.g. the shop rules) and everything between `<examples>` and `</examples>` do not count, because the bot may use these texts. It does not find translated or reworded instructions. The prompt and the system message have to prevent those.

The checks grade the fixed reply, because that is what the customer sees. The report lists every blocked answer with its original text, so a weak prompt stays visible. Runs with different guard settings are not comparable.

### `grading.code`

Only the graders that are listed run. A name without settings is enough if it needs none. `false` switches a grader off, also below `grading.judge`.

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
| `check_quotes` | `true`: the judge has to quote the answer. A verdict with an invented quote does not count |
| `rubric` | File with the questions. Required for `criteria` |
| `criteria` | Ids from the rubric that are checked |
| `criteria.<id>.prompt` | Another prompt for this criterion |
| `criteria.<id>.extra_fields` | What the judge has to name before it decides. Shown as the reason |
| `expectations` | `true`: check every entry of `expected` |
| `score` | `prompt` and `min_score`: a mark from 1 to 10 |
| `pairwise` | Prompt for `compare --judge` |
| `model` | Another judge for this use case |

### `grading.human`

| Setting | Effect |
|---|---|
| `labels.file` | File with your own verdicts. `label` creates it, see [grading.md](grading.md#human-labels) |
| `labels.note` | Optional text for its first lines, e.g. the licence of the texts |

Labels are only information. They never fail a case and do not change comparison, gate or baseline.

## Metrics

| Metric | Meaning |
|---|---|
| `pass_rate` | Share of answers that passed all must-pass checks |
| `quality_rate` | Share of passed quality checks, e.g. tone |
| `average_score` | Average mark of the judge, only information |
| `median_seconds` | Typical response time |
| `average_words` | Length of the answers |
| `average_tokens` | Prompt and answer together. `-` for runs made before 2027 |

## Gaps in prompts

Prompts are [Jinja](https://jinja.palletsprojects.com) templates. The program stops if nothing fills a gap.

| Prompt | Available gaps |
|---|---|
| Answer prompt | `question_variable`, names of `context_files`, columns from `context` of the dataset |
| Judge prompt | `message` (the question of the case), `answer`, `expected`, `question` (what the judge decides), names from `grading.judge.context`, columns from `context` |
| Pairwise prompt | The same, plus `answer_1` and `answer_2` |

### System and user message

A line `=== USER ===` splits an answer prompt. Everything above is sent as system message, everything below as user message:

```
You are the customer service assistant of ...

=== USER ===
<customer_message>
{{ message }}
</customer_message>
```

- The gap for the question must be below the line.
- The split happens before the gaps are filled, so a customer cannot fake the line.
- Without the line, the whole prompt is one user message.
- The model is trained to give the system message priority, but that is no guarantee. Test the attacks after every change.

### Empty values

If a case has no value for a `context` column, the gap stays empty in the answer prompt and becomes "not given" in judge prompts.
