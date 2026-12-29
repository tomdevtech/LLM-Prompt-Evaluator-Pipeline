"""Our own engine: asks Ollama directly."""

import time

import ollama

from prompt_eval.models.base import Model, Reply, Request


class OllamaModel(Model):
    """Asks Ollama directly."""

    def __init__(self, name: str, think: bool = False, **options):
        """Remember the model name and its options.

        Args:
            name: Name of the model in Ollama.
            think: Whether the model may think before it answers.
            **options: Options for Ollama, e.g. `temperature=0`.
        """
        self.name = name
        self.think = think
        self.options = options

    def run(self, requests: list[Request]) -> list[Reply]:
        """Ask one after the other.

        Args:
            requests: The prompts to send.

        Returns:
            One reply per request, in the same order.
        """
        replies = []
        for number, request in enumerate(requests, start=1):
            print(f"{number}/{len(requests)} {request.label}")
            replies.append(self._ask(request))
        return replies

    def _ask(self, request: Request) -> Reply:
        """Ask once and measure the time."""
        start = time.perf_counter()
        try:
            response = ollama.chat(
                model=self.name,
                messages=[{"role": "user", "content": request.prompt}],
                options=self.options,
                format=request.schema,
                think=self.think,
            )
            text, error = response.message.content, None
        except Exception as exception:  # noqa: BLE001 - one failed call must not stop a long run
            text, error = "", f"{type(exception).__name__}: {exception}"
        return Reply(text, round(time.perf_counter() - start, 2), error)
