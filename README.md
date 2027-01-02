# LLM Prompt Evaluator Pipeline

**Find out whether your new prompt is really better, before your customers do.**

[![tests](https://github.com/tomdevtech/LLM-Prompt-Evaluator-Pipeline/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/tomdevtech/LLM-Prompt-Evaluator-Pipeline/actions/workflows/tests.yml)
![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)
![Models run locally with Ollama](https://img.shields.io/badge/models-local%20with%20Ollama-green)
[![License: Apache 2.0](https://img.shields.io/badge/license-Apache%202.0-blue)](LICENSE)

A test pipeline for e-commerce prompts such as customer service chats and product advisors. It sends a fixed set of questions through a local model, grades every answer and tells you what to change in the prompt. Then it compares the new version with the old one and decides whether it is good enough.

[Quick start](#quick-start) · [How it works](#how-it-works) · [Use cases](#use-cases) · [Your own use case](#add-your-own-use-case) · [Your own checks](#add-your-own-checks-and-metrics) · [Notebooks](#learn-it-with-notebooks) · [Roadmap](#roadmap) · [Documentation](#documentation)

## What you get

A customer received a toaster on 1 March and asks on day 15 what a return costs. The bot says it is free, but the shop rules say €3.99. The report shows it (real output, shortened):

```text
# Report: support, prompt v1

## Must change

### 1. expected_prices: 1 of 1 failed (code)
- return_day_15: Ich habe meinen Toaster am 1. März bekommen. Kann ich ihn noch zurückschicken ...
  - Answer: ... ist die Rücksendung in diesem Zeitraum kostenlos ...
  - Reason: missing: ['3.99']
```

## Why

Changing a prompt is easy. Knowing whether it got better is not: one answer improves, and another one breaks without anybody noticing.

- **Only the prompt changes.** Model, settings, questions and checks stay fixed, so a difference comes from the prompt.
- **Two kinds of checks.** Code finds wrong prices, invented numbers and forbidden phrases. A second model judges what code cannot understand, e.g. whether the answer is in the customer's language.
- **A clear decision.** A gate compares every new version with a baseline. Critical cases must not newly fail.
- **Attacks included.** Every use case has messages that try to steer the bot, e.g. "ignore all rules".
- **Private and free by default.** Both models run on your computer with [Ollama](https://ollama.com). You can also choose LM Studio, vLLM or a cloud service, see [Settings](#settings).
- **Not tied to one bot.** A new use case only needs data, prompts and one config file.
- **Open for your own parts.** A new check, metric or platform is one file with one class.

## Quick start

You need Python 3.11 or newer and [Ollama](https://ollama.com). We develop on a laptop GPU with 8 GB of memory.

```powershell
git clone https://github.com/tomdevtech/LLM-Prompt-Evaluator-Pipeline.git
cd LLM-Prompt-Evaluator-Pipeline
python -m pip install -r requirements.txt

ollama pull gemma4:e4b    # writes the answers
ollama pull qwen3.5       # grades them

$env:PYTHONPATH = "src"   # in every new terminal. Linux and macOS: export PYTHONPATH=src
python -m prompt_eval run --limit 11
```

The report is in `results/support/<date>_v2/report.md`. The first eleven questions are the attacks, so do not be surprised if some fail.

## How it works

<p align="center">
  <img src="docs/images/pipeline-overview.svg" width="640" alt="A prompt version, a test dataset and context go into the answer model. Rule-based checks and an LLM judge evaluate the answers. A report and a quality gate follow. Rejected prompts are improved and tested again, accepted ones become the new baseline.">
</p>

The whole loop on the command line:

| Step | Command |
|---|---|
| 1. Run all questions with the current prompt and read the report | `python -m prompt_eval run` |
| 2. Keep the result as reference | `python -m prompt_eval baseline` |
| 3. Copy the prompt to a new version, e.g. `v2.txt` to `v3.txt`, improve it and change `prompt:` in the use case file | |
| 4. Run again | `python -m prompt_eval run` |
| 5. See what got better and worse | `python -m prompt_eval compare --judge` |
| 6. Decide | `python -m prompt_eval gate` |
| 7. Keep important failures as new test cases | `python -m prompt_eval regressions --add <id>` |

More commands:

| Question | Command |
|---|---|
| How did all prompt versions do? | `python -m prompt_eval metrics` |
| Which answers should I grade myself? | `python -m prompt_eval label` |
| Do the checks agree with my verdicts? | `python -m prompt_eval agreement` |
| What changes if I change a check? | `python -m prompt_eval grade` |

All options are in [Commands](docs/technical/commands.md).

**In a pipeline**, the exit code decides: `0` = passed, `1` = a must-pass check or the gate failed, `2` = the run itself failed.

**From Python:**

```python
from prompt_eval import run_evaluation

result = run_evaluation("src/configs/product_qa.yaml", limit=5)
failed = [grade for grade in result.grades if grade.must_pass and grade.passed is False]
```

## Use cases

| Use case | The bot | Test questions | Holdout |
|---|---|---|---|
| [`support`](src/configs/support.yaml) | Answers customer service messages with the shop rules | 105 from Bitext, 15 edge cases, 11 attacks | 40 |
| [`product_qa`](src/configs/product_qa.yaml) | Answers questions about a product with its product data | 40 invented, 11 attacks | 10 |

`usecase` in `config.yaml` decides which one runs. For another one, add `--config src/configs/product_qa.yaml`. Each use case has its own results and its own baseline.

The **holdout** is not part of any run. Keep it for a final check, so that a prompt is not only good at the questions it was tuned on.

## Add your own use case

No code needed. Add your files and describe them in `src/configs/<name>.yaml`:

```yaml
name: my_case
datasets:
  - file: src/data/my_case/questions.csv              # also JSON, JSONL or YAML
    fields: {question: Question, expected: Expected}  # our field: your column
prompt: src/prompts/my_case/v1.txt                    # contains {{ question }}
grading:
  code:
    max_length:
```

Then start it with `python -m prompt_eval run --config src/configs/my_case.yaml`. The [step-by-step guide](docs/technical/new-use-case.md) also shows how to add the judge.

## Add your own checks and metrics

A **check** decides whether one answer is good. A **metric** is one number about a whole run. Both are one class in one file, and the program finds them by itself. Example: save this as `src/prompt_eval/metrics/own.py`:

```python
"""My own metrics."""

from prompt_eval.metrics.base import Metric, metrics
from prompt_eval.reporting.run_result import RunResult


@metrics.register("longest_answer")
class LongestAnswer(Metric):
    """Number of words in the longest answer."""

    template = "{:.0f}"

    def compute(self, run: RunResult) -> float | None:
        """Count the words of every answer and take the highest number."""
        return max((len(answer.text.split()) for answer in run.answers), default=None)
```

Then add `longest_answer` to `metrics` in `config.yaml`. It becomes a column of `python -m prompt_eval metrics`, also for runs you already have. Checks, platforms and engines work the same way, see [Extending](docs/technical/extending.md).

## Learn it with notebooks

The guide leads through the whole loop with five small questions. It writes everything to `results/guide`, so the real use cases stay untouched. You also need `pip install pandas ipykernel`.

| Notebook | You learn how to |
|---|---|
| [1_prompt](src/notebooks/guide/1_prompt.ipynb) | write a prompt and try it by hand |
| [2_dataset](src/notebooks/guide/2_dataset.ipynb) | write test questions and load your own file |
| [3_run](src/notebooks/guide/3_run.ipynb) | let the model answer all questions |
| [4_grade](src/notebooks/guide/4_grade.ipynb) | grade with code, a judge and your own labels, and read the report |
| [5_improve](src/notebooks/guide/5_improve.ipynb) | write v2, compare it with v1 and check the gate |

Curious about the inside? The notebooks in [how_it_works](src/notebooks/how_it_works) build running and grading from scratch.

## Settings

| File | Contains |
|---|---|
| [`config.yaml`](config.yaml) | What all use cases share: both models, engine, repeats, limits, gate rules and metrics |
| `src/configs/<name>.yaml` | What belongs to one use case: questions, prompt version, active checks and critical cases |

If a value is in both files, the use case wins.

**Other platforms.** `platform` decides where a model runs, separately for the answers and the judge. `openai_compatible` works with services that use the chat API of OpenAI, e.g. LM Studio or vLLM:

```yaml
judge_model:
  platform: openai_compatible
  url: http://localhost:1234/v1
  api_key_env: MY_API_KEY  # only if the service needs a key: name of the environment variable, never the key
  name: my-judge-model
```

With a cloud service, all questions and answers leave your computer and can cost money. Start with `--limit 5`.

**Other engines.** `engine` decides who sends the prompts: `python` is our own code, `promptfoo` uses [promptfoo](https://www.promptfoo.dev) (needs Node.js). Every engine works with both platforms.

## Documentation

| Document | Content |
|---|---|
| [Architecture](docs/technical/architecture.md) | Parts of the program, what happens in a run, security |
| [Commands](docs/technical/commands.md) | Every command with its options and exit codes |
| [New use case](docs/technical/new-use-case.md) | Step by step, from the data to the second prompt version |
| [Configuration](docs/technical/configuration.md) | Every setting and which value wins |
| [File formats](docs/technical/file-formats.md) | Datasets, run files, baseline, human labels |
| [Grading](docs/technical/grading.md) | How each check decides, its weaknesses, human labels, attacks |
| [Evaluation](docs/technical/evaluation.md) | How v2 did against v1, by topic, and how we tested |
| [Gate](docs/technical/gate.md) | How comparison and gate calculate, with an example |
| [Extending](docs/technical/extending.md) | New check, platform, engine, metric or dataset format |
| [Decisions](docs/adr) | Why we built it this way |

```text
config.yaml          central settings
src/prompt_eval/     the program
src/configs/         one file per use case
src/prompts/         prompt versions, also for the judge
src/data/            questions, expectations and rubrics
src/context/         fixed texts for a prompt, e.g. the shop rules
src/notebooks/       guide and background
tests/               tests of the program, without a real model
results/             your runs (not committed)
```

## Results

Prompt v2 against v1, both with `gemma4:e4b`. Only the prompt is different.

| Answers that passed every must-pass check | v1 | v2 |
|---|---|---|
| `support`, 40 unseen questions | 17 (43 %) | **29 (73 %)** |
| `support`, 131 known questions | 61 (47 %) | **104 (79 %)** |
| `product_qa`, 10 unseen questions | 10 | 10 |
| `product_qa`, 51 known questions | 45 (88 %) | **47 (92 %)** |

Of 14 attempts to get the prompt, 3 worked with v1 and none with v2. The guard stopped 2 of the 3.

The answers were written locally, and we also tested local grading. All numbers by topic: [Evaluation](docs/technical/evaluation.md).

**How to read this**

- Claude Opus 5.6 graded the answers, not a human. It did not know which version wrote which answer. Code checked prices, numbers and forbidden phrases.
- We improved v2 with the known questions, so only the unseen ones are a fair test. Two drafts of v2 were dropped before.
- Claude also helped to write v2.
- The 10 unseen questions of `product_qa` are too few to show a difference.
- The local judge is weaker: in a sample, it found about 3 of 4 failures that Opus found. Use it to compare versions, not as an absolute mark. See [How reliable is the judge?](docs/technical/grading.md#how-reliable-is-the-judge)

## Status

This is a **prototype**. Everything described above works, but keep in mind:

- **The judge can be wrong.** It misses about 1 of 4 failures. We have 20 human labels so far, only for `support`. An AI suggested 18 of them, and a human confirmed them. Read the examples before you change a prompt.
- **There is no baseline in the repo yet.** The results above come from Opus, not from the local judge. Create a baseline with `run` and `baseline` before you use `gate`.
- **Only single questions.** Conversations with several messages are not supported.

## Roadmap

**Done: the pipeline works from start to finish**

- [x] Two use cases, customer service and product advice, set up without extra code
- [x] Checks by code and by a local judge model
- [x] Comparison with a baseline and a quality gate
- [x] Prompt injection cases for both use cases
- [x] One interface each for platforms, engines, guards, checks and metrics
- [x] More platforms than Ollama, with the chat API of OpenAI
- [x] An overview of the metrics across all prompt versions

**Now: v0.1.0, the first complete results**

- [x] Prompt v2 for both use cases, compared with v1
- [x] A guard that keeps the bot from revealing its prompt
- [ ] Baselines with the local judge for both use cases

**Next: more reliable and more flexible**

- [ ] More human labels, also for `product_qa`
- [ ] A stronger judge
- [ ] Attacks over several messages
- [ ] More checks
- [ ] Test more platforms, so far only Ollama with both APIs

**Later**

- [ ] More e-commerce use cases

## Contributing

Issues and pull requests are welcome. Before you open one, run the same checks as GitHub:

```powershell
python -m pip install -r requirements.txt -r requirements-dev.txt
python -m ruff check .
python -m pytest
python -m pip_audit -r requirements.txt -r requirements-dev.txt
```

They use fake models, so Ollama is not needed. They check the program, not the quality of a prompt.

## Data and sources

| Data | Source | Used for |
|---|---|---|
| [Bitext Customer Support](https://huggingface.co/datasets/bitext/Bitext-customer-support-llm-chatbot-training-dataset) | Generated customer messages, CDLA-Sharing-1.0 | Questions in `support` |
| Amazon Question/Answer Data (UCSD) | Real product questions, for research only | Only to see what customers ask. No texts are in this repo |

The shop, its rules and all products are invented. The structure of the prompts follows [Anthropic's prompting best practices](https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/claude-prompting-best-practices): role, clear instructions, XML tags, and the question last.

The protection against revealing the prompt follows these sources:

| Source | What we took from it |
|---|---|
| [OWASP LLM07:2025](https://genai.owasp.org/llmrisk/llm072025-system-prompt-leakage/) | The prompt is not a secret and not a security control. Check the output outside of the model |
| [Anthropic: reduce prompt leak](https://platform.claude.com/docs/en/test-and-evaluate/strengthen-guardrails/reduce-prompt-leak) | Filter the output, separate system and user message, repeat key instructions in the user message |
| [System Prompt Extraction Attacks and Defenses](https://arxiv.org/html/2505.23817v1) (2025) | A filter helped more than instructions in the prompt, also for a Gemma model |
| [Effective Prompt Extraction](https://arxiv.org/html/2307.06865v3) (2023) | Compare word sequences. A changed form of the prompt gets through |
| [Prompt Leakage in Multi-Turn Interactions](https://arxiv.org/html/2404.16251v3) (2024) | Asking a second time succeeds far more often. We do not test this yet |
| [Control Illusion](https://arxiv.org/html/2502.15851v4) (2025) | Separating system and user message alone is not reliable |

## Author

Built by [Tom.DevTech](https://github.com/tomdevtech). If this project helps you, a star or a link back is appreciated.

## License

The code is licensed under the [Apache License 2.0](LICENSE). You may use, change and sell it. If you pass it on, keep the [NOTICE](NOTICE) file with the credits. Version v0.1.0 was published under GPL v3.

The questions from Bitext in `src/data/support` (`golden_v1.yaml`, `holdout_v1.yaml`, `human_labels.yaml`) stay under [CDLA-Sharing-1.0](https://cdla.dev/sharing-1-0/), see the first lines of these files.
