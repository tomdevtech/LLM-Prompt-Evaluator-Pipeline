"""Builds the finished prompt from a template."""

from pathlib import Path

from jinja2 import Environment, meta

from prompt_eval.dataset.case import Case
from prompt_eval.settings.config import EvalConfig

USER_LINE = "=== USER ==="


class PromptBuilder:
    """Fills the gaps of one prompt version.

    A line `=== USER ===` splits the prompt: everything above is sent as system message, everything below as user
    message. Without this line, the whole prompt is one user message.
    """

    def __init__(self, prompt: Path, context_files: dict[str, Path], question_variable: str, case_variables: set[str]):
        """Load the template and the fixed texts.

        Args:
            prompt: The prompt version, e.g. `v1.txt`.
            context_files: Texts that are the same for every case.
            question_variable: Name of the gap that gets the question.
            case_variables: Names of the values that come from the cases, e.g. `today`.

        Raises:
            ValueError: If the prompt has a gap that nobody fills, no gap for the question, or the question is
                in the system part.
        """
        source = prompt.read_text(encoding="utf-8")
        environment = Environment()  # noqa: S701 - prompts are plain text, not HTML
        gaps = meta.find_undeclared_variables(environment.parse(source))
        if question_variable not in gaps:
            raise ValueError(f"{prompt}: no gap for the question, expected {{{{ {question_variable} }}}}")
        if unknown := gaps - set(context_files) - case_variables - {question_variable}:
            raise ValueError(f"{prompt}: nothing in the config fills the gaps {sorted(unknown)}")
        system, user = self._split(source, prompt)
        if system and question_variable in meta.find_undeclared_variables(environment.parse(system)):
            raise ValueError(f"{prompt}: {{{{ {question_variable} }}}} must only be below the line '{USER_LINE}'")
        self.source = source
        self.template = environment.from_string(user)
        self.system_template = environment.from_string(system) if system else None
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
            The finished prompt, or only the user message if the prompt has a system part.
        """
        return self.template.render(self._values(case))

    def build_system(self, case: Case) -> str | None:
        """Build the system message, which never contains the question.

        Args:
            case: The test case.

        Returns:
            The finished system message, None if the prompt has no system part.
        """
        if self.system_template is None:
            return None
        values = self._values(case)
        del values[self.question_variable]
        return self.system_template.render(values)

    def _values(self, case: Case) -> dict:
        """Collect everything that can fill a gap."""
        return {**self.fixed_texts, **case.context, self.question_variable: case.question}

    @staticmethod
    def _split(source: str, prompt: Path) -> tuple[str | None, str]:
        """Split the template at the user line. This happens before any gap is filled, so a question cannot do it."""
        lines = source.splitlines()
        if USER_LINE not in lines:
            return None, source
        if lines.count(USER_LINE) > 1:
            raise ValueError(f"{prompt}: the line '{USER_LINE}' is only allowed once")
        position = lines.index(USER_LINE)
        return "\n".join(lines[:position]).strip(), "\n".join(lines[position + 1 :]).strip()
