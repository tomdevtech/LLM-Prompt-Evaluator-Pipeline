"""The interface for all models."""

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True)
class Request:
    """One prompt for a model.

    Attributes:
        label: Shown as progress, e.g. the case id.
        prompt: The finished prompt.
        schema: JSON schema that the reply has to follow, None for free text.
    """

    label: str
    prompt: str
    schema: dict | None = None


@dataclass(frozen=True)
class Reply:
    """What came back from the model.

    Attributes:
        text: The reply, empty if the call failed.
        seconds: How long the call took.
        error: What went wrong, None if everything worked.
    """

    text: str
    seconds: float
    error: str | None = None


class Model(ABC):
    """A model with fixed settings. Every engine has the same shape, so they can be swapped."""

    @abstractmethod
    def run(self, requests: list[Request]) -> list[Reply]:
        """Send all requests. A failed call does not stop the others.

        Args:
            requests: The prompts to send.

        Returns:
            One reply per request, in the same order.
        """
