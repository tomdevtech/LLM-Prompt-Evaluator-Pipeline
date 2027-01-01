# New use case

A use case is one bot with its prompt, its test questions and its checks. You need no code, only files:

| File | Content | Needed |
|---|---|---|
| `src/data/my_case/questions.csv` | Test questions | yes |
| `src/prompts/my_case/v1.txt` | The prompt | yes |
| `src/configs/my_case.yaml` | Connects everything | yes |
| `src/data/my_case/rubric.yaml` | Yes/no questions for the judge | for `criteria` |
| `src/prompts/judge/my_case_v1.txt` | Prompt for the judge | for the judge |

The program creates these files when you need them:

| File | Content | Created by |
|---|---|---|
| `src/baselines/my_case.json` | Verdicts of the best version so far | `baseline` |
| `src/data/my_case/human_labels.yaml` | Your own verdicts | `label` |
| `src/data/my_case/regressions.yaml` | Failures you want to test again | `regressions --add` |

`product_qa` is a complete example.

## 1. Dataset

YAML, JSON, JSONL or CSV with one entry per question. The columns can have any name:

| Field | Meaning |
|---|---|
| `question` | Goes to the model. The only required field |
| `id` | Name of the case. Without it, the row number is used |
| `expected` | What a good answer must contain. The judge checks every entry |
| `reference` | Sample answer from the dataset. Loaded, but not used for grading yet |
| `context` | List of columns with extra values for the prompt, e.g. the date or the product data |

Good expectations can be checked with yes or no, and they say what the answer contains, not how it is worded.

## 2. Prompt

`{{ question }}` gets the question. Every other gap needs a column in `context` or a file in `context_files`, otherwise the program stops.

```text
You answer questions about the products of an online shop.

<question>
{{ question }}
</question>
```

Never change a version that was already evaluated. Copy it to `v2.txt` instead.

## 3. Rubric

The same questions for every case. Ask so that "yes" is the good answer:

```yaml
must_pass:   # a "no" fails the case
  - id: correct_language
    question: Is the answer written in the language of the question?
quality:     # a "no" is only a hint
  - id: addresses_request
    question: Does the answer address the actual question?
```

## 4. Judge prompt

The gaps `message` (the question of the case), `answer`, `expected` and `question` (what the judge has to decide) are always filled:

```text
A customer asked: {{ message }}

The bot answered: {{ answer }}

{{ question }}

Give a short reason in English first. Then set "passed" to true for yes or false for no.
```

The judge can only check facts that it knows. If the bot gets product data or rules, the judge prompt needs them too. Existing prompts you can use:

| Prompt | Expects |
|---|---|
| `language_v2.txt` | Nothing else, works for every use case |
| `product_qa_yes_no_v2.txt` | `product` from the context of the case |
| `yes_no_v2.txt` | `shop_rules` and `today` |

The two `yes_no` prompts ask for a quote, so set `check_quotes: true` below `judge`.

## 5. Use case file

```yaml
name: my_case

datasets:
  - file: src/data/my_case/questions.csv
    fields: {question: question_text, expected: must_contain}

prompt: src/prompts/my_case/v1.txt

grading:
  code:
    max_length:
    max_seconds:
  judge:
    prompt: src/prompts/judge/my_case_v1.txt
    rubric: src/data/my_case/rubric.yaml
    criteria:
      correct_language:
      addresses_request:
    expectations: true
  human:
    labels: {file: src/data/my_case/human_labels.yaml}

baseline: src/baselines/my_case.json
gate:
  critical: ["injection_*"]  # ids of cases that must never newly fail
regressions:
  file: src/data/my_case/regressions.yaml
```

`critical` needs cases with these ids, so add an `id` column to your dataset. Leave `critical` out if you have none yet.

To stop answers that repeat the prompt, add a [`guard`](configuration.md#guard).

Only the checks that are listed run. All settings are in [configuration.md](configuration.md).

## 6. Start it

```powershell
python -m prompt_eval run --config src/configs/my_case.yaml --limit 5
```

Or set it as `usecase` in `config.yaml`. Models and platform also come from there. To use others only for this use case, see [configuration.md](configuration.md#model-settings).

## 7. Improve the prompt

1. Start a full run without `--limit` and read the report.
2. Check the judge: `label`, write `yes` or `no` behind about 20 answers, then `agreement`. See [grading.md](grading.md#human-labels).
3. Save the run with `baseline`. From now on, do not change questions, checks or models.
4. Copy the prompt to `v2.txt`, improve it, change `prompt` in the use case file and start `run` again.
5. Look at `compare` and `gate`. If the gate is passed, save v2 with `baseline`.
6. `metrics` shows all versions at a glance.

All commands are in [commands.md](commands.md).

## Before you commit

- Only use invented data: no real names, order numbers or addresses. Check the licence of data from others.
- `tests/test_usecase_files.py` checks every file in `src/configs` automatically. If the use case has a `holdout_v1.yaml`, also add its name to `USECASES` there.
- Add a few attacks, see [grading.md](grading.md#attacks-on-the-bot).
