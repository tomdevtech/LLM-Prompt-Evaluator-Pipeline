"""Step 6: keep failed cases, so that the same mistake is found again."""

from pathlib import Path

import yaml

from prompt_eval.dataset.case import Case


class RegressionFile:
    """A dataset of cases that failed once. Never touches the golden dataset."""

    HEADER = "# Failed cases, added with 'python -m prompt_eval regressions'. Checked by a human before adding.\n"

    def __init__(self, file: Path | str, note: str = ""):
        """Set the file.

        Args:
            file: The YAML file. It is created with the first case.
            note: Text for its first lines, e.g. the source and licence of the texts.
        """
        self.file = Path(file)
        self.note = note

    def add(self, cases: list[Case]) -> list[str]:
        """Add the cases that are not in the file yet.

        Args:
            cases: The cases to keep.

        Returns:
            The ids of the added cases.

        Raises:
            ValueError: If a context name of a case is reserved.
        """
        text = self.file.read_text(encoding="utf-8") if self.file.exists() else ""
        rows = yaml.safe_load(text) or []
        known = {row["id"] for row in rows}
        new = [case for case in cases if case.id not in known]
        rows += [self._to_row(case) for case in new]
        if new:
            note = "".join(f"# {line}\n" for line in self.note.splitlines())
            body = yaml.safe_dump(rows, allow_unicode=True, sort_keys=False, width=1000)
            self.file.write_text(f"{self.HEADER}{note}\n{body}", encoding="utf-8")
        return [case.id for case in new]

    @staticmethod
    def _to_row(case: Case) -> dict:
        """Write the case so that `DatasetLoader` can read it again."""
        row = {"id": case.id, "question": case.question}
        if clash := set(case.context) & {"id", "question", "expected", "reference"}:
            raise ValueError(f"{case.id}: context names {sorted(clash)} are reserved")
        row.update(case.context)
        if case.expected:
            row["expected"] = case.expected
        if case.reference:
            row["reference"] = case.reference
        return row
