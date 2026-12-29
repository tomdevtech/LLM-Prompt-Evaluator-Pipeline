"""Compares two prompt versions directly."""

from dataclasses import dataclass

from answers import Answer
from judge_model import JudgeModel
from judge_prompts import JudgePrompts


@dataclass(frozen=True)
class Comparison:
    """Result for one test case. `winner` is `a`, `b` or `tie`, None if the judge failed."""

    answer_id: str
    winner: str | None
    reason: str


class PairwiseJudge:
    """Lets the judge choose the better of two answers."""

    def __init__(self, model: JudgeModel, prompts: JudgePrompts):
        """Remember the judge and its prompts."""
        self.model = model
        self.prompts = prompts

    def compare(self, a: Answer, b: Answer) -> Comparison:
        """Ask twice with swapped order, because judges often prefer one position.

        A version only wins if it wins in both orders.
        """
        if a.text.strip() == b.text.strip():
            return Comparison(a.id, "tie", "identical answers")
        first = self._ask(a, b)
        second = self._ask(b, a)
        if first is None or second is None:
            return Comparison(a.id, None, "invalid reply from the judge")
        winner_1 = {"1": "a", "2": "b", "tie": "tie"}[first["winner"]]
        winner_2 = {"1": "b", "2": "a", "tie": "tie"}[second["winner"]]
        if winner_1 == winner_2:
            return Comparison(a.id, winner_1, first["reason"])
        return Comparison(a.id, "tie", f"depends on the order: {winner_1} / {winner_2}")

    def _ask(self, first: Answer, second: Answer) -> dict | None:
        """Ask the judge once in the given order."""
        return self.model.ask(self.prompts.pairwise(first, second), {"winner": {"type": "string", "enum": ["1", "2", "tie"]}})
