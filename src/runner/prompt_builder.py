"""Builds the finished prompt from a template."""

from pathlib import Path

from jinja2 import Template

from cases import Case


class PromptBuilder:
    """Fills the gaps of one prompt version."""

    def __init__(self, prompt_file: Path, context: dict[str, str]):
        """Load the template.

        Args:
            prompt_file: The prompt version, e.g. `v1.txt`.
            context: Values that are the same for every case, e.g. the shop rules.
        """
        self.template = Template(prompt_file.read_text(encoding="utf-8"))
        self.context = context

    def build(self, case: Case) -> str:
        """Return the finished prompt for one case."""
        return self.template.render(message=case.message, today=case.today, **self.context)
