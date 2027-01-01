"""Metrics about the verdicts."""

from statistics import mean

from prompt_eval.metrics.base import Metric, metrics
from prompt_eval.reporting.run_result import RunResult


@metrics.register("pass_rate")
class PassRate(Metric):
    """Share of answers that passed all must-pass checks."""

    template = "{:.0%}"

    def compute(self, run: RunResult) -> float | None:
        """Count the answers without a failed must-pass check.

        Args:
            run: The run with its answers and grades.

        Returns:
            A value from 0 to 1, None if nothing was graded.
        """
        return 1 - len(run.failed) / len(run.answers) if run.grades else None


@metrics.register("quality_rate")
class QualityRate(Metric):
    """Share of passed quality checks, e.g. tone. Human labels and marks do not count."""

    template = "{:.0%}"

    def compute(self, run: RunResult) -> float | None:
        """Count the passed checks that are not must-pass.

        Args:
            run: The run with its answers and grades.

        Returns:
            A value from 0 to 1, None if there are no such checks.
        """
        verdicts = [
            grade.passed
            for grade in run.grades
            if not grade.must_pass and grade.method != "human" and grade.score is None and grade.passed is not None
        ]
        return mean(verdicts) if verdicts else None


@metrics.register("average_score")
class AverageScore(Metric):
    """Average mark of the judge. Only for information, because marks are noisy."""

    def compute(self, run: RunResult) -> float | None:
        """Calculate the average of all marks.

        Args:
            run: The run with its answers and grades.

        Returns:
            A value from 1 to 10, None if there are no marks.
        """
        scores = [grade.score for grade in run.grades if grade.score is not None]
        return mean(scores) if scores else None
