"""The file in which a human writes verdicts."""

from pathlib import Path

import yaml

from prompt_eval.answering.answerer import Answer
from prompt_eval.reporting.run_result import RunResult


class _Dumper(yaml.SafeDumper):
    """Writes empty values as nothing and long texts as blocks, so that the file is easy to fill in."""


_Dumper.add_representer(type(None), lambda dumper, _: dumper.represent_scalar("tag:yaml.org,2002:null", ""))
_Dumper.add_representer(
    str, lambda dumper, text: dumper.represent_scalar("tag:yaml.org,2002:str", text, style="|" if "\n" in text else None)
)


class LabelFile:
    """Verdicts by a human. A label belongs to one exact answer, so a changed answer needs a new one."""

    HEADER = (
        "# Write yes or no behind every 'passed': is this answer good enough for a customer?\n"
        "# 'reason' is optional. Decide before you look at the report, otherwise it influences you.\n"
    )

    def __init__(self, file: Path | str, note: str = ""):
        """Set the file.

        Args:
            file: The YAML file. It is created with the first answer.
            note: Text for its first lines, e.g. the source and licence of the texts.
        """
        self.file = Path(file)
        self.note = note

    def verdicts(self) -> dict[tuple[str, str], tuple[bool, str]]:
        """Read all labels that are filled in.

        Returns:
            Verdict and reason per answer, see `key`.

        Raises:
            ValueError: If a verdict is neither yes nor no.
        """
        verdicts = {}
        for row in self._rows():
            passed = row.get("passed")
            if passed is None:
                continue
            if not isinstance(passed, bool):
                raise ValueError(f"{self.file}: '{row['id']}' has passed: {passed}, allowed are yes and no")
            verdicts[self._key(row["id"], row["answer"])] = (passed, str(row.get("reason") or "no reason given"))
        return verdicts

    def add(self, run: RunResult, count: int) -> int:
        """Add answers that still need a label. Existing labels stay as they are.

        Half of them failed a must-pass check, if there are enough. Otherwise a few failures would hardly be seen.

        Args:
            run: The run with the answers.
            count: How many answers to add.

        Returns:
            How many were added.
        """
        rows = self._rows()
        known = {self._key(row["id"], row["answer"]) for row in rows}
        new = {self.key(a): a for a in run.answers if not a.error and self.key(a) not in known}
        chosen = self._choose(list(new.values()), run.failed, count)
        rows += [self._to_row(answer) for answer in chosen]
        if chosen:
            note = "".join(f"# {line}\n" for line in self.note.splitlines())
            body = yaml.dump(rows, Dumper=_Dumper, allow_unicode=True, sort_keys=False, width=1000)
            self.file.parent.mkdir(parents=True, exist_ok=True)
            self.file.write_text(f"{self.HEADER}{note}\n{body}", encoding="utf-8")
        return len(chosen)

    @classmethod
    def key(cls, answer: Answer) -> tuple[str, str]:
        """Identify an answer by its case and text.

        Args:
            answer: The answer.

        Returns:
            Id of the case and the text without extra spaces.
        """
        return cls._key(answer.case.id, answer.text)

    def _rows(self) -> list[dict]:
        """Read the file, empty if it does not exist yet."""
        return (yaml.safe_load(self.file.read_text(encoding="utf-8")) or []) if self.file.exists() else []

    @staticmethod
    def _key(case_id: str, text: str) -> tuple[str, str]:
        """Ignore spaces and line breaks, because editors change them."""
        return str(case_id), " ".join(str(text).split())

    @classmethod
    def _choose(cls, answers: list[Answer], failed: set[tuple[str, int]], count: int) -> list[Answer]:
        """Take half from the failed answers and half from the passed ones, in the order of the run."""
        bad = [answer for answer in answers if (answer.case.id, answer.repeat) in failed]
        good = [answer for answer in answers if (answer.case.id, answer.repeat) not in failed]
        from_bad = min(len(bad), max((count + 1) // 2, count - len(good)))
        chosen = cls._spread(bad, from_bad) + cls._spread(good, min(len(good), count - from_bad))
        return [answer for answer in answers if answer in chosen]

    @staticmethod
    def _spread(answers: list[Answer], count: int) -> list[Answer]:
        """Pick evenly, so that all topics of the dataset have a chance."""
        return [answers[number * len(answers) // count] for number in range(count)]

    @staticmethod
    def _to_row(answer: Answer) -> dict:
        """Write everything a human needs for the decision."""
        case = answer.case
        return {
            "id": case.id,
            "question": case.question,
            **({"context": case.context} if case.context else {}),
            "expected": case.expected,
            "answer": answer.text,
            "passed": None,
            "reason": None,
        }
