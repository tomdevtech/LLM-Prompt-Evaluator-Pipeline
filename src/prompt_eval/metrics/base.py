"""The interface for all metrics."""

from abc import ABC, abstractmethod

from prompt_eval.registry import Registry
from prompt_eval.reporting.run_result import RunResult

metrics = Registry("metric", "prompt_eval.metrics")


class Metric(ABC):
    """One number about a whole run. Checks look at one answer, metrics at all of them."""

    name: str
    template = "{:.1f}"

    @abstractmethod
    def compute(self, run: RunResult) -> float | None:
        """Calculate the number.

        Args:
            run: The run with its answers and grades.

        Returns:
            The number, None if the run does not contain what is needed.
        """

    def show(self, run: RunResult) -> str:
        """Calculate the number and format it.

        Args:
            run: The run with its answers and grades.

        Returns:
            The text for the overview, `-` if there is no number.
        """
        value = self.compute(run)
        return "-" if value is None else self.template.format(value)
