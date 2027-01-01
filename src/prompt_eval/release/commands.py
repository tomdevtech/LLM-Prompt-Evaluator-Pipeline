"""Command line for everything after a run.

Exit codes for pipelines: 0 = passed, 1 = gate failed, 2 = not comparable or wrong input.
"""

import argparse
from dataclasses import replace
from pathlib import Path

from prompt_eval.evaluation import all_runs, latest_runs, save_graded
from prompt_eval.grading.graders.human_graders import HumanGrader
from prompt_eval.grading.grading import Grading
from prompt_eval.labels.agreement import Agreement
from prompt_eval.metrics.base import metrics
from prompt_eval.metrics.overview import Overview
from prompt_eval.release.compare import Comparison
from prompt_eval.release.gate import Gate, GateRules
from prompt_eval.release.pairwise import PairwiseJudge
from prompt_eval.release.regressions import RegressionFile
from prompt_eval.release.scorecard import Scorecard
from prompt_eval.reporting.run_result import RunResult
from prompt_eval.settings.config import EvalConfig


def add_commands(commands: argparse._SubParsersAction, shared: argparse.ArgumentParser) -> None:
    """Add all commands that use saved runs to the main parser.

    Args:
        commands: The commands of `python -m prompt_eval`.
        shared: The options that all commands have.
    """
    compare = commands.add_parser("compare", parents=[shared], help="what changed between two runs?")
    compare.add_argument("runs", type=Path, nargs="*", help="old and new run, default: the two latest")
    compare.add_argument("--judge", action="store_true", help="also let the judge choose the better answers")
    compare.set_defaults(run=lambda args: compare_runs(EvalConfig.load(args.config), args.runs, args.judge))

    gate = commands.add_parser("gate", parents=[shared], help="is the run good enough compared with the baseline?")
    gate.add_argument("folder", type=Path, nargs="?", help="default: the latest run")
    gate.set_defaults(run=lambda args: check_gate(*_config_and_run(args)))

    baseline = commands.add_parser("baseline", parents=[shared], help="make a run the new baseline")
    baseline.add_argument("folder", type=Path, nargs="?", help="default: the latest run")
    baseline.add_argument("--force", action="store_true", help="skip the gate, e.g. after a model change")
    baseline.set_defaults(run=lambda args: set_baseline(*_config_and_run(args), args.force))

    regressions = commands.add_parser("regressions", parents=[shared], help="show failed cases and keep chosen ones")
    regressions.add_argument("folder", type=Path, nargs="?", help="default: the latest run")
    regressions.add_argument("--add", nargs="+", metavar="ID", default=[], help="cases to keep")
    regressions.set_defaults(run=lambda args: keep_failures(*_config_and_run(args), args.add))

    numbers = commands.add_parser("metrics", parents=[shared], help="all prompt versions in one table")
    numbers.add_argument("--all", action="store_true", help="every run, not only one per version")
    numbers.set_defaults(run=lambda args: show_metrics(EvalConfig.load(args.config), args.all))

    label = commands.add_parser("label", parents=[shared], help="collect answers that you grade yourself")
    label.add_argument("folder", type=Path, nargs="?", help="default: the latest run")
    label.add_argument("--count", type=int, default=20, help="how many answers, default: 20")
    label.set_defaults(run=lambda args: collect_labels(*_config_and_run(args), args.count))

    agreement = commands.add_parser("agreement", parents=[shared], help="do the checks agree with your labels?")
    agreement.add_argument("folder", type=Path, nargs="?", help="default: the latest run")
    agreement.set_defaults(run=lambda args: check_agreement(*_config_and_run(args)))


def _config_and_run(args: argparse.Namespace) -> tuple[EvalConfig, Path]:
    """Load the settings and find the run."""
    config = EvalConfig.load(args.config)
    folder = args.folder or latest_runs(config)[-1]
    print("Run:", folder)
    return config, folder


def compare_runs(config: EvalConfig, folders: list[Path], judge: bool) -> int:
    """Print the changes between two runs.

    Args:
        config: The settings of the use case.
        folders: Old and new run, empty for the two latest.
        judge: Also let the judge choose the better answers.

    Returns:
        The exit code, always 0.

    Raises:
        ValueError: If the number of runs is wrong or they are not comparable.
    """
    if len(folders) not in (0, 2):
        raise ValueError("compare needs two runs, or none for the two latest")
    old, new = (RunResult.load(folder) for folder in folders or latest_runs(config, 2))
    print(Comparison(Scorecard.from_run(old), Scorecard.from_run(new)).to_text())
    if judge:
        print("\nWhich answers are better?")
        print(PairwiseJudge.to_text(PairwiseJudge.from_config(config).compare(old, new)))
    return 0


def check_gate(config: EvalConfig, run_folder: Path) -> int:
    """Compare a run with the baseline and apply the rules.

    Args:
        config: The settings of the use case.
        run_folder: The folder of the run.

    Returns:
        The exit code: 0 if the gate is passed, otherwise 1.

    Raises:
        ValueError: If there is no baseline or the runs are not comparable.
    """
    if config.baseline is None:
        raise ValueError(f"{config.name}: the setting 'baseline' is missing")
    if not config.baseline.exists():
        raise ValueError("no baseline yet, create it with: python -m prompt_eval baseline")
    comparison = Comparison(Scorecard.load(config.baseline), Scorecard.from_run(RunResult.load(run_folder)))
    print(comparison.to_text())
    broken = Gate(GateRules.from_config(config.gate)).check(comparison)
    print("\nGate:", "FAILED" if broken else "PASSED")
    for rule in broken:
        print("-", rule)
    return 1 if broken else 0


def set_baseline(config: EvalConfig, run_folder: Path, force: bool) -> int:
    """Save the run as baseline. An existing baseline is only replaced if the gate is passed.

    Args:
        config: The settings of the use case.
        run_folder: The folder of the run.
        force: Skip the gate.

    Returns:
        The exit code: 0 if the baseline was saved, otherwise 1.

    Raises:
        ValueError: If the config names no baseline file or the runs are not comparable.
    """
    if config.baseline is None:
        raise ValueError(f"{config.name}: the setting 'baseline' is missing")
    if config.baseline.exists() and not force and check_gate(config, run_folder) != 0:
        return 1
    Scorecard.from_run(RunResult.load(run_folder)).save(config.baseline)
    print(f"\nNew baseline: {config.baseline}. Commit it to make it official.")
    return 0


def keep_failures(config: EvalConfig, run_folder: Path, chosen: list[str]) -> int:
    """List the failed cases, or save the chosen ones as regressions.

    Only cases chosen by a human are saved, because graders can be wrong.

    Args:
        config: The settings of the use case.
        run_folder: The folder of the run.
        chosen: Ids of the cases to keep, empty to list all failed cases.

    Returns:
        The exit code, always 0.

    Raises:
        ValueError: If a chosen case did not fail or the config names no file.
    """
    run = RunResult.load(run_folder)
    failed: dict[str, list[str]] = {}
    for grade in run.grades:
        if grade.passed is False and grade.must_pass:
            failed.setdefault(grade.case_id, []).append(f"{grade.grader}: {grade.reason[:150]}")
    if not chosen:
        for case_id, reasons in failed.items():
            print(case_id, *reasons, sep="\n  - ")
        print(f"\n{len(failed)} failed cases. Keep some with --add ID ID")
        return 0
    if wrong := set(chosen) - set(failed):
        raise ValueError(f"these cases did not fail in this run: {sorted(wrong)}")
    if "file" not in config.regressions:
        raise ValueError("the config needs 'regressions' with a 'file'")
    cases = {answer.case.id: answer.case for answer in run.answers}
    added = RegressionFile(**config.regressions).add([cases[case_id] for case_id in dict.fromkeys(chosen)])
    print(f"Added {len(added)} cases to {config.regressions['file']}")
    return 0


def show_metrics(config: EvalConfig, every_run: bool) -> int:
    """Print the metrics of all prompt versions.

    Args:
        config: The settings of the use case.
        every_run: Show every run instead of one per version.

    Returns:
        The exit code, always 0.

    Raises:
        ValueError: If a metric is unknown or there is no saved run.
    """
    active = [metrics.get(name)() for name in config.metrics]
    latest_runs(config)  # a clear error if there are none
    runs = [RunResult.load(folder) for folder in all_runs(config)]
    print(Overview(runs if every_run else Overview.best_runs(runs), active).to_text())
    return 0


def _human_grader(config: EvalConfig) -> HumanGrader:
    """Find the grader with the labels in the config."""
    graders = [g for g in Grading.create_graders(config, "human") if isinstance(g, HumanGrader)]
    if not graders:
        raise ValueError("the config needs 'labels' with a 'file' in 'grading.human'")
    return graders[0]


def collect_labels(config: EvalConfig, run_folder: Path, count: int) -> int:
    """Write answers into the label file, so that a human can grade them.

    Args:
        config: The settings of the use case.
        run_folder: The folder of the run.
        count: How many answers to add.

    Returns:
        The exit code, always 0.

    Raises:
        ValueError: If the config names no label file or the count is too small.
    """
    if count < 1:
        raise ValueError("--count must be at least 1")
    labels = _human_grader(config).file
    added = labels.add(RunResult.load(run_folder), count)
    print(f"Added {added} answers to {labels.file}. Write yes or no behind every 'passed', then start 'agreement'.")
    return 0


def check_agreement(config: EvalConfig, run_folder: Path) -> int:
    """Add the human labels to a run and compare the checks with them. No model is asked.

    Args:
        config: The settings of the use case.
        run_folder: The folder of the run.

    Returns:
        The exit code, always 0.

    Raises:
        ValueError: If no answer of this run has a label.
    """
    run = RunResult.load(run_folder)
    labels = Grading([_human_grader(config)]).run([answer for answer in run.answers if not answer.error])
    if not labels:
        raise ValueError("no answer of this run has a label yet, start with: python -m prompt_eval label")
    run = replace(run, grades=[grade for grade in run.grades if grade.method != "human"] + labels)
    save_graded(run, config, run_folder)
    print(Agreement(run).to_text())
    return 0
