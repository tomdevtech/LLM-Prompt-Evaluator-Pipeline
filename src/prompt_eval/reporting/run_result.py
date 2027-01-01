"""Everything that belongs to one evaluation run."""

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

from prompt_eval.answering.answerer import Answer
from prompt_eval.dataset.case import Case
from prompt_eval.grading.grade import Grade


@dataclass(frozen=True)
class RunResult:
    """Answers and grades of one run, together with the settings that produced them.

    Attributes:
        name: Name of the use case.
        prompt_version: File name of the prompt without extension, e.g. `v1`.
        model: Name and options of the model.
        created: Start of the run, e.g. `2027-01-31_14-05-09`.
        answers: All answers, including failed calls.
        grades: All grades, empty as long as nothing was graded.
        grading: Settings of the graders, so that only comparable runs are compared.
        guard: Settings of the guard, for the same reason. Empty if there was none.
    """

    name: str
    prompt_version: str
    model: dict
    created: str
    answers: list[Answer]
    grades: list[Grade] = field(default_factory=list)
    grading: dict = field(default_factory=dict)
    guard: dict = field(default_factory=dict)

    @property
    def folder_name(self) -> str:
        """Folder of this run inside `results`."""
        return f"{self.name}/{self.created}_{self.prompt_version}"

    @property
    def failed(self) -> set[tuple[str, int]]:
        """Case id and repeat of all answers that failed a must-pass check or were never created."""
        failed = {(grade.case_id, grade.repeat) for grade in self.grades if grade.must_pass and grade.passed is False}
        return failed | {(answer.case.id, answer.repeat) for answer in self.answers if answer.error}

    def save(self, folder: Path) -> None:
        """Write `answers.json` and, once there are grades, `grades.json`.

        Args:
            folder: The folder of the run. Created if it does not exist.
        """
        folder.mkdir(parents=True, exist_ok=True)
        data = asdict(self)
        grades = data.pop("grades")
        self._write(folder / "answers.json", data)
        if grades:
            self._write(folder / "grades.json", grades)

    @classmethod
    def load(cls, folder: Path) -> "RunResult":
        """Read a saved run. Works with or without grades.

        Args:
            folder: The folder of the run.

        Returns:
            The saved run.
        """
        data = json.loads((folder / "answers.json").read_text(encoding="utf-8"))
        data["answers"] = [Answer(**{**row, "case": Case(**row["case"])}) for row in data["answers"]]
        file = folder / "grades.json"
        grades = json.loads(file.read_text(encoding="utf-8")) if file.exists() else []
        return cls(**data, grades=[Grade(**row) for row in grades])

    @staticmethod
    def _write(file: Path, data: dict | list) -> None:
        """Write one JSON file."""
        file.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
