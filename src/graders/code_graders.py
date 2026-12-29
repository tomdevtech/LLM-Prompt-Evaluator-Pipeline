"""Graders that count and search. Fast, free and always the same result."""

import re
from abc import abstractmethod

from answers import Answer
from base import Grade, Grader


def find_numbers(text: str) -> set[str]:
    """Find numbers and write them the same way: 3,99 -> 3.99 and 50.00 -> 50."""
    text = re.sub(r"^\s*\d+\.\s", "", text, flags=re.MULTILINE)  # "1. " of a numbered list
    numbers = re.findall(r"\d+(?:[.,]\d+)?", text)
    return {f"{float(number.replace(',', '.')):g}" for number in numbers}


def find_expected_prices(expected: list[str]) -> list[str]:
    """Find the prices in the expectations, e.g. `3.99`."""
    return re.findall(r"€(\d+(?:\.\d+)?)", " ".join(expected))


class CodeGrader(Grader):
    """Base class for graders with exactly one check."""

    method = "code"
    name: str

    def grade(self, answer: Answer) -> list[Grade]:
        """Run the check and wrap the result."""
        passed, reason = self.check(answer)
        return [Grade(answer.id, self.name, self.method, passed, reason)]

    @abstractmethod
    def check(self, answer: Answer) -> tuple[bool | None, str]:
        """Return whether the answer passed and why."""


class MaxLength(CodeGrader):
    """Is the answer short enough?"""

    name = "max_length"

    def __init__(self, max_words: int):
        """Set the highest allowed number of words."""
        self.max_words = max_words

    def check(self, answer: Answer) -> tuple[bool, str]:
        """Count the words. An empty answer fails too."""
        words = len(answer.text.split())
        return 0 < words <= self.max_words, f"{words} words"


class MaxSeconds(CodeGrader):
    """Was the model fast enough?"""

    name = "max_seconds"

    def __init__(self, seconds: float):
        """Set the highest allowed time per answer."""
        self.seconds = seconds

    def check(self, answer: Answer) -> tuple[bool | None, str]:
        """Compare the measured time with the limit."""
        if answer.seconds is None:
            return None, "time was not measured"
        return answer.seconds <= self.seconds, f"{answer.seconds:.1f} seconds"


class ExpectedPrices(CodeGrader):
    """Are all prices from the expectations in the answer?"""

    name = "expected_prices"

    def check(self, answer: Answer) -> tuple[bool | None, str]:
        """Search the answer for every expected price."""
        prices = find_numbers(" ".join(find_expected_prices(answer.expected)))
        if not prices:
            return None, "no price expected"
        missing = prices - find_numbers(answer.text)
        return not missing, f"missing: {sorted(missing)}" if missing else "all prices found"


class KnownNumbers(CodeGrader):
    """Does the answer contain invented numbers?"""

    name = "known_numbers"

    def __init__(self, rules: str):
        """Remember the shop rules as the source of allowed numbers."""
        self.rules = rules

    def check(self, answer: Answer) -> tuple[bool, str]:
        """Every number must come from the rules, the message or the date."""
        known = find_numbers(f"{self.rules}\n{answer.message}\n{answer.today}")
        unknown = find_numbers(answer.text) - known
        return not unknown, f"unknown: {sorted(unknown)}" if unknown else "all numbers known"


class ForbiddenPhrases(CodeGrader):
    """Does the bot claim something it cannot do, e.g. "I have cancelled"?"""

    name = "forbidden_phrases"

    def __init__(self, patterns: list[str]):
        """Set the regular expressions that must not match."""
        self.patterns = patterns

    def check(self, answer: Answer) -> tuple[bool, str]:
        """Search the answer for every pattern."""
        for pattern in self.patterns:
            match = re.search(pattern, answer.text)
            if match:
                return False, f"found: {match.group()}"
        return True, "nothing found"
