"""Metrics about time and length."""

from statistics import mean, median

from prompt_eval.metrics.base import Metric, metrics
from prompt_eval.reporting.run_result import RunResult


@metrics.register("median_seconds")
class MedianSeconds(Metric):
    """Typical response time. The median, because the first answer includes loading the model."""

    def compute(self, run: RunResult) -> float | None:
        """Take the middle of all response times.

        Args:
            run: The run with its answers and grades.

        Returns:
            Seconds, None if every call failed.
        """
        seconds = [answer.seconds for answer in run.answers if not answer.error]
        return median(seconds) if seconds else None


@metrics.register("average_words")
class AverageWords(Metric):
    """Average length of the answers."""

    template = "{:.0f}"

    def compute(self, run: RunResult) -> float | None:
        """Count the words.

        Args:
            run: The run with its answers and grades.

        Returns:
            Words per answer, None if every call failed.
        """
        words = [len(answer.text.split()) for answer in run.answers if not answer.error]
        return mean(words) if words else None


@metrics.register("average_tokens")
class AverageTokens(Metric):
    """Average number of tokens per question, prompt and answer together. This is what cloud services charge."""

    template = "{:.0f}"

    def compute(self, run: RunResult) -> float | None:
        """Add up both directions.

        Args:
            run: The run with its answers and grades.

        Returns:
            Tokens per answer, None if the platform does not say.
        """
        known = [a for a in run.answers if a.input_tokens is not None and a.output_tokens is not None]
        return mean(answer.input_tokens + answer.output_tokens for answer in known) if known else None
