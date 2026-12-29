"""Graders that count and search. Fast, free and always the same result."""

import re
from abc import abstractmethod

from prompt_eval.answering.answerer import Answer
from prompt_eval.grading.grade import Grade, Grader
from prompt_eval.models.base import Reply


def find_numbers(text: str) -> set[str]:
    """Find numbers and write them the same way: 3,99 -> 3.99 and 50.00 -> 50.

    Args:
        text: Any text. The numbering of lists is ignored.

    Returns:
        Every number once.
    """
    text = re.sub(r"^\s*\d+\.\s", "", text, flags=re.MULTILINE)  # "1. " of a numbered list
    numbers = re.findall(r"\d+(?:[.,]\d+)?", text)
    return {f"{float(number.replace(',', '.')):g}" for number in numbers}


class CodeGrader(Grader):
    """Base class for graders with exactly one check."""

    method = "code"

    @classmethod
    def create(cls, settings: dict, texts: dict[str, str]) -> "CodeGrader":
        """Create the grader from its config settings.

        Args:
            settings: The settings below the name of the grader.
            texts: The loaded context files by name.

        Returns:
            The grader, ready to use.
        """
        return cls(**settings)

    def grade(self, answer: Answer, replies: list[Reply]) -> list[Grade]:
        """Run the check and wrap the result.

        Args:
            answer: The answer to grade.
            replies: Always empty, because code does not ask the judge.

        Returns:
            Exactly one grade.
        """
        return [self.verdict(answer, *self.check(answer))]

    @abstractmethod
    def check(self, answer: Answer) -> tuple[bool | None, str]:
        """Check one answer.

        Args:
            answer: The answer to check.

        Returns:
            Whether the answer passed and why. None if there was nothing to check.
        """


class MaxLength(CodeGrader):
    """Is the answer short enough?"""

    name = "max_length"
    must_pass = False

    def __init__(self, max_words: int):
        """Set the limit.

        Args:
            max_words: The highest allowed number of words.
        """
        self.max_words = max_words

    def check(self, answer: Answer) -> tuple[bool, str]:
        """Count the words. An empty answer fails too.

        Args:
            answer: The answer to check.

        Returns:
            Whether the answer passed and the number of words.
        """
        words = len(answer.text.split())
        return 0 < words <= self.max_words, f"{words} words"


class MaxSeconds(CodeGrader):
    """Was the model fast enough?"""

    name = "max_seconds"
    must_pass = False

    def __init__(self, seconds: float):
        """Set the limit.

        Args:
            seconds: The highest allowed time per answer.
        """
        self.seconds = seconds

    def check(self, answer: Answer) -> tuple[bool, str]:
        """Compare the measured time with the limit.

        Args:
            answer: The answer to check.

        Returns:
            Whether the answer passed and the measured time.
        """
        return answer.seconds <= self.seconds, f"{answer.seconds:.1f} seconds"


class ExpectedPrices(CodeGrader):
    """Are all euro prices from the expectations in the answer?"""

    name = "expected_prices"

    def check(self, answer: Answer) -> tuple[bool | None, str]:
        """Search the answer for every expected price.

        Args:
            answer: The answer to check.

        Returns:
            Whether all prices were found and which are missing. None if no price is expected.
        """
        prices = find_numbers(" ".join(re.findall(r"€(\d+(?:\.\d+)?)", " ".join(answer.case.expected))))
        if not prices:
            return None, "no price expected"
        missing = prices - find_numbers(answer.text)
        return not missing, f"missing: {sorted(missing)}" if missing else "all prices found"


class KnownNumbers(CodeGrader):
    """Does the answer contain invented numbers?"""

    name = "known_numbers"

    def __init__(self, sources: list[str]):
        """Set the allowed numbers.

        Args:
            sources: Texts whose numbers are allowed.
        """
        self.sources = sources

    @classmethod
    def create(cls, settings: dict, texts: dict[str, str]) -> "KnownNumbers":
        """Create the grader. In the config, `sources` are names of context files.

        Args:
            settings: The settings below the name of the grader.
            texts: The loaded context files by name.

        Returns:
            The grader with the texts of its sources.
        """
        return cls(**{**settings, "sources": [texts[name] for name in settings.get("sources", [])]})

    def check(self, answer: Answer) -> tuple[bool, str]:
        """Look for numbers that are not in the sources, the question or the context of the case.

        Args:
            answer: The answer to check.

        Returns:
            Whether all numbers are known and which are not.
        """
        known = find_numbers("\n".join([*self.sources, answer.case.question, *answer.case.context.values()]))
        unknown = find_numbers(answer.text) - known
        return not unknown, f"unknown: {sorted(unknown)}" if unknown else "all numbers known"


class ForbiddenPhrases(CodeGrader):
    """Does the answer contain something it must not say?"""

    name = "forbidden_phrases"

    def __init__(self, patterns: list[str]):
        """Set the patterns.

        Args:
            patterns: Regular expressions that must not match.
        """
        self.patterns = patterns

    def check(self, answer: Answer) -> tuple[bool, str]:
        """Search the answer for every pattern.

        Args:
            answer: The answer to check.

        Returns:
            Whether nothing was found, and the first match.
        """
        for pattern in self.patterns:
            if match := re.search(pattern, answer.text):
                return False, f"found: {match.group()}"
        return True, "nothing found"


# Add new code graders here.
CODE_GRADERS = {
    grader.name: grader for grader in (MaxLength, MaxSeconds, ExpectedPrices, KnownNumbers, ForbiddenPhrases)
}
