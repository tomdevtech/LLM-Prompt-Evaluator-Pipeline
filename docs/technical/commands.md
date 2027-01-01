# Commands

Start every command from the repo root. In every new terminal, set the path first:

```powershell
$env:PYTHONPATH = "src"   # Linux and macOS: export PYTHONPATH=src
python -m prompt_eval <command>
```

`--config <file>` chooses another use case than `usecase` in `config.yaml`. It works with every command.

## Overview

| Command | What it does | Asks a model |
|---|---|---|
| `run` | Creates answers, grades them and writes the report | yes, both |
| `grade [RUN]` | Grades saved answers again and replaces grades and report | only the judge |
| `compare [OLD NEW]` | Shows which cases got better or worse | only with `--judge` |
| `gate [RUN]` | Compares a run with the baseline and decides | no |
| `baseline [RUN]` | Makes a run the new baseline | no |
| `regressions [RUN]` | Lists failed cases and keeps chosen ones | no |
| `metrics` | Shows all prompt versions in one table | no |
| `label [RUN]` | Writes answers into a file, so that you can grade them | no |
| `agreement [RUN]` | Compares your verdicts with those of code and judge | no |

`RUN` is a folder in `results`, e.g. `results/support/2027-01-01_10-00-00_v1`. Without it, the latest run is used, and `compare` uses the two latest.

## Options

| Command | Option | Effect |
|---|---|---|
| `run` | `--limit N` | Only the first N questions. Good for a quick test |
| `compare` | `--judge` | The judge also chooses the better answers. Takes longer |
| `baseline` | `--force` | Skips the gate, e.g. after a change of model or checks |
| `regressions` | `--add ID ID` | Saves these failed cases as test cases |
| `metrics` | `--all` | Every run, not only one per prompt version |
| `label` | `--count N` | How many answers, default 20 |

`metrics` shows the run with the most answers of every version, so a quick test does not hide a full run. A `*` marks runs in which more than the prompt changed.

## Exit codes

| Code | Meaning |
|---|---|
| `0` | Everything passed, or the command only shows something |
| `1` | `run` and `grade`: a must-pass check failed. `gate` and `baseline`: the gate failed |
| `2` | Wrong settings, missing files, no answers, or the runs cannot be compared |
