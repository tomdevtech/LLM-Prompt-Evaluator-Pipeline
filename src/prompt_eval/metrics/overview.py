"""All prompt versions of a use case in one table."""

from prompt_eval.metrics.base import Metric
from prompt_eval.release.scorecard import Scorecard
from prompt_eval.reporting.run_result import RunResult


class Overview:
    """Compares the metrics of several runs."""

    def __init__(self, runs: list[RunResult], metrics: list[Metric]):
        """Remember what to show.

        Args:
            runs: The runs, the newest last.
            metrics: The active metrics.
        """
        self.runs = runs
        self.metrics = metrics

    @staticmethod
    def best_runs(runs: list[RunResult]) -> list[RunResult]:
        """Keep one run per prompt version: the one with the most answers, and the newest of these.

        Args:
            runs: All runs, the newest last.

        Returns:
            The chosen runs, the newest last.
        """
        best: dict[str, RunResult] = {}
        for run in runs:
            old = best.get(run.prompt_version)
            if old is None or len(run.answers) >= len(old.answers):
                best[run.prompt_version] = run
        return sorted(best.values(), key=lambda run: run.created)

    def to_text(self) -> str:
        """Build the table. Runs that cannot be compared with the newest one are marked.

        Returns:
            One line per run, and why some are marked.
        """
        rows = [["prompt", "run", "answers", *(metric.name for metric in self.metrics)]]
        newest = Scorecard.from_run(self.runs[-1])
        notes = []
        for run in self.runs:
            different = self._differences(Scorecard.from_run(run), newest)
            mark = "*" if different else ""
            if different:
                notes.append(f"* {run.prompt_version} ({run.created}): different {', '.join(different)}")
            numbers = [metric.show(run) for metric in self.metrics]
            rows.append([run.prompt_version + mark, run.created, str(len(run.answers)), *numbers])
        widths = [max(len(row[column]) for row in rows) for column in range(len(rows[0]))]
        lines = ["  ".join(text.ljust(width) for text, width in zip(row, widths)).rstrip() for row in rows]
        if notes:
            lines += ["", "Not comparable with the newest run, because more than the prompt changed:", *notes]
        return "\n".join(lines)

    @staticmethod
    def _differences(card: Scorecard, newest: Scorecard) -> list[str]:
        """Name everything besides the prompt that is different."""
        parts = {"model settings": "model", "checks": "grading", "questions": "cases"}
        return [text for text, name in parts.items() if getattr(card, name) != getattr(newest, name)]
