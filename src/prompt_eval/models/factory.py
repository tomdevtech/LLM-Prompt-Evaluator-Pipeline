"""Creates the model for the engine chosen in the settings."""

from pathlib import Path

from prompt_eval.models.base import Model
from prompt_eval.models.ollama_model import OllamaModel
from prompt_eval.models.promptfoo_model import PromptfooModel


def create_model(settings: dict, engine: str, folder: Path) -> Model:
    """Create a model for the chosen engine.

    Args:
        settings: Name and options of the model.
        engine: `python` or `promptfoo`.
        folder: Where promptfoo puts its files.

    Returns:
        The model, ready to use.
    """
    if engine == "promptfoo":
        return PromptfooModel(settings, folder)
    return OllamaModel(**settings)
