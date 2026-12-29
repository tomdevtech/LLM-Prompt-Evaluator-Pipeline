"""Connection to the model. The only file that knows Ollama."""

import ollama


class OllamaModel:
    """A local model with fixed settings."""

    def __init__(self, name: str, **options):
        """Remember the model name and its options, e.g. `temperature=0`."""
        self.name = name
        self.options = options

    def generate(self, prompt: str, schema: dict | None = None) -> str:
        """Send one prompt and return the answer. With a JSON schema, the answer has exactly this shape."""
        response = ollama.chat(
            model=self.name,
            messages=[{"role": "user", "content": prompt}],
            options=self.options,
            format=schema,
            think=False,
        )
        return response.message.content
