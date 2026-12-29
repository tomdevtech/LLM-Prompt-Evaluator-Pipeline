"""Creates the answers for all cases."""

import time
from dataclasses import dataclass

from prompt_eval.case import Case
from prompt_eval.config import EvalConfig
from prompt_eval.model import OllamaModel
from prompt_eval.prompt import PromptBuilder


@dataclass(frozen=True)
class Answer:
    """The answer of the model to one case.

    Attributes:
        case: The test case.
        text: The answer, empty if the call failed.
        seconds: How long the model needed.
        error: What went wrong, None if everything worked.
        repeat: Number of the repetition, starting at 1.
    """

    case: Case
    text: str
    seconds: float
    error: str | None = None
    repeat: int = 1


class Answerer:
    """Creates one answer per case."""

    def __init__(self, builder: PromptBuilder, model: OllamaModel):
        """Remember which prompt and which model to use."""
        self.builder = builder
        self.model = model

    @classmethod
    def from_config(cls, config: EvalConfig) -> "Answerer":
        """Create everything needed from the settings of a use case."""
        return cls(PromptBuilder.from_config(config), OllamaModel(**config.model))

    def run(self, cases: list[Case], repeats: int = 1) -> list[Answer]:
        """Ask the model for every case, several times if wanted. A failed call is noted, the run continues."""
        answers = []
        for repeat in range(1, repeats + 1):
            for number, case in enumerate(cases, start=1):
                print(f"Answering {number}/{len(cases)} {case.id}" + (f" (repeat {repeat}/{repeats})" if repeats > 1 else ""))
                answers.append(self._answer(case, repeat))
        return answers

    def _answer(self, case: Case, repeat: int) -> Answer:
        """Ask the model once and measure the time."""
        prompt = self.builder.build(case)
        start = time.perf_counter()
        try:
            text, error = self.model.generate(prompt), None
        except Exception as exception:  # one failed call must not stop a long run
            text, error = "", f"{type(exception).__name__}: {exception}"
        return Answer(case, text, round(time.perf_counter() - start, 2), error, repeat)
