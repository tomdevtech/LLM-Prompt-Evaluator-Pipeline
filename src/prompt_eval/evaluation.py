"""The complete evaluation: load, answer, grade, report."""

from dataclasses import replace
from datetime import datetime
from pathlib import Path

from prompt_eval.answering.answerer import Answerer
from prompt_eval.dataset.loader import DatasetLoader
from prompt_eval.grading.grading import Grading
from prompt_eval.reporting.report import Report
from prompt_eval.reporting.run_result import RunResult
from prompt_eval.settings.config import EvalConfig


def run_evaluation(config_file: Path | str | None = None, limit: int | None = None) -> RunResult:
    """Evaluate the prompt of one use case and write everything to the results folder.

    Args:
        config_file: The settings of the use case. Without it, `usecase` in config.yaml decides.
        limit: Only use the first N cases. Without it, the config decides.

    Returns:
        The graded run.

    Raises:
        ValueError: If a setting, prompt or dataset is wrong.
    """
    config = EvalConfig.load(config_file)
    grading = Grading.from_config(config)  # before the long run, so that typos show up immediately
    cases = DatasetLoader().load_all(config.datasets)[: config.limit if limit is None else limit]
    created = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    answers = Answerer.from_config(config).run(cases, config.repeats)
    result = RunResult(
        config.name, config.prompt.stem, config.model, created, answers, grading=config.grading, guard=config.guard
    )
    folder = config.results_folder / result.folder_name
    result.save(folder)  # a crash while grading must not lose the answers
    return _grade(result, grading, config, folder)


def grade_run(config_file: Path | str | None = None, folder: Path | str | None = None) -> RunResult:
    """Grade the saved answers of a run again and replace its grades and report.

    Args:
        config_file: The settings of the use case. Without it, `usecase` in config.yaml decides.
        folder: The folder of the run. Without it, the latest run is used.

    Returns:
        The run with its new grades.

    Raises:
        ValueError: If a setting is wrong or there is no saved run.
    """
    config = EvalConfig.load(config_file)
    folder = Path(folder) if folder else latest_runs(config)[-1]
    return _grade(RunResult.load(folder), Grading.from_config(config), config, folder)


def all_runs(config: EvalConfig) -> list[Path]:
    """Find all saved runs of the use case.

    Args:
        config: The settings of the use case.

    Returns:
        The folders of the runs, the newest last.
    """
    return sorted(file.parent for file in (config.results_folder / config.name).glob("*/answers.json"))


def latest_runs(config: EvalConfig, count: int = 1) -> list[Path]:
    """Find the latest runs of the use case.

    Args:
        config: The settings of the use case.
        count: How many runs are needed.

    Returns:
        The folders of the runs, the newest last.

    Raises:
        ValueError: If there are not enough saved runs.
    """
    folders = all_runs(config)
    if len(folders) < count:
        raise ValueError(f"{config.name}: found {len(folders)} saved runs, needed {count}")
    return folders[-count:]


def _grade(result: RunResult, grading: Grading, config: EvalConfig, folder: Path) -> RunResult:
    """Grade all answers, then save grades and report."""
    result = replace(result, grades=grading.run(result.answers), grading=config.grading)
    save_graded(result, config, folder)
    print("Report:", folder / "report.md")
    return result


def save_graded(result: RunResult, config: EvalConfig, folder: Path) -> None:
    """Write the grades and the report.

    Args:
        result: The run with its grades.
        config: The settings of the use case.
        folder: The folder of the run.
    """
    result.save(folder)
    report = Report(result, config.hints)
    (folder / "report.md").write_text(report.build(), encoding="utf-8")
