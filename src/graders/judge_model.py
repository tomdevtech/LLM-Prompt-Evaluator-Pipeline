"""Connection to the local model that acts as the judge."""

import json

import ollama


class JudgeModel:
    """Asks a local model and always gets JSON back."""

    OPTIONS = {"temperature": 0, "seed": 42, "num_ctx": 8192, "num_predict": 512}

    def __init__(self, name: str):
        """Remember the model name."""
        self.name = name

    def ask(self, prompt: str, verdict: dict) -> dict | None:
        """Ask one question.

        Args:
            prompt: The complete judge prompt.
            verdict: JSON schema of the verdict, e.g. `{"passed": {"type": "boolean"}}`.

        Returns:
            `reason` plus the verdict, or None if the reply was not valid JSON.
        """
        properties = {"reason": {"type": "string"}, **verdict}  # the reason first, so the judge thinks first
        response = ollama.chat(
            model=self.name,
            messages=[{"role": "user", "content": prompt}],
            options=self.OPTIONS,
            format={"type": "object", "properties": properties, "required": list(properties)},
            think=False,
        )
        try:
            return json.loads(response.message.content)
        except json.JSONDecodeError:
            return None
