"""The saved answers from step 3."""

import json
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Answer:
    """One answer of the model together with its test case.

    Attributes:
        id: Name of the test case.
        message: The customer message.
        text: The answer of the model.
        expected: What a good answer must contain.
        today: Fixed date and time of the case, empty if it has none.
        seconds: How long the model needed, None if not measured.
    """

    id: str
    message: str
    text: str
    expected: list[str]
    today: str = ""
    seconds: float | None = None


class AnswerLoader:
    """Reads result files of both variants: Python and promptfoo."""

    def load(self, path: Path) -> list[Answer]:
        """Load all answers and detect the file format."""
        results = json.loads(path.read_text(encoding="utf-8"))["results"]
        if isinstance(results, dict):
            return [self._from_promptfoo(row) for row in results["results"]]
        return [self._from_python(row) for row in results]

    def _from_python(self, row: dict) -> Answer:
        """Read one entry written by `run_python.py`."""
        return Answer(
            id=row["id"],
            message=row["message"],
            text=row["answer"],
            expected=row["expected"],
            today=row.get("today") or "",
            seconds=row.get("seconds"),
        )

    def _from_promptfoo(self, row: dict) -> Answer:
        """Read one entry written by promptfoo."""
        case = row["testCase"]
        if row.get("error"):
            raise ValueError(f"{case['description']} has no answer: {row['error']}")
        return Answer(
            id=case["description"],
            message=case["vars"]["message"],
            text=row["response"]["output"],
            expected=case["metadata"]["expected"],
            today=case["vars"]["today"],
            seconds=row["latencyMs"] / 1000,
        )
