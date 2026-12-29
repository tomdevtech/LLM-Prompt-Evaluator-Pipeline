"""Connection to a local model in Ollama."""

import ollama


class OllamaModel:
    """A local model with fixed settings."""

    def __init__(self, name: str, options: dict):
        """Remember the model name and its settings, e.g. the temperature."""
        self.name = name
        self.options = options

    def generate(self, prompt: str) -> str:
        """Send one prompt to the model and return the answer."""
        response = ollama.chat(
            model=self.name,
            messages=[{"role": "user", "content": prompt}],
            options=self.options,
            think=False,
        )
        return response.message.content
