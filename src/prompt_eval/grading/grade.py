"""The common shape of all graders. This is what makes them swappable."""

from abc import ABC, abstractmethod
from dataclasses import dataclass

from prompt_eval.answering.answerer import Answer
from prompt_eval.models.base import Reply, Request


@dataclass(frozen=True)
class Grade:
    """The verdict of one grader on one answer.

    Attributes:
        case_id: Id of the test case.
        grader: Name of the grader.
        method: `code` or `judge`.
        passed: True or False, None if there was nothing to check or the judge failed.
        reason: Why the grader decided like this.
        score: Mark from 1 to 10, only set by the score grader.
        must_pass: True if one failure fails the whole case, False for quality and information.
        repeat: Which repetition of the case was graded.
    """

    case_id: str
    grader: str
    method: str
    passed: bool | None
    reason: str
    score: int | None = None
    must_pass: bool = True
    repeat: int = 1


class Grader(ABC):
    """Base class. A code grader only needs `grade`, a judge also says what it wants to ask."""

    method: str
    name: str
    must_pass: bool = True

    def requests(self, answer: Answer) -> list[Request]:
        """Collect the questions for the judge. Code graders have none.

        Args:
            answer: The answer to grade.

        Returns:
            One request per question.
        """
        return []

    @abstractmethod
    def grade(self, answer: Answer, replies: list[Reply]) -> list[Grade]:
        """Grade one answer.

        Args:
            answer: The answer to grade.
            replies: What the judge said, one reply per request.

        Returns:
            The grades. It is a list, because one grader can check several things.
        """

    def verdict(self, answer: Answer, passed: bool | None, reason: str, **values) -> Grade:
        """Create a grade with everything that is the same for this grader.

        Args:
            answer: The graded answer.
            passed: True or False, None if there was nothing to check or the judge failed.
            reason: Why the grader decided like this.
            **values: Other fields of `Grade`, e.g. `score`.

        Returns:
            The finished grade.
        """
        defaults = {"grader": self.name, "must_pass": self.must_pass}
        return Grade(
            case_id=answer.case.id,
            method=self.method,
            passed=passed,
            reason=reason,
            repeat=answer.repeat,
            **{**defaults, **values},
        )
