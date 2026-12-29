"""Command line for steps 5 and 6.

Exit codes for pipelines: 0 = passed, 1 = gate failed, 2 = not comparable or wrong input.
"""

import argparse
from pathlib import Path

from prompt_eval.evaluation import latest_runs
from prompt_eval.release.compare import Comparison
from prompt_eval.release.gate import Gate, GateRules
from prompt_eval.release.pairwise import PairwiseJudge
from prompt_eval.release.regressions import RegressionFile
from prompt_eval.release.scorecard import Scorecard
from prompt_eval.reporting.run_result import RunResult
from prompt_eval.settings.config import EvalConfig


def add_commands(commands: argparse._SubParsersAction, shared: argparse.ArgumentParser) -> None:
    """Add the commands for steps 5 and 6 to the main parser.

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
