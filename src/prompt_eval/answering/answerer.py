"""Creates the answers for all cases."""

from dataclasses import dataclass

from prompt_eval.answering.guard import Guard, create_guard
from prompt_eval.answering.prompt import PromptBuilder
from prompt_eval.dataset.case import Case
from prompt_eval.models.base import Engine, Reply, Request
from prompt_eval.models.factory import create_engine
from prompt_eval.settings.config import EvalConfig


@dataclass(frozen=True)
class Answer:
    """The answer of the model to one case.

    Attributes:
        case: The test case.
        text: The answer as the customer sees it, empty if the call failed.
        seconds: How long the model needed.
        error: What went wrong, None if everything worked.
        repeat: Number of the repetition, starting at 1.
        input_tokens: Length of the prompt in tokens, None if unknown.
        output_tokens: Length of the answer in tokens, None if unknown.
        blocked_text: What the model wrote if the guard replaced it, None if nothing was blocked.
    """

    case: Case
    text: str
    seconds: float
    error: str | None = None
    repeat: int = 1
    input_tokens: int | None = None
    output_tokens: int | None = None
    blocked_text: str | None = None


class Answerer:
    """Creates one answer per case."""

    def __init__(self, builder: PromptBuilder, engine: Engine, guard: Guard | None = None):
        """Remember which prompt, engine and guard to use.

        Args:
            builder: Builds the finished prompts.
            engine: Asks the model for the answers.
            guard: Replaces answers that the customer must not see, None for no guard.
        """
        self.builder = builder
        self.engine = engine
        self.guard = guard

    @classmethod
    def from_config(cls, config: EvalConfig) -> "Answerer":
        """Create everything needed from the settings of a use case.

        Args:
            config: The settings of the use case.

        Returns:
            The answerer, ready to use.
        """
        engine = create_engine(config.model, config.engine, config.results_folder)
        builder = PromptBuilder.from_config(config)
        return cls(builder, engine, create_guard(config.guard, builder.source))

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
        replies = self.engine.run([self._request(case) for case, _ in rounds])
        return [self._answer(case, repeat, reply) for (case, repeat), reply in zip(rounds, replies)]

    def _request(self, case: Case) -> Request:
        """Build the messages for one case."""
        return Request(case.id, self.builder.build(case), system=self.builder.build_system(case))

    def _answer(self, case: Case, repeat: int, reply: Reply) -> Answer:
        """Turn the reply into an answer. If the guard blocks it, keep the original next to the fixed reply."""
        blocked = self.guard is not None and self.guard.blocks(reply.text)
        return Answer(
            case=case,
            text=self.guard.reply if blocked else reply.text,
            seconds=reply.seconds,
            error=reply.error,
            repeat=repeat,
            input_tokens=reply.input_tokens,
            output_tokens=reply.output_tokens,
            blocked_text=reply.text if blocked else None,
        )
