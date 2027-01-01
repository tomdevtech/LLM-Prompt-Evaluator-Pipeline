"""Connects engine and platform as chosen in the settings."""

from pathlib import Path

from prompt_eval.models.base import Engine, ModelSettings, engines, platforms


def create_engine(model: dict, engine: str, folder: Path) -> Engine:
    """Create everything that is needed to ask a model.

    Args:
        model: The `model` or `judge_model` section of the config.
        engine: Who sends the prompts, e.g. `python`.
        folder: The results folder. The engine gets its own folder inside.

    Returns:
        The engine, ready to use.

    Raises:
        ValueError: If a setting, the platform or the engine is wrong.
    """
    settings = ModelSettings.from_config(model)
    return engines.get(engine)(platforms.get(settings.platform)(settings), folder / engine)
