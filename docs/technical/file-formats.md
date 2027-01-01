# File formats

All files are UTF-8.

## Datasets

| Extension | Expected content |
|---|---|
| `.yaml`, `.yml`, `.json` | A list with one entry per case |
| `.jsonl` | One JSON object per line |
| `.csv` | Comma as separator, column names in the first line |

`fields` in the use case file maps columns to our fields:

```yaml
fields: {id: id, question: message, expected: expected, context: [today]}
```

| Field | If it is missing |
|---|---|
| `question` | Error |
| `id` | The row number is used. Ids must be unique across all files of a use case |
| `expected` | No expectations. A single text counts as one expectation |
| `reference` | No sample answer |
| `context` | No extra values |

With several files, the row numbers would repeat. Such datasets need an `id` column.

## Rubric

```yaml
must_pass:   # a "no" fails the case
  - id: correct_language
    question: Is the answer written in the language of the customer message?
quality:     # a "no" is only a hint
  - id: appropriate_tone
    question: Is the tone polite and professional, even if the customer is rude?
```

Only `id` and `question` are read. Ask so that "yes" is the good answer.

## Run folder

`results/<name>/<date>_<time>_<prompt version>/`

### `answers.json`

| Field | Content |
|---|---|
| `name`, `prompt_version`, `created` | Which run this is |
| `model` | Name and options of the answer model |
| `grading` | The complete grading settings, including the judge |
| `guard` | The guard settings, empty if there was none |
| `answers[].case` | `id`, `question`, `expected`, `reference`, `context` |
| `answers[].text` | The answer as the customer sees it, empty if the call failed |
| `answers[].blocked_text` | What the model wrote if the guard replaced it, otherwise `null` |
| `answers[].seconds` | Duration of the call |
| `answers[].error` | Reason of the failure or `null` |
| `answers[].repeat` | Number of the repetition, from 1 |
| `answers[].input_tokens`, `answers[].output_tokens` | Length of prompt and answer in tokens, `null` if unknown |

### `grades.json`

A list with one entry per verdict:

| Field | Content |
|---|---|
| `case_id`, `repeat` | Which answer was graded |
| `grader` | E.g. `max_length`, `correct_language`, `expected_1` |
| `method` | `code`, `judge` or `human` |
| `passed` | `true`, `false`, or `null` if there was nothing to check or the judge failed |
| `reason` | Why |
| `score` | Mark from 1 to 10, only for the grader `score` |
| `must_pass` | Whether a failure fails the case |

### `report.md`

| Section | Content |
|---|---|
| Summary | How many answers passed all must-pass checks |
| No answer | Failed calls, only if there are any |
| Blocked by the guard | Answers that were replaced, with their original text. Only if there are any |
| Must change | Failed must-pass graders, most frequent first |
| Can change | The same for quality and information |
| Unstable across repeats | Only with `repeats` above 1 |
| All checks | Numbers per grader |

`expected_1`, `expected_2` and so on are combined to `expected`. An answer that misses two expectations counts once in the ranking, but twice in the table.

## Baseline

One JSON file, a saved `Scorecard`. It contains no questions, answers or reasons, so no text from the dataset gets into the repo.

| Field | Content |
|---|---|
| `name`, `prompt_version`, `created`, `model`, `grading`, `guard` | As in `answers.json` |
| `cases` | Id and fingerprint of every case. The fingerprint changes when the case is edited |
| `must_pass` | Per grader, whether it is must-pass |
| `verdicts` | Per case and grader the share of passed repeats, `null` if not graded |

## Human labels

A YAML file, created by `label`. Only change `passed` and `reason`:

```yaml
- id: price_1
  question: What does shipping cost?
  expected:
  - States that shipping costs €3.99
  answer: Shipping costs €3.99.
  passed: yes
  reason:
```

Cases with extra values, e.g. product data, also show them under `context`. Entries without a verdict are ignored. A label counts for every answer with the same `id` and the same text.

## Regressions

A YAML dataset with the columns `id`, `question`, `expected`, `reference` and the context columns. To use it, add it to a use case file:

```yaml
- file: src/data/support/regressions.yaml
  fields: {id: id, question: question, expected: expected, context: [today]}
```

Cases keep their ids. If a case is also in another dataset of the same use case, the program stops because the id appears twice. A separate use case file for regressions avoids this.
