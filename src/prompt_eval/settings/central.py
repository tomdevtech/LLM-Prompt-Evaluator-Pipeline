"""Combines the central `config.yaml` with the settings of one use case."""

from pathlib import Path

import yaml

CENTRAL_FILE = Path("config.yaml")


class CentralConfig:
    """The settings that all use cases share. Values of the use case always win."""

    SECTIONS = frozenset({"usecase", "model", "judge_model", "run", "limits", "gate", "metrics"})
    RUN = frozenset({"engine", "repeats", "limit", "results_folder"})
    LIMITS = frozenset({"max_words", "max_seconds", "min_score"})

    def __init__(self, data: dict, file: Path | str = CENTRAL_FILE):
        """Remember the settings and find typos.

        Args:
            data: The content of the file.
            file: Where it comes from, shown in error messages.

        Raises:
            ValueError: If a setting is unknown.
        """
        self.usecase = data.get("usecase")
        self.model = data.get("model") or {}
        self.judge_model = data.get("judge_model") or {}
        self.run = data.get("run") or {}
        self.limits = data.get("limits") or {}
        self.gate = data.get("gate") or {}
        self.metrics = data.get("metrics")
        for where, settings, allowed in (
            ("", data, self.SECTIONS),
            ("run: ", self.run, self.RUN),
            ("limits: ", self.limits, self.LIMITS),
        ):
            if unknown := set(settings) - allowed:
                raise ValueError(f"{file}: {where}unknown settings {sorted(unknown)}, allowed are {sorted(allowed)}")

    @classmethod
    def load(cls, file: Path = CENTRAL_FILE) -> "CentralConfig":
        """Read the file. Without it, the use case has to contain everything itself.

        Args:
            file: The central settings file.

        Returns:
            The central settings, empty if the file does not exist.

        Raises:
            ValueError: If a setting is unknown.
        """
        return cls(yaml.safe_load(file.read_text(encoding="utf-8")) or {}, file) if file.exists() else cls({})

    def apply(self, usecase: dict) -> dict:
        """Complete the settings of a use case with the central ones.

        Args:
            usecase: The content of the use case file. It is not changed.

        Returns:
            The combined settings. Values of the use case win.
        """
        data = {**{name: value for name, value in self.run.items() if value is not None}, **usecase}
        if model := self._merge_model(self.model, usecase.get("model")):
            data["model"] = model
        if self.metrics:
            data.setdefault("metrics", self.metrics)
        data["gate"] = {**self.gate, **(usecase.get("gate") or {})}
        data["grading"] = self._apply_to_graders(usecase.get("grading") or {})
        return data

    @staticmethod
    def _merge_model(central: dict, own: dict | None) -> dict:
        """Combine two models value by value, also inside `options`. Options never move to another platform."""
        own = own or {}
        if own.get("platform", central.get("platform")) != central.get("platform"):
            central = {}
        model = {**central, **own}
        if options := {**(central.get("options") or {}), **(own.get("options") or {})}:
            model["options"] = options
        return model

    def _apply_to_graders(self, grading: dict) -> dict:
        """Give the active graders their limits and the judge its model."""
        grading = dict(grading)
        if grading.get("code"):
            code = grading["code"] = dict(grading["code"])
            self._fill(code, "max_length", max_words="max_words")
            self._fill(code, "max_seconds", seconds="max_seconds")
        if grading.get("judge"):
            judge = grading["judge"] = dict(grading["judge"])
            if model := self._merge_model(self.judge_model, judge.get("model")):
                judge["model"] = model
            if judge.get("score"):
                self._fill(judge, "score", min_score="min_score")
        return grading

    def _fill(self, graders: dict, name: str, **settings: str) -> None:
        """Add missing settings of one active grader from `limits`."""
        if name in graders and graders[name] is not False:  # false = switched off
            defaults = {key: self.limits[limit] for key, limit in settings.items() if limit in self.limits}
            graders[name] = {**defaults, **(graders[name] or {})}
