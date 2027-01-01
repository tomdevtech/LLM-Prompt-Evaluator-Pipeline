"""Keeps the bot from revealing its instructions."""

import re

from prompt_eval.answering.guard import Guard, guards


@guards.register("prompt_leak")
class PromptLeak(Guard):
    """Blocks answers that repeat a part of the prompt word for word.

    Filled gaps (e.g. the shop rules) and examples do not count, because the bot may use these texts. Translated or
    reworded instructions are not found.
    """

    NOT_SECRET = re.compile(r"<examples>.*?</examples>|\{\{.*?\}\}|\{%.*?%\}", re.DOTALL)

    def __init__(self, prompt: str, reply: str, min_words: int = 10):
        """Collect all word sequences of the instructions.

        Args:
            prompt: The prompt version with unfilled gaps.
            reply: What the customer gets instead of a blocked answer.
            min_words: So many words in a row must be the same.

        Raises:
            ValueError: If `min_words` is not a whole number from 1, or the fixed reply would be blocked itself.
        """
        super().__init__(prompt, reply)
        if not isinstance(min_words, int) or min_words < 1:
            raise ValueError("guard: 'min_words' must be a whole number from 1")
        self.min_words = min_words
        self.secret = {part for text in self.NOT_SECRET.split(prompt) for part in self._parts(text)}
        if self.blocks(reply):
            raise ValueError("guard: 'reply' repeats a part of the prompt")

    def blocks(self, answer: str) -> bool:
        """Look for a word sequence of the instructions. Case, punctuation and line breaks do not matter.

        Args:
            answer: The text of the model.

        Returns:
            True if the answer repeats the instructions.
        """
        return not self.secret.isdisjoint(self._parts(answer))

    def _parts(self, text: str) -> set[tuple[str, ...]]:
        """All sequences with `min_words` words."""
        words = re.findall(r"\w+", text.lower())
        return {tuple(words[i : i + self.min_words]) for i in range(len(words) - self.min_words + 1)}
