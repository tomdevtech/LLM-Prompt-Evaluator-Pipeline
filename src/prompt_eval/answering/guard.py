"""The interface for guards: they stop an answer before the customer sees it."""

from abc import ABC, abstractmethod

from prompt_eval.registry import Registry

guards = Registry("guard", "prompt_eval.answering.guards")


class Guard(ABC):
    """Checks every finished answer. A blocked answer is replaced by a fixed reply."""

    name: str

    def __init__(self, prompt: str, reply: str):
        """Remember what to protect and what to say instead.

        Args:
            prompt: The prompt version with unfilled gaps.
            reply: What the customer gets instead of a blocked answer.
        """
        self.prompt = prompt
        self.reply = reply

    @abstractmethod
    def blocks(self, answer: str) -> bool:
        """Decide whether the customer must not see this answer.

        Args:
            answer: The text of the model.

        Returns:
            True if the answer has to be replaced.
        """


def create_guard(settings: dict, prompt: str) -> Guard | None:
    """Create the guard from the config.

    Args:
        settings: The `guard` section: `type`, `reply` and the settings of this guard. Empty = no guard.
        prompt: The prompt version with unfilled gaps.

    Returns:
        The guard, None if there is none in the config.

    Raises:
        ValueError: If the type is unknown or a setting is missing or wrong.
    """
    if not settings:
        return None
    if missing := {"type", "reply"} - {name for name, value in settings.items() if value}:
        raise ValueError(f"guard: missing settings {sorted(missing)}")
    own = {name: value for name, value in settings.items() if name != "type"}
    try:
        return guards.get(settings["type"])(prompt, **own)
    except TypeError as error:  # a setting is missing or unknown
        raise ValueError(f"guard: {error}") from error
