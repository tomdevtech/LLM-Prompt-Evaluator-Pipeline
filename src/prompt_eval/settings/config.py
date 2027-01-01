"""The settings of one use case."""

from dataclasses import MISSING, dataclass, field, fields
from pathlib import Path

import yaml

from prompt_eval.models.base import ModelSettings, engines
from prompt_eval.settings.central import CentralConfig


@dataclass(frozen=True)
class EvalConfig:
    """Everything that belongs to one use case, completed with the central `config.yaml`.

    Paths are relative to the folder the program is started from, normally the repo root.

    Attributes:
        name: Name of the use case.
        datasets: One entry per file with `file` and `fields`, see `DatasetLoader`.
        prompt: The prompt version to evaluate.
        model: The model that writes the answers, see `ModelSettings`.
        context_files: Fixed texts for the prompt, e.g. the shop rules.
        question_variable: Name of the gap in the prompt that gets the question.
        grading: Which graders are active, see `Grading`.
        repeats: How often every case is answered, to find unstable cases.
        limit: Only use the first N cases, None for all.
        engine: Who sends the prompts, e.g. `python` or `promptfoo`.
        guard: Stops answers that the customer must not see, see `Guard`. Empty for no guard.
        results_folder: Where the runs are saved.
        hints: What to try if a grader fails, shown in the report.
        baseline: File with the reference scores.
        gate: Rules for accepting a new prompt version, see `GateRules`.
        regressions: `file` for collected failures and an optional `note`.
        metrics: Which numbers the overview of all versions shows, see `Metric`.
    """

    name: str
    datasets: list[dict]
    prompt: Path
    model: dict
    context_files: dict[str, Path] = field(default_factory=dict)
    question_variable: str = "question"
    grading: dict = field(default_factory=dict)
    repeats: int = 1
    limit: int | None = None
    engine: str = "python"
    guard: dict = field(default_factory=dict)
    results_folder: Path = Path("results")
    hints: dict[str, str] = field(default_factory=dict)
    baseline: Path | None = None
    gate: dict = field(default_factory=dict)
    regressions: dict = field(default_factory=dict)
    metrics: list[str] = field(default_factory=lambda: ["pass_rate"])

    @property
    def case_variables(self) -> set[str]:
        """Names of the values that come from the cases, e.g. `today`."""
        return {column for dataset in self.datasets for column in dataset["fields"].get("context", [])}

    @classmethod
    def load(cls, file: Path | str | None = None) -> "EvalConfig":
        """Read the use case, add the central settings and check everything.

        Args:
            file: The use case file. Without it, `usecase` from `config.yaml` is used.

        Returns:
            The checked settings.

        Raises:
            ValueError: If a setting is missing or unknown.
        """
        central = CentralConfig.load()
        file = file or central.usecase
        if not file:
            raise ValueError("no use case: set 'usecase' in config.yaml, or start from the repo root")
        data = yaml.safe_load(Path(file).read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError(f"{file}: expected settings like 'name: support'")
        data = central.apply(data)
        cls._check(data, file)
        data["prompt"] = Path(data["prompt"])
        data["context_files"] = {name: Path(path) for name, path in data.get("context_files", {}).items()}
        data["results_folder"] = Path(data.get("results_folder", "results"))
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
        ModelSettings.from_config(data["model"])
        repeats = data.get("repeats", 1)
        if not isinstance(repeats, int) or repeats < 1:
            raise ValueError(f"{file}: 'repeats' must be a whole number from 1")
        engines.get(data.get("engine", "python"))
        for dataset in data["datasets"]:
            if set(dataset) != {"file", "fields"}:
                raise ValueError(f"{file}: every dataset needs exactly 'file' and 'fields'")
