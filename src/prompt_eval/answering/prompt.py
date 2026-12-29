"""Builds the finished prompt from a template."""

from pathlib import Path

from jinja2 import Environment, meta

from prompt_eval.dataset.case import Case
from prompt_eval.settings.config import EvalConfig


class PromptBuilder:
    """Fills the gaps of one prompt version."""

    def __init__(self, prompt: Path, context_files: dict[str, Path], question_variable: str, case_variables: set[str]):
        """Load the template and the fixed texts.

        Args:
            prompt: The prompt version, e.g. `v1.txt`.
            context_files: Texts that are the same for every case.
            question_variable: Name of the gap that gets the question.
            case_variables: Names of the values that come from the cases, e.g. `today`.

        Raises:
            ValueError: If the prompt has a gap that nobody fills, or no gap for the question.
        """
        source = prompt.read_text(encoding="utf-8")
        environment = Environment()  # noqa: S701 - prompts are plain text, not HTML
        gaps = meta.find_undeclared_variables(environment.parse(source))
        if question_variable not in gaps:
            raise ValueError(f"{prompt}: no gap for the question, expected {{{{ {question_variable} }}}}")
        if unknown := gaps - set(context_files) - case_variables - {question_variable}:
            raise ValueError(f"{prompt}: nothing in the config fills the gaps {sorted(unknown)}")
        self.template = environment.from_string(source)
        self.fixed_texts = {name: path.read_text(encoding="utf-8") for name, path in context_files.items()}
        self.question_variable = question_variable

    @classmethod
    def from_config(cls, config: EvalConfig) -> "PromptBuilder":
        """Create the builder with the settings of a use case.

        Args:
            config: The settings of the use case.

        Returns:
            The builder with the loaded prompt.
        """
        return cls(config.prompt, config.context_files, config.question_variable, config.case_variables)

    def build(self, case: Case) -> str:
        """Put question, context and fixed texts into the template.

        Args:
            case: The test case.

        Returns:
            The finished prompt.
        """
        values = {**self.fixed_texts, **case.context, self.question_variable: case.question}
        return self.template.render(values)
