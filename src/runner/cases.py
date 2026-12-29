"""Test cases of a use case and how to load them."""

from dataclasses import dataclass
from pathlib import Path

import yaml


@dataclass(frozen=True)
class Case:
    """One customer message with everything needed to run and grade it later.

    Attributes:
        id: Unique name of the case.
        message: The customer message.
        expected: What a good answer must contain. Never shown to the model.
        source: File the case comes from, without extension.
        today: Fixed date and time, only set where it affects the answer.
        intent: Topic of the message, only set for the golden dataset.
    """

    id: str
    message: str
    expected: list[str]
    source: str
    today: str | None = None
    intent: str | None = None


class CaseLoader:
    """Reads the YAML test files of one use case."""

    def __init__(self, data_dir: Path):
        """Remember the folder with the test files, e.g. `src/data/support`."""
        self.data_dir = data_dir

    def load(self, names: list[str]) -> list[Case]:
        """Load the given files (without `.yaml`) in this order."""
        return [case for name in names for case in self._load_file(name)]

    def _load_file(self, name: str) -> list[Case]:
        """Turn every entry of one YAML file into a `Case`."""
        text = (self.data_dir / f"{name}.yaml").read_text(encoding="utf-8")
        return [Case(source=name, **entry) for entry in yaml.safe_load(text)]
