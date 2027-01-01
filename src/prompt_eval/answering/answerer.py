"""Creates the answers for all cases."""

from dataclasses import dataclass

from prompt_eval.answering.prompt import PromptBuilder
from prompt_eval.dataset.case import Case
from prompt_eval.models.base import Engine, Request
from prompt_eval.models.factory import create_engine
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
        input_tokens: Length of the prompt in tokens, None if unknown.
        output_tokens: Length of the answer in tokens, None if unknown.
    """

    case: Case
    text: str
    seconds: float
    error: str | None = None
    repeat: int = 1
    input_tokens: int | None = None
    output_tokens: int | None = None


class Answerer:
    """Creates one answer per case."""

    def __init__(self, builder: PromptBuilder, engine: Engine):
        """Remember which prompt and which engine to use.

        Args:
            builder: Builds the finished prompts.
            engine: Asks the model for the answers.
        """
        self.builder = builder
        self.engine = engine

    @classmethod
    def from_config(cls, config: EvalConfig) -> "Answerer":
        """Create everything needed from the settings of a use case.

        Args:
            config: The settings of the use case.

        Returns:
            The answerer, ready to use.
        """
        engine = create_engine(config.model, config.engine, config.results_folder)
        return cls(PromptBuilder.from_config(config), engine)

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
        replies = self.engine.run([Request(case.id, self.builder.build(case)) for case, _ in rounds])
        return [
            Answer(case, reply.text, reply.seconds, reply.error, repeat, reply.input_tokens, reply.output_tokens)
            for (case, repeat), reply in zip(rounds, replies)
        ]
