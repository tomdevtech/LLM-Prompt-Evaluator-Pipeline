"""Our own engine: asks the platform directly."""

import time
from dataclasses import replace

from prompt_eval.models.base import Engine, Reply, Request, engines


@engines.register("python")
class PythonEngine(Engine):
    """Sends one prompt after the other."""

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
            reply = self.platform.ask(request)
        except Exception as error:  # noqa: BLE001 - one failed call must not stop a long run
            reply = Reply("", error=f"{type(error).__name__}: {error}")
        return replace(reply, seconds=round(time.perf_counter() - start, 2))
