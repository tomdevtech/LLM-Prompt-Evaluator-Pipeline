"""Command line for steps 5 and 6.

Exit codes for pipelines: 0 = passed, 1 = gate failed, 2 = not comparable or wrong input.
"""

import argparse
from pathlib import Path

from prompt_eval.compare import Comparison
from prompt_eval.config import EvalConfig
from prompt_eval.gate import Gate, GateRules
from prompt_eval.regressions import RegressionFile
from prompt_eval.run_result import RunResult
from prompt_eval.scorecard import Scorecard


def add_commands(commands: argparse._SubParsersAction) -> None:
    """Add the commands to the main parser of `python -m prompt_eval`."""
    compare = commands.add_parser("compare", help="what changed between two runs?")
    compare.add_argument("old", type=Path, help="folder of the old run")
    compare.add_argument("new", type=Path, help="folder of the new run")
    compare.set_defaults(run=lambda args: compare_runs(args.old, args.new))

    gate = commands.add_parser("gate", help="is the run good enough compared with the baseline?")
    gate.add_argument("config", type=Path)
    gate.add_argument("run_folder", type=Path)
    gate.set_defaults(run=lambda args: check_gate(args.config, args.run_folder))

    baseline = commands.add_parser("baseline", help="make this run the new baseline")
    baseline.add_argument("config", type=Path)
    baseline.add_argument("run_folder", type=Path)
    baseline.add_argument("--force", action="store_true", help="skip the gate, e.g. after a model change")
    baseline.set_defaults(run=lambda args: set_baseline(args.config, args.run_folder, args.force))

    regressions = commands.add_parser("regressions", help="show failed cases and keep the chosen ones")
    regressions.add_argument("config", type=Path)
    regressions.add_argument("run_folder", type=Path)
    regressions.add_argument("--add", nargs="+", metavar="ID", default=[], help="cases to keep")
    regressions.set_defaults(run=lambda args: keep_failures(args.config, args.run_folder, args.add))


def compare_runs(old: Path, new: Path) -> int:
    """Print the changes between two runs."""
    print(Comparison(Scorecard.from_run(RunResult.load(old)), Scorecard.from_run(RunResult.load(new))).to_text())
    return 0


def check_gate(config_file: Path, run_folder: Path) -> int:
    """Compare a run with the baseline and apply the rules."""
    config = EvalConfig.load(config_file)
    if config.baseline is None:
        raise ValueError(f"{config_file}: the setting 'baseline' is missing")
    if not config.baseline.exists():
        raise ValueError(f"no baseline yet, create it with: python -m prompt_eval baseline {config_file} {run_folder}")
    comparison = Comparison(Scorecard.load(config.baseline), Scorecard.from_run(RunResult.load(run_folder)))
    print(comparison.to_text())
    broken = Gate(GateRules.from_config(config.gate)).check(comparison)
    print("\nGate:", "FAILED" if broken else "PASSED")
    for rule in broken:
        print("-", rule)
    return 1 if broken else 0


def set_baseline(config_file: Path, run_folder: Path, force: bool) -> int:
    """Save the run as baseline. An existing baseline is only replaced if the gate is passed."""
    config = EvalConfig.load(config_file)
    if config.baseline is None:
        raise ValueError(f"{config_file}: the setting 'baseline' is missing")
    if config.baseline.exists() and not force and check_gate(config_file, run_folder) != 0:
        return 1
    Scorecard.from_run(RunResult.load(run_folder)).save(config.baseline)
    print(f"\nNew baseline: {config.baseline}. Commit it to make it official.")
    return 0


def keep_failures(config_file: Path, run_folder: Path, chosen: list[str]) -> int:
    """List the failed cases. Only the ones chosen by a human are saved, because graders can be wrong."""
    config = EvalConfig.load(config_file)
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
