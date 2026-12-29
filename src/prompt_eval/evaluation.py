"""The complete evaluation: load, answer, grade, report."""

from dataclasses import replace
from datetime import datetime
from pathlib import Path

from prompt_eval.answering import Answerer
from prompt_eval.config import EvalConfig
from prompt_eval.dataset import DatasetLoader
from prompt_eval.grading import Grading
from prompt_eval.report import Report
from prompt_eval.run_result import RunResult

RESULTS = Path("results")


def run_evaluation(config_file: Path | str, limit: int | None = None) -> RunResult:
    """Evaluate the prompt of one use case and write everything to `results`.

    Args:
        config_file: The settings of the use case.
        limit: Only use the first N cases.
    """
    config = EvalConfig.load(config_file)
    grading = Grading.from_config(config)  # before the long run, so that typos show up immediately
    cases = DatasetLoader().load_all(config.datasets)[:limit]
    created = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    answers = Answerer.from_config(config).run(cases, config.repeats)
    result = RunResult(config.name, config.prompt.stem, config.model, created, answers, grading=config.grading)
    result.save(RESULTS / result.folder_name)  # a crash while grading must not lose the answers
    return _grade(result, grading, config, RESULTS / result.folder_name)


def grade_run(config_file: Path | str, folder: Path | str) -> RunResult:
    """Grade the saved answers of a run again, without creating new ones. Replaces its grades and report."""
    config = EvalConfig.load(config_file)
    return _grade(RunResult.load(Path(folder)), Grading.from_config(config), config, Path(folder))


def _grade(result: RunResult, grading: Grading, config: EvalConfig, folder: Path) -> RunResult:
    """Grade all answers, then save grades and report."""
    result = replace(result, grades=grading.run(result.answers), grading=config.grading)
    result.save(folder)
    report = Report(result, config.hints)
    (folder / "report.md").write_text(report.build(), encoding="utf-8")
    print("Report:", folder / "report.md")
    return result
