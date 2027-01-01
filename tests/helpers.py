"""Small building blocks for the tests."""

import json

from prompt_eval import Answer, Case
from prompt_eval.models.base import Engine, Reply, Request


class FakeEngine(Engine):
    """Replies with a function instead of a real model and remembers the requests."""

    def __init__(self, reply):
        """Set the function that turns a request into a text or a `Reply`."""
        self.reply = reply
        self.requests: list[Request] = []

    def run(self, requests: list[Request]) -> list[Reply]:
        """Answer every request in order."""
        self.requests += requests
        replies = [self.reply(request) for request in requests]
        return [reply if isinstance(reply, Reply) else Reply(reply, 0.5) for reply in replies]


def make_answer(text: str = "Hello", case_id: str = "a", seconds: float = 1, repeat: int = 1, **case) -> Answer:
    """Create an answer. Other values go to the case, e.g. `expected`."""
    return Answer(Case(**{"id": case_id, "question": "Hi", **case}), text, seconds, repeat=repeat)


def judge_reply(request: Request, passed: bool = True, score: int = 8, winner: str = "tie") -> str:
    """Fill every field that the schema asks for."""
    values = {"reason": "because", "passed": passed, "score": score, "winner": winner}
    return json.dumps({name: values.get(name, "English") for name in request.schema["properties"]})
