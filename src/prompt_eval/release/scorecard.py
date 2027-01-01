"""The verdicts of one run without any texts. This is what gets compared."""

import hashlib
import json
from collections import defaultdict
from dataclasses import asdict, dataclass, field
from pathlib import Path

from prompt_eval.dataset.case import Case
from prompt_eval.reporting.run_result import RunResult


@dataclass(frozen=True)
class Scorecard:
    """Compact result of one run. A committed baseline is a saved scorecard.

    It contains no questions, answers or reasons, so no licensed dataset text ends up in the repo.

    Attributes:
        name: Name of the use case.
        prompt_version: The evaluated prompt version.
        created: When the run was made.
        model: Model name and options.
        grading: Settings of the graders, empty if the run did not save them.
        cases: Fingerprint per case. It changes when the case changes.
        must_pass: Per grader, whether a failure fails the whole case.
        verdicts: Per case and grader the share of passed repeats, None if it was not graded.
        guard: Settings of the guard, empty if there was none.
    """

    name: str
    prompt_version: str
    created: str
    model: dict
    grading: dict
    cases: dict[str, str]
    must_pass: dict[str, bool]
    verdicts: dict[str, dict[str, float | None]]
    guard: dict = field(default_factory=dict)

    @classmethod
    def from_run(cls, run: RunResult) -> "Scorecard":
        """Summarise a run. A failed model call counts as a failed grader named `answered`.

        Human labels are left out, because they belong to single answers and a new prompt gives new answers.

        Args:
            run: The run with its grades.

        Returns:
            The verdicts without any texts.
        """
        collected: dict[str, dict[str, list]] = defaultdict(lambda: defaultdict(list))
        must_pass = {"answered": True}
        for answer in run.answers:
            collected[answer.case.id]["answered"].append(answer.error is None)
        for grade in run.grades:
            if grade.method == "human":
                continue
            collected[grade.case_id][grade.grader].append(grade.passed)
            must_pass[grade.grader] = grade.must_pass
        return cls(
            name=run.name,
            prompt_version=run.prompt_version,
            created=run.created,
            model=run.model,
            grading={method: graders for method, graders in run.grading.items() if method != "human"},
            cases={answer.case.id: cls._fingerprint(answer.case) for answer in run.answers},
            must_pass=must_pass,
            verdicts={
                case: {grader: cls._share(passed) for grader, passed in graders.items()}
                for case, graders in collected.items()
            },
            guard=run.guard,
        )

    @classmethod
    def load(cls, file: Path) -> "Scorecard":
        """Read a committed baseline.

        Args:
            file: The baseline file.

        Returns:
            The saved scorecard.
        """
        return cls(**json.loads(Path(file).read_text(encoding="utf-8")))

    def save(self, file: Path) -> None:
        """Write the scorecard, e.g. as the new baseline. Git keeps the old versions.

        Args:
            file: The file to write. Missing folders are created.
        """
        file = Path(file)
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(json.dumps(asdict(self), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    def passed(self, case: str, grader: str, strict: bool = False) -> bool | None:
        """Decide whether a grader passed a case.

        Args:
            case: Id of the case.
            grader: Name of the grader.
            strict: All repeats must pass, not just more than half of them.

        Returns:
            True or False, None if it was not graded.
        """
        share = self.verdicts.get(case, {}).get(grader)
        if share is None:
            return None
        return share == 1 if strict else share > 0.5

    @staticmethod
    def _share(passed: list[bool | None]) -> float | None:
        """Share of passed repeats, ungraded ones are left out."""
        graded = [value for value in passed if value is not None]
        return round(sum(graded) / len(graded), 3) if graded else None

    @staticmethod
    def _fingerprint(case: Case) -> str:
        """Short hash of everything that makes up the case."""
        return hashlib.sha256(json.dumps(asdict(case), sort_keys=True).encode()).hexdigest()[:12]
