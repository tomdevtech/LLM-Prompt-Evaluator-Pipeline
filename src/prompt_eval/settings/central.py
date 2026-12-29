"""Combines the central `config.yaml` with the settings of one use case."""

from pathlib import Path

import yaml

CENTRAL_FILE = Path("config.yaml")


class CentralConfig:
    """The settings that all use cases share. Values of the use case always win."""

    SECTIONS = {"usecase", "model", "judge_model", "run", "limits", "gate"}
    RUN = {"engine", "repeats", "limit", "results_folder"}
    LIMITS = {"max_words", "max_seconds", "min_score"}

    def __init__(self, data: dict, file: Path | str = CENTRAL_FILE):
        """Remember the settings and find typos.

        Raises:
            ValueError: If a setting is unknown.
        """
        self.usecase = data.get("usecase")
        self.model = data.get("model") or {}
        self.judge_model = data.get("judge_model") or {}
        self.run = data.get("run") or {}
        self.limits = data.get("limits") or {}
        self.gate = data.get("gate") or {}
        for where, settings, allowed in (
            ("", data, self.SECTIONS),
            ("run: ", self.run, self.RUN),
            ("limits: ", self.limits, self.LIMITS),
        ):
            if unknown := set(settings) - allowed:
                raise ValueError(f"{file}: {where}unknown settings {sorted(unknown)}, allowed are {sorted(allowed)}")

    @classmethod
    def load(cls, file: Path = CENTRAL_FILE) -> "CentralConfig":
        """Read the file. Without it, the use case has to contain everything itself."""
        return cls(yaml.safe_load(file.read_text(encoding="utf-8")) or {}, file) if file.exists() else cls({})

    def apply(self, usecase: dict) -> dict:
        """Return the settings of the use case, completed with the central ones."""
        data = {**{name: value for name, value in self.run.items() if value is not None}, **usecase}
        if model := {**self.model, **(usecase.get("model") or {})}:
            data["model"] = model
        data["gate"] = {**self.gate, **(usecase.get("gate") or {})}
        data["grading"] = self._apply_to_graders(usecase.get("grading") or {})
        return data

    def _apply_to_graders(self, grading: dict) -> dict:
        """Give the active graders their limits and the judge its model."""
        grading = dict(grading)
        if grading.get("code"):
            code = grading["code"] = dict(grading["code"])
            self._fill(code, "max_length", max_words="max_words")
            self._fill(code, "max_seconds", seconds="max_seconds")
        if grading.get("judge"):
            judge = grading["judge"] = dict(grading["judge"])
            if model := {**self.judge_model, **(judge.get("model") or {})}:
                judge["model"] = model
            if judge.get("score"):
                self._fill(judge, "score", min_score="min_score")
        return grading

    def _fill(self, graders: dict, name: str, **settings: str) -> None:
        """Add missing settings of one active grader from `limits`."""
        if name in graders:
            defaults = {key: self.limits[limit] for key, limit in settings.items() if limit in self.limits}
            graders[name] = {**defaults, **(graders[name] or {})}
