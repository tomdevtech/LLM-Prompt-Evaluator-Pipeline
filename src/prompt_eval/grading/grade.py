"""The common shape of all graders. This is what makes them swappable."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import ClassVar

from prompt_eval.answering.answerer import Answer
from prompt_eval.models.base import Reply, Request
from prompt_eval.registry import Registry
from prompt_eval.settings.config import EvalConfig

code_graders = Registry("code grader", "prompt_eval.grading.graders")
judge_graders = Registry("judge grader", "prompt_eval.grading.graders")
human_graders = Registry("human grader", "prompt_eval.grading.graders")
METHODS = {"code": code_graders, "judge": judge_graders, "human": human_graders}


@dataclass(frozen=True)
class Grade:
    """The verdict of one grader on one answer.

    Attributes:
        case_id: Id of the test case.
        grader: Name of the grader.
        method: `code`, `judge` or `human`.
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


@dataclass(frozen=True)
class GraderContext:
    """What graders can use besides their own settings.

    Attributes:
        texts: The loaded context files by name, e.g. the shop rules.
        case_variables: Names of the values that come from the cases, e.g. `today`.
        shared: Settings that all graders of a method share, e.g. prompt and rubric of the judge.
    """

    SHARED: ClassVar[dict[str, frozenset]] = {
        "judge": frozenset({"model", "context", "prompt", "rubric", "pairwise", "check_quotes"}),
    }

    texts: dict[str, str] = field(default_factory=dict)
    case_variables: set[str] = field(default_factory=set)
    shared: dict = field(default_factory=dict)

    @classmethod
    def from_config(cls, config: EvalConfig, method: str) -> "GraderContext":
        """Collect everything for the graders of one method.

        Args:
            config: The settings of the use case.
            method: `code`, `judge` or `human`.

        Returns:
            The context with all texts loaded.
        """
        section = config.grading.get(method) or {}
        return cls(
            texts={name: path.read_text(encoding="utf-8") for name, path in config.context_files.items()},
            case_variables=config.case_variables,
            shared={name: section[name] for name in cls.SHARED.get(method, ()) if name in section},
        )


class Grader(ABC):
    """Base class. Most graders only need `grade`, a judge also says what it wants to ask."""

    method: str
    name: str
    must_pass: bool = True

    @classmethod
    def create(cls, settings: dict, context: GraderContext) -> "list[Grader]":
        """Create the graders for one entry of the config. Normally one, the rubric gives one per question.

        Args:
            settings: The settings below the name of the grader.
            context: Loaded texts and shared settings.

        Returns:
            The graders, ready to use.
        """
        return [cls(**settings)]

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
