"""The two interfaces for models: where a model runs and who sends the prompts."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field, fields
from pathlib import Path

from prompt_eval.registry import Registry

platforms = Registry("platform", "prompt_eval.models.platforms")
engines = Registry("engine", "prompt_eval.models.engines")


@dataclass(frozen=True)
class Request:
    """One prompt for a model.

    Attributes:
        label: Shown as progress, e.g. the case id.
        prompt: The finished prompt. With `system`, only the message of the user.
        schema: JSON schema that the reply has to follow, None for free text.
        system: Our own instructions, separate from the message of the user. None = everything is in `prompt`.
    """

    label: str
    prompt: str
    schema: dict | None = None
    system: str | None = None

    @property
    def messages(self) -> list[dict[str, str]]:
        """The request in the chat format that most services use."""
        system = [{"role": "system", "content": self.system}] if self.system else []
        return [*system, {"role": "user", "content": self.prompt}]


@dataclass(frozen=True)
class Reply:
    """What came back from the model.

    Attributes:
        text: The reply, empty if the call failed.
        seconds: How long the call took. Measured by the engine.
        error: What went wrong, None if everything worked.
        input_tokens: Length of the prompt in tokens, None if the platform does not say.
        output_tokens: Length of the reply in tokens, None if the platform does not say.
    """

    text: str
    seconds: float = 0
    error: str | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None


@dataclass(frozen=True)
class ModelSettings:
    """A model and its settings. The same names work on every platform.

    Attributes:
        name: Name of the model on the platform.
        platform: Where the model runs, e.g. `ollama`.
        url: Address of the platform, None for its default.
        api_key_env: Name of the environment variable with the key. Never the key itself.
        temperature: 0 = as constant as possible.
        seed: Start value for randomness.
        max_tokens: Maximum length of the reply.
        options: Settings that only this platform knows. Passed on unchanged.
    """

    name: str
    platform: str = "ollama"
    url: str | None = None
    api_key_env: str | None = None
    temperature: float | None = None
    seed: int | None = None
    max_tokens: int | None = None
    options: dict = field(default_factory=dict)

    @classmethod
    def from_config(cls, settings: dict) -> "ModelSettings":
        """Read the settings and find typos.

        Args:
            settings: The `model` or `judge_model` section of the config.

        Returns:
            The checked settings.

        Raises:
            ValueError: If the name is missing or a setting or the platform is unknown.
        """
        allowed = {setting.name for setting in fields(cls)}
        if unknown := set(settings) - allowed:
            raise ValueError(
                f"model: unknown settings {sorted(unknown)}, allowed are {sorted(allowed)}. "
                "Settings that only one platform knows belong in 'options'"
            )
        if not settings.get("name"):
            raise ValueError("model: 'name' is missing")
        model = cls(**{**settings, "options": settings.get("options") or {}})
        platforms.get(model.platform)
        return model

    def given(self, **names: str) -> dict:
        """Collect the settings that have a value, with the names the platform uses.

        Args:
            **names: Our name and the name on the platform, e.g. `max_tokens="num_predict"`.

        Returns:
            The values by platform name, together with `options`.
        """
        values = {theirs: getattr(self, ours) for ours, theirs in names.items()}
        return {**{name: value for name, value in values.items() if value is not None}, **self.options}


class Platform(ABC):
    """Where a model runs. Knows how to talk to one kind of API."""

    name: str

    def __init__(self, settings: ModelSettings):
        """Remember the model.

        Args:
            settings: The model and its settings.
        """
        self.settings = settings

    @abstractmethod
    def ask(self, request: Request) -> Reply:
        """Send one prompt. Errors may be raised, the engine catches them and measures the time.

        Args:
            request: The prompt to send.

        Returns:
            The text of the model and, if known, the number of tokens.
        """

    def promptfoo_provider(self, schema: dict | None) -> dict:
        """Describe the model for promptfoo. Only needed for the engine `promptfoo`.

        Args:
            schema: JSON schema that the replies have to follow, None for free text.

        Returns:
            One entry for `providers` in a promptfoo config.

        Raises:
            ValueError: If the platform does not support promptfoo.
        """
        raise ValueError(f"the platform '{self.name}' does not work with the engine 'promptfoo'")


class Engine(ABC):
    """Who sends the prompts of a run."""

    name: str

    def __init__(self, platform: Platform, folder: Path):
        """Remember where the model runs.

        Args:
            platform: The platform with the model.
            folder: Where the engine may save its own files.
        """
        self.platform = platform
        self.folder = folder

    @abstractmethod
    def run(self, requests: list[Request]) -> list[Reply]:
        """Send all requests. A failed call does not stop the others.

        Args:
            requests: The prompts to send.

        Returns:
            One reply per request, in the same order.
        """
