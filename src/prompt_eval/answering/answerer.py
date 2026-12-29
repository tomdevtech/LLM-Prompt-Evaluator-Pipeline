"""Creates the answers for all cases."""

from dataclasses import dataclass

from prompt_eval.answering.prompt import PromptBuilder
from prompt_eval.dataset.case import Case
from prompt_eval.models.base import Model, Request
from prompt_eval.models.factory import create_model
from prompt_eval.settings.config import EvalConfig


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

    def __init__(self, builder: PromptBuilder, model: Model):
        """Remember which prompt and which model to use.

        Args:
            builder: Builds the finished prompts.
            model: Writes the answers.
        """
        self.builder = builder
        self.model = model

    @classmethod
    def from_config(cls, config: EvalConfig) -> "Answerer":
        """Create everything needed from the settings of a use case.

        Args:
            config: The settings of the use case.

        Returns:
            The answerer, ready to use.
        """
        model = create_model(config.model, config.engine, config.promptfoo_folder)
        return cls(PromptBuilder.from_config(config), model)

    def run(self, cases: list[Case], repeats: int = 1) -> list[Answer]:
        """Ask the model for every case. A failed call is noted in the answer, the run continues.

        Args:
            cases: The test cases.
            repeats: How often every case is answered.

        Returns:
            One answer per case and repetition.
        """
        print("Answering")
        rounds = [(case, repeat) for repeat in range(1, repeats + 1) for case in cases]
        replies = self.model.run([Request(case.id, self.builder.build(case)) for case, _ in rounds])
        return [
            Answer(case, reply.text, reply.seconds, reply.error, repeat)
            for (case, repeat), reply in zip(rounds, replies)
        ]
