"""Lets the judge decide which of two prompt versions gives the better answers."""

import json
from collections import Counter
from dataclasses import dataclass
from typing import ClassVar

from prompt_eval.answering.answerer import Answer
from prompt_eval.grading.judge import JudgePrompt
from prompt_eval.models.base import Model, Reply, Request
from prompt_eval.models.factory import create_model
from prompt_eval.reporting.run_result import RunResult
from prompt_eval.settings.config import EvalConfig


@dataclass(frozen=True)
class Winner:
    """Which version gave the better answer to one case.

    Attributes:
        case_id: Id of the test case.
        version: `old`, `new` or `tie`, None if the judge failed.
        reason: Why the judge decided like this.
    """

    case_id: str
    version: str | None
    reason: str


class PairwiseJudge:
    """Asks twice per case with swapped order, because judges often prefer one position."""

    SCHEMA: ClassVar[dict] = {
        "type": "object",
        "properties": {"reason": {"type": "string"}, "winner": {"type": "string", "enum": ["1", "2", "tie"]}},
        "required": ["reason", "winner"],
    }

    def __init__(self, model: Model, prompt: JudgePrompt):
        """Remember the judge and its prompt.

        Args:
            model: The judge model.
            prompt: The prompt with the gaps `answer_1` and `answer_2`.
        """
        self.model = model
        self.prompt = prompt

    @classmethod
    def from_config(cls, config: EvalConfig) -> "PairwiseJudge":
        """Create it from `grading.judge` of the use case.

        Args:
            config: The settings of the use case.

        Returns:
            The judge, ready to use.

        Raises:
            ValueError: If there is no prompt for the comparison.
        """
        settings = config.grading.get("judge") or {}
        if "pairwise" not in settings:
            raise ValueError("the config needs 'pairwise' in 'grading.judge'")
        texts = {
            gap: config.context_files[name].read_text(encoding="utf-8")
            for gap, name in (settings.get("context") or {}).items()
        }
        prompt = JudgePrompt(settings["pairwise"], texts, config.case_variables, {"answer_1", "answer_2"})
        return cls(create_model(settings["model"], config.engine, config.promptfoo_folder), prompt)

    def compare(self, old: RunResult, new: RunResult) -> list[Winner]:
        """Compare all answers that exist in both runs. A version only wins if it wins in both orders.

        Args:
            old: The old run.
            new: The new run.

        Returns:
            One result per compared answer.
        """
        new_answers = {(answer.case.id, answer.repeat): answer for answer in new.answers if not answer.error}
        pairs = [
            (answer, new_answers[answer.case.id, answer.repeat])
            for answer in old.answers
            if not answer.error and (answer.case.id, answer.repeat) in new_answers
        ]
        different = [pair for pair in pairs if pair[0].text.strip() != pair[1].text.strip()]
        requests = [self._request(*order) for a, b in different for order in ((a, b), (b, a))]
        replies = iter(self.model.run(requests) if requests else [])
        winners = []
        for a, b in pairs:
            if a.text.strip() == b.text.strip():
                winners.append(Winner(a.case.id, "tie", "identical answers"))
            else:
                winners.append(self._decide(a.case.id, next(replies), next(replies)))
        return winners

    def _request(self, first: Answer, second: Answer) -> Request:
        """Build the prompt for one order."""
        prompt = self.prompt.build(first, answer_1=first.text, answer_2=second.text)
        return Request(first.case.id, prompt, self.SCHEMA)

    @staticmethod
    def _decide(case_id: str, first: Reply, second: Reply) -> Winner:
        """Combine both orders."""
        try:
            replies = [json.loads(reply.text) for reply in (first, second)]
        except json.JSONDecodeError:
            return Winner(case_id, None, first.error or second.error or "invalid reply from the judge")
        version_1 = {"1": "old", "2": "new", "tie": "tie"}[replies[0]["winner"]]
        version_2 = {"1": "new", "2": "old", "tie": "tie"}[replies[1]["winner"]]
        if version_1 == version_2:
            return Winner(case_id, version_1, replies[0]["reason"])
        return Winner(case_id, "tie", f"depends on the order: {version_1} / {version_2}")

    @staticmethod
    def to_text(winners: list[Winner]) -> str:
        """Summarise the results for the terminal.

        Args:
            winners: The results of `compare`.

        Returns:
            Every decided case and the totals.
        """
        lines = [f"{w.case_id}: {w.version or 'not graded'} | {w.reason}" for w in winners if w.version != "tie"]
        count = Counter(winner.version for winner in winners)
        lines.append(f"\nJudge: old wins {count['old']}, new wins {count['new']}, tie {count['tie']}")
        return "\n".join(lines + ([f"Not graded: {count[None]}"] if count[None] else []))
