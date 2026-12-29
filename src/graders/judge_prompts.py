"""The prompts of the judge, stored as text files in `src/prompts/judge`."""

from pathlib import Path

from jinja2 import Template

from answers import Answer


class JudgePrompts:
    """Loads the judge prompts and fills their gaps."""

    def __init__(self, prompt_dir: Path, files: dict[str, str], rules: str):
        """Load all templates.

        Args:
            prompt_dir: Folder with the prompt files.
            files: Which file to use per task, e.g. `{"yes_no": "yes_no_v1.txt"}`.
            rules: The shop rules, the same for every prompt.
        """
        self.rules = rules
        self.templates = {
            task: Template((prompt_dir / file).read_text(encoding="utf-8")) for task, file in files.items()
        }

    def yes_no(self, answer: Answer, question: str) -> str:
        """Prompt for one yes/no question."""
        return self._render("yes_no", answer, answer=answer.text, question=question)

    def language(self, answer: Answer) -> str:
        """Prompt for the language check."""
        return self._render("language", answer, answer=answer.text)

    def score(self, answer: Answer) -> str:
        """Prompt for the mark from 1 to 10."""
        return self._render("score", answer, answer=answer.text)

    def pairwise(self, first: Answer, second: Answer) -> str:
        """Prompt for the comparison of two answers to the same message."""
        return self._render("pairwise", first, answer_1=first.text, answer_2=second.text)

    def _render(self, task: str, case: Answer, **values: str) -> str:
        """Fill the gaps that all prompts share plus the given ones."""
        return self.templates[task].render(
            shop_rules=self.rules,
            today=case.today or "not given",
            message=case.message,
            expected="\n".join(f"- {text}" for text in case.expected),
            **values,
        )
