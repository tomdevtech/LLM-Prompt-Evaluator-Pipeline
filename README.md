# LLM-Prompt-Evaluator-Pipeline

Evaluates **prompt versions**, not models. It loads a dataset, lets a local model answer every question, grades the answers and writes a report that says what to change in the prompt.

The prompt is the only variable. Model, temperature, test data and judge stay fixed.

**Contents:** [Setup](#setup) · [Guide](#guide) · [Settings](#settings) · [Add your own use case](#add-your-own-use-case) · [Architecture](#architecture) · [Data flow](#data-flow) · [Tests](#tests) · [Repo structure](#repo-structure) · [Workflow](#workflow-in-6-steps) · [Grading methods](#grading-methods) · [Sources](#data-sources-e-commerce)

## Setup

1. Install Python 3.11 or newer and [Ollama](https://ollama.com). For the engine `promptfoo`, also install Node.js.
2. Install the Python packages. The notebooks also need `pandas` and `ipykernel`.

   ```powershell
   python -m pip install -r requirements.txt
   ```

3. Load the two models. One writes the answers, the other one grades them.

   ```powershell
   ollama pull gemma4:e4b
   ollama pull qwen3.5
   ```

4. In every new terminal, go to the repo root and tell Python where the program is:

   ```powershell
   $env:PYTHONPATH = "src"
   ```

If several Python versions are installed on Windows, choose one, e.g. `py -3.14` instead of `python`.

## Guide

**1. Try it with a few questions.**

```powershell
python -m prompt_eval run --limit 5
```

**2. Read the report** in `results/<use case>/<date>_<prompt version>/report.md`. "Must change" lists failed must-pass checks, "Can change" lists quality and information. Judge verdicts can be wrong, so look at the examples before you change anything. All details are in `answers.json` and `grades.json` next to it.

**3. Run all questions** and keep the result as the reference for later versions.

```powershell
python -m prompt_eval run
python -m prompt_eval baseline
```

**4. Improve the prompt.** Copy `v1.txt` to `v2.txt`, change the copy and set `prompt:` in the use case file to the new version. Never overwrite an old version.

**5. Run again and compare.**

```powershell
python -m prompt_eval run
python -m prompt_eval compare --judge
python -m prompt_eval gate
```

If the gate says `PASSED`, `python -m prompt_eval baseline` makes the new version the reference.

**6. Keep important failures** as extra test cases.

```powershell
python -m prompt_eval regressions
python -m prompt_eval regressions --add return_day_15
```

### All commands

| Command | What it does |
|---|---|
| `run [--limit N]` | Create answers, grade them, write the report |
| `grade [RUN]` | Grade saved answers again, e.g. after changing a grader |
| `compare [OLD NEW] [--judge]` | Show what changed. With `--judge`, the judge also picks the better answers |
| `gate [RUN]` | Check a run against the baseline and the rules in `config.yaml` |
| `baseline [RUN] [--force]` | Make a run the new reference. `--force` skips the gate, e.g. after a model change |
| `regressions [RUN] [--add ID ...]` | Show failed cases and keep the chosen ones |

`RUN` is the folder of a run. Without it, the latest run is used. Every command accepts `--config FILE` for another use case.

### Use it in a pipeline

The exit code tells a pipeline whether to continue: `0` = passed, `1` = a must-pass check or the gate failed, `2` = the run itself failed, e.g. because of a wrong setting.

Or call it from Python:

```python
from prompt_eval import run_evaluation

result = run_evaluation("src/configs/support.yaml", limit=5)
failed = [grade for grade in result.grades if grade.must_pass and grade.passed is False]
```

## Settings

| File | Contains |
|---|---|
| `config.yaml` | What all use cases share: active use case, both models, engine, repeats, limits, gate rules |
| `src/configs/<use case>.yaml` | What belongs to one use case: datasets, prompt version, context files, active graders, hints, critical cases |

If a value is in both files, the use case wins. `--limit` on the command line beats both.

`run: engine` in `config.yaml` chooses who asks the models:

- `python`: our own code asks Ollama directly
- `promptfoo`: the same prompts go through promptfoo. The results can also be opened with `npx promptfoo@0.126.0 view`

Prompts, graders and report are the same for both.

## Add your own use case

**1. Dataset.** YAML, JSON, JSONL or CSV with one entry per question. Only the question is required:

| Field | Meaning |
|---|---|
| `question` | Goes to the model |
| `id` | Name of the case. Without it, the row number is used |
| `expected` | What a good answer must contain. Checked strictly |
| `reference` | Sample answer from the dataset. Loaded, but not used for grading yet |
| `context` | List of columns with extra values for the prompt, e.g. the date |

**2. Prompt**, e.g. `src/prompts/product_qa/v1.txt`:

```text
You answer questions about the products of an online shop.

<question>
{{ question }}
</question>
```

**3. Rubric** with the yes/no questions for the judge, e.g. `src/data/product_qa/rubric.yaml`:

```yaml
must_pass:
  - id: correct_language
    question: Is the answer written in the language of the question?
quality:
  - id: addresses_request
    question: Does the answer address the actual question?
```

**4. Judge prompt**, e.g. `src/prompts/judge/product_qa_v1.txt`. The existing `yes_no_v1.txt` expects shop rules and a date. The gaps `message`, `answer`, `expected` and `question` (the rubric question) are always filled:

```text
A customer asked: {{ message }}

The bot answered: {{ answer }}

{{ question }}

Give a short reason in English first. Then set "passed" to true for yes or false for no.
```

**5. Use case file**, e.g. `src/configs/product_qa.yaml`. The mapping says which column belongs to which field:

```yaml
name: product_qa

datasets:
  - file: src/data/product_qa/questions.csv
    fields: {question: question_text, reference: answer_text}

prompt: src/prompts/product_qa/v1.txt

grading:
  code:
    max_length:
    max_seconds:
  judge:
    prompt: src/prompts/judge/product_qa_v1.txt
    rubric: src/data/product_qa/rubric.yaml
    criteria:
      correct_language:
      addresses_request:
    expectations: true
```

**6. Start it** with `--config src/configs/product_qa.yaml`, or set it as `usecase` in `config.yaml`.

A new code grader is a small class in `src/prompt_eval/grading/code_graders.py`. Add it to the list `CODE_GRADERS` there and to `grading: code` of the use case.

## Architecture

Each folder in `src/prompt_eval` has one task. `evaluation.py` connects them.

```mermaid
flowchart TD
    CLI["Command line or Python import"] --> EV["evaluation.py"]
    EV --> SET["settings: read and check the config"]
    EV --> DS["dataset: load test cases"]
    EV --> AN["answering: build prompts, collect answers"]
    EV --> GR["grading: code graders and judge"]
    EV --> RE["reporting: save the run, write the report"]
    CLI --> REL["release: compare, gate, baseline, regressions"]
    AN --> M["Interface Model"]
    GR --> M
    REL --> M
    M --> O["OllamaModel"]
    M --> PF["PromptfooModel"]
    O --> OL["Ollama, local"]
    PF --> OL
```

Two interfaces keep the parts swappable:

| Interface | Task | Implementations |
|---|---|---|
| `Model` in `models/base.py` | `run`: prompts in, replies out | `OllamaModel`, `PromptfooModel` |
| `Grader` in `grading/grade.py` | `grade`: answer in, verdicts out | code graders, judge graders |

The reasons behind these decisions are in [docs/adr](docs/adr).

Technical details:

| Document | Content |
|---|---|
| [architecture.md](docs/technical/architecture.md) | Modules, interfaces, what happens in a run, errors |
| [configuration.md](docs/technical/configuration.md) | Every setting and which value wins |
| [file-formats.md](docs/technical/file-formats.md) | Datasets, rubric, run files, baseline, regressions |
| [grading.md](docs/technical/grading.md) | How each grader decides and its weaknesses |
| [gate.md](docs/technical/gate.md) | How comparison and gate calculate, with an example |
| [extending.md](docs/technical/extending.md) | New grader, engine or dataset format |

## Data flow

```mermaid
flowchart TD
    D["Dataset"] --> C["Cases"]
    P["Prompt version and context files"] --> Q["Finished prompts"]
    C --> Q
    Q --> M["Answer model"]
    M --> A["answers.json"]
    A --> CG["Code graders"]
    A --> J["Judge model"]
    R["Rubric and expectations"] --> J
    CG --> G["grades.json"]
    J --> G
    G --> RP["report.md"]
    G --> CMP["compare and gate"]
    B["Baseline"] --> CMP
    G -->|"a human picks failures"| REG["Regressions"]
```

- The answers are saved **before** grading starts. A crash does not lose them, and `grade` can use them again.
- The answer model never sees `expected` or `reference`.
- A failed model call does not stop the run. It is listed in the report.
- The baseline contains only verdicts, no texts from the dataset.
- Prompts and answers stay on this computer, because both models run locally.

## Tests

The tests check the program and the files of the use cases. They use fake models, so Ollama is not needed. They say nothing about the quality of a prompt.

```powershell
python -m pip install -r requirements.txt -r requirements-dev.txt
python -m ruff check .
python -m pytest
python -m pip_audit -r requirements.txt -r requirements-dev.txt
```

| Check | Finds |
|---|---|
| `ruff` | Unclean code, missing docstrings, risky code |
| `pytest` | Broken logic, wrong settings, dataset and prompt files that do not fit together |
| `pip-audit` | Packages with known vulnerabilities |

GitHub runs all of them for every push and pull request, and also checks that the program starts.

## Repo structure

```
LLM-Prompt-Evaluator-Pipeline/
├── README.md
├── config.yaml                       # central settings: use case, models, engine, limits, gate
├── requirements.txt                  # packages for the program
├── requirements-dev.txt              # packages for linter and tests
├── pyproject.toml                    # settings for linter and tests
├── .github/workflows/tests.yml       # linter and tests on GitHub
├── tests/                            # tests of the program, without a real model
├── docs/
│   ├── adr/                          # why we decided things the way we did
│   └── technical/                    # how it works in detail
├── results/                          # run outputs + reports (gitignored)
│
└── src/
    ├── configs/                      # one file per use case: datasets, prompt, active graders
    ├── prompts/                      # Step 1: prompt versions, never overwrite old ones (also for the judge)
    ├── context/                      # domain knowledge passed to the prompt as a fixed variable
    ├── data/                         # Step 2: test data and rubric
    ├── prompt_eval/                  # Steps 3 to 6: the program
    │   ├── settings/                 #   config.yaml and use case files
    │   ├── dataset/                  #   load test cases
    │   ├── models/                   #   interface Model: Ollama or promptfoo
    │   ├── answering/                #   Step 3: prompts and answers
    │   ├── grading/                  #   Step 4: code graders and judge
    │   ├── reporting/                #   save runs, write the report
    │   └── release/                  #   Steps 5 and 6: compare, gate, baseline, regressions
    ├── baselines/                    # saved reference scores (created by "baseline", committed)
    └── notebooks/                    # the same ideas step by step, for learning
```

## Workflow in 6 steps

| # | Step | What happens |
|---|---|---|
| 1 | Draft a prompt | New version as a new file |
| 2 | Create data and criteria | Golden + edge cases, rubric, critical categories |
| 3 | Run through the model | Fixed model, temperature 0, optional repeats, save the settings with the answers |
| 4 | Grade | Code graders and judge. Still open: calibrate the judge once against your own labels |
| 5 | Compare and gate | Against the baseline, per grader and per case, with tolerance. Critical cases must not newly fail |
| 6 | Change and repeat | Chosen failures into regressions, winner becomes baseline |

---

## Grading methods

Status: *available* works today, *planned* does not exist yet.

| Method | Measures | Strength | Weakness | Status |
|---|---|---|---|---|
| Rules (regex, expected prices) | Clear violations | Cheap, stable | Pattern only | available |
| Metrics (length, time) | Answer shape and speed | Objective | Says nothing about quality | available |
| Metrics (tokens, cost) | Effort per answer | Objective | Says nothing about quality | planned |
| Number grounding | Invented values | Deterministic factuality | Numbers only | available |
| Judge, binary rubric | Criteria met yes/no | Flexible, explainable | Judge can be wrong | available |
| Judge, scale 1-10 | Degree of quality | Finer differences | Noisy, tends to favour longer answers | available, information only |
| Pairwise A/B | Which version is better | More robust than absolute scores | Relative only, double cost | available: `compare --judge` |
| Consistency across repeats | Unstable cases | Exposes randomness | Needs several runs | available: `repeats` |
| Human calibration | How far to trust the judge | Makes scores credible | Manual work (about 20-30 cases) | planned |
| Reference overlap (informational only) | Similarity to a sample answer | Quick signal | Punishes good answers phrased differently, never use as pass criterion | planned |

## Data sources (e-commerce)

| Purpose | Source |
|---|---|
| Support Q&A | Bitext Customer Support (Hugging Face `bitext/Bitext-customer-support-llm-chatbot-training-dataset`) |
| Product questions | Amazon Question/Answer Data (UCSD, per category `qa_*.json.gz`) plus product metadata (`meta_*.json.gz`) |

Answers from these sources are references only. Grading is rubric-based. Check licences before redistributing (Bitext: CDLA-Sharing-1.0).

## Prompting sources

| Technique | Source |
|---|---|
| Role | [Anthropic: Prompting best practices](https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/claude-prompting-best-practices), "Give Claude a role" |
| Clear instructions | same guide, "Be clear and direct" |
| XML tags (`<...>`) | same guide, "Structure prompts with XML tags" |
| Customer message last | same guide, "Long context prompting" |
| Examples (from v2) | same guide, "Use examples effectively" |
