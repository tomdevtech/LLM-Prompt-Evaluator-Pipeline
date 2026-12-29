"""The settings of one use case."""

from dataclasses import MISSING, dataclass, field, fields
from pathlib import Path

import yaml


@dataclass(frozen=True)
class EvalConfig:
    """Everything that belongs to one use case.

    Paths are relative to the folder the program is started from, normally the repo root.

    Attributes:
        name: Name of the use case.
        datasets: One entry per file with `file` and `fields`, see `DatasetLoader`.
        prompt: The prompt version to evaluate.
        model: `name` of the model, everything else is passed to it as an option.
        context_files: Fixed texts for the prompt, e.g. the shop rules.
        question_variable: Name of the gap in the prompt that gets the question.
        grading: Which graders are active, see `Grading`.
        repeats: How often every case is answered, to find unstable cases.
        hints: What to try if a grader fails, shown in the report.
        baseline: File with the reference scores.
        gate: Rules for accepting a new prompt version, see `GateRules`.
        regressions: `file` for collected failures and an optional `note`.
    """

    name: str
    datasets: list[dict]
    prompt: Path
    model: dict
    context_files: dict[str, Path] = field(default_factory=dict)
    question_variable: str = "question"
    grading: dict = field(default_factory=dict)
    repeats: int = 1
    hints: dict[str, str] = field(default_factory=dict)
    baseline: Path | None = None
    gate: dict = field(default_factory=dict)
    regressions: dict = field(default_factory=dict)

    @property
    def case_variables(self) -> set[str]:
        """Names of the values that come from the cases, e.g. `today`."""
        return {column for dataset in self.datasets for column in dataset["fields"].get("context", [])}

    @classmethod
    def load(cls, file: Path | str) -> "EvalConfig":
        """Read and check the YAML file.

        Raises:
            ValueError: If a setting is missing or unknown.
        """
        data = yaml.safe_load(Path(file).read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError(f"{file}: expected settings like 'name: support'")
        cls._check(data, file)
        data["prompt"] = Path(data["prompt"])
        data["context_files"] = {name: Path(path) for name, path in data.get("context_files", {}).items()}
        if data.get("baseline"):
            data["baseline"] = Path(data["baseline"])
        return cls(**data)

    @classmethod
    def _check(cls, data: dict, file: Path | str) -> None:
        """Find missing settings and typos before anything runs."""
        allowed = {setting.name for setting in fields(cls)}
        required = {s.name for s in fields(cls) if s.default is MISSING and s.default_factory is MISSING}
        if missing := required - set(data):
            raise ValueError(f"{file}: missing settings {sorted(missing)}")
        if unknown := set(data) - allowed:
            raise ValueError(f"{file}: unknown settings {sorted(unknown)}, allowed are {sorted(allowed)}")
        if "name" not in data["model"]:
            raise ValueError(f"{file}: 'name' is missing in 'model'")
        repeats = data.get("repeats", 1)
        if not isinstance(repeats, int) or repeats < 1:
            raise ValueError(f"{file}: 'repeats' must be a whole number from 1")
        for dataset in data["datasets"]:
            if set(dataset) != {"file", "fields"}:
                raise ValueError(f"{file}: every dataset needs exactly 'file' and 'fields'")
