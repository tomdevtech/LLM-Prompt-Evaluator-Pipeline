"""The common shape of all graders. This is what makes them swappable."""

from abc import ABC, abstractmethod
from dataclasses import dataclass

from answers import Answer


@dataclass(frozen=True)
class Grade:
    """The verdict of one grader on one answer.

    Attributes:
        answer_id: Name of the test case.
        grader: Name of the grader.
        method: `code` or `judge`.
        passed: True or False, None if it could not be graded.
        reason: Why the grader decided like this.
        score: Mark from 1 to 10, only set by the score grader.
    """

    answer_id: str
    grader: str
    method: str
    passed: bool | None
    reason: str
    score: int | None = None


class Grader(ABC):
    """Base class. A new grader only needs a `grade` method."""

    method: str

    @abstractmethod
    def grade(self, answer: Answer) -> list[Grade]:
        """Grade one answer. Returns a list, because one grader can check several things."""
