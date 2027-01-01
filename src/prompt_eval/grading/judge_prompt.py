"""The prompts for the judge."""

from pathlib import Path

from jinja2 import Environment, meta

from prompt_eval.answering.answerer import Answer
from prompt_eval.grading.grade import GraderContext


class JudgePrompt:
    """One prompt file of the judge.

    These gaps are always filled: `message` (the question of the case), `answer`, `expected`
    and `question` (what the judge has to decide). All others come from the config.
    """

    BUILT_IN = frozenset({"message", "answer", "expected", "question"})

    def __init__(
        self,
        file: Path | str,
        texts: dict[str, str],
        case_variables: set[str],
        extra: frozenset | set = frozenset(),
    ):
        """Load the template.

        Args:
            file: The prompt file.
            texts: Fixed texts per gap, e.g. the shop rules.
            case_variables: Gaps filled by the context of a case, e.g. `today`.
            extra: Gaps that get their value directly in `build`.

        Raises:
            ValueError: If the prompt has a gap that nobody fills.
        """
        source = Path(file).read_text(encoding="utf-8")
        environment = Environment()  # noqa: S701 - prompts are plain text, not HTML
        gaps = meta.find_undeclared_variables(environment.parse(source))
        if unknown := gaps - self.BUILT_IN - set(texts) - case_variables - extra:
            raise ValueError(f"{file}: nothing in the config fills the gaps {sorted(unknown)}")
        self.template = environment.from_string(source)
        self.texts = texts
        self.case_variables = case_variables

    @classmethod
    def create(cls, file: str, context: GraderContext, extra: frozenset | set = frozenset()) -> "JudgePrompt":
        """Load a prompt with the texts named in `grading.judge.context`.

        Args:
            file: The prompt file.
            context: Loaded texts and shared settings.
            extra: Gaps that get their value directly in `build`.

        Returns:
            The prompt, ready to use.

        Raises:
            ValueError: If a text is not in the context files.
        """
        names = context.shared.get("context") or {}
        if unknown := set(names.values()) - set(context.texts):
            raise ValueError(f"context: {sorted(unknown)} not in context_files")
        return cls(file, {gap: context.texts[name] for gap, name in names.items()}, context.case_variables, extra)

    def build(self, answer: Answer, question: str = "", **extra: str) -> str:
        """Fill all gaps for one answer.

        Args:
            answer: The answer to grade.
            question: What the judge has to decide.
            **extra: Values for the gaps named in `extra` of the constructor.

        Returns:
            The finished prompt.
        """
        case = answer.case
        return self.template.render(
            {
                **self.texts,
                **{name: case.context.get(name, "not given") for name in self.case_variables},
                "message": case.question,
                "answer": answer.text,
                "expected": "\n".join(f"- {text}" for text in case.expected) or "none given",
                "question": question,
                **extra,
            }
        )
