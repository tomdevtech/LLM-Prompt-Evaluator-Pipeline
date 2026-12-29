"""Loads datasets of different formats into the common format."""

import csv
import io
import json
from pathlib import Path

import yaml

from prompt_eval.dataset.case import Case


class DatasetLoader:
    """Reads a dataset file and turns every row into a `Case`."""

    FIELDS = frozenset({"id", "question", "expected", "reference", "context"})

    def load(self, file: Path | str, fields: dict) -> list[Case]:
        """Load all cases of one file.

        Args:
            file: A `.yaml`, `.yml`, `.json`, `.jsonl` or `.csv` file with one entry per case.
            fields: Which column belongs to which field, e.g. `{"question": "instruction"}`.
                `context` takes a list of columns. Only `question` is required.

        Returns:
            One case per entry, in the order of the file.

        Raises:
            ValueError: If the mapping does not fit the file, a question is empty or an id appears twice.
        """
        file = Path(file)
        rows = self._read(file)
        self._check_fields(rows, fields, file)
        cases = [self._to_case(row, number, fields, file) for number, row in enumerate(rows, start=1)]
        self._check_ids(cases, file)
        return cases

    def load_all(self, datasets: list[dict]) -> list[Case]:
        """Load several files, each with its own mapping, into one list.

        Args:
            datasets: One entry per file with `file` and `fields`, see `load`.

        Returns:
            The cases of all files, in the given order.

        Raises:
            ValueError: If a file is wrong or an id appears in more than one file.
        """
        cases = [case for dataset in datasets for case in self.load(dataset["file"], dataset["fields"])]
        self._check_ids(cases, "all datasets")
        return cases

    def _read(self, file: Path) -> list[dict]:
        """Read the rows of the file, depending on its extension."""
        text = file.read_text(encoding="utf-8-sig")  # also accepts CSV files saved by Excel as UTF-8
        match file.suffix.lower():
            case ".yaml" | ".yml":
                rows = yaml.safe_load(text)
            case ".json":
                rows = json.loads(text)
            case ".jsonl":
                rows = [json.loads(line) for line in text.split("\n") if line.strip()]
            case ".csv":
                rows = list(csv.DictReader(io.StringIO(text, newline="")))
            case suffix:
                raise ValueError(f"{file}: format '{suffix}' is not supported")
        if not isinstance(rows, list) or not rows or not all(isinstance(row, dict) for row in rows):
            raise ValueError(f"{file}: expected a list with one entry per case")
        return rows

    def _check_fields(self, rows: list[dict], fields: dict, file: Path) -> None:
        """Find typos in the mapping before anything runs."""
        if "question" not in fields:
            raise ValueError(f"{file}: 'question' is missing in the field mapping")
        if unknown := set(fields) - self.FIELDS:
            raise ValueError(f"{file}: unknown fields {sorted(unknown)}, allowed are {sorted(self.FIELDS)}")
        if not isinstance(fields.get("context", []), list):
            raise ValueError(f"{file}: 'context' must be a list of columns")
        columns = {column for row in rows for column in row}
        wanted = {column for name, column in fields.items() if name != "context"} | set(fields.get("context", []))
        if missing := wanted - columns:
            raise ValueError(f"{file}: columns {sorted(missing)} do not exist")

    def _to_case(self, row: dict, number: int, fields: dict, file: Path) -> Case:
        """Apply the mapping to one row. Without an id, the row number is used."""

        def value(name: str):
            """Return the value of one of our fields, None if it is not mapped."""
            return row.get(fields[name]) if name in fields else None

        question = str(value("question") or "").strip()
        if not question:
            raise ValueError(f"{file}: entry {number} has no question")
        expected = value("expected") or []
        reference = value("reference")
        return Case(
            id=str(number if value("id") in (None, "") else value("id")),
            question=question,
            expected=[expected] if isinstance(expected, str) else list(expected),
            reference=str(reference) if reference not in (None, "") else None,
            context={
                column: str(row[column]) for column in fields.get("context", []) if row.get(column) not in (None, "")
            },
        )

    def _check_ids(self, cases: list[Case], file: Path | str) -> None:
        """Every id must be unique, otherwise results get mixed up."""
        seen = set()
        for case in cases:
            if case.id in seen:
                raise ValueError(f"{file}: id '{case.id}' appears more than once")
            seen.add(case.id)
