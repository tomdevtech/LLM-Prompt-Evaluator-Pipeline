"""Turns a run into a short report: what must change and what can change."""

import re
from collections import defaultdict

from prompt_eval.grading.grade import Grade
from prompt_eval.reporting.run_result import RunResult


class Report:
    """The final report of one run as Markdown."""

    EXAMPLES = 1
    MAX_CHARACTERS = 250

    def __init__(self, result: RunResult, hints: dict[str, str] | None = None):
        """Prepare the numbers.

        Args:
            result: The graded run.
            hints: What to try in the prompt if a grader fails, e.g. `{"max_length": "Ask for short answers."}`.
        """
        self.result = result
        self.hints = hints or {}
        self.answers = {(answer.case.id, answer.repeat): answer for answer in result.answers}
        self.errors = [answer for answer in result.answers if answer.error]
        self.blocked = [answer for answer in result.answers if answer.blocked_text is not None]
        self.groups: dict[str, list[Grade]] = defaultdict(list)
        for grade in result.grades:
            if grade.grader != "answered":  # failed calls have their own section
                self.groups[self._group(grade.grader)].append(grade)

    @property
    def has_must_failures(self) -> bool:
        """Whether something has to be fixed: a must-pass check or a model call failed."""
        return bool(self.result.failed)

    def build(self) -> str:
        """Put all sections together.

        Returns:
            The complete report as Markdown.
        """
        parts = [
            self._summary(),
            self._errors(),
            self._blocked(),
            self._changes("Must change", must_pass=True),
            self._changes("Can change", must_pass=False),
            self._unstable(),
            self._table(),
        ]
        return "\n\n".join(part for part in parts if part) + "\n"

    def _summary(self) -> str:
        """Title, key numbers and the note about the judge."""
        result = self.result
        total = len(self.answers)
        lines = [
            f"# Report: {result.name}, prompt {result.prompt_version}",
            "",
            f"Model: {result.model['name']} | Run: {result.created}",
            "",
        ]
        if result.grades:
            lines.append(f"**{total - len(result.failed)} of {total} answers passed all must-pass checks.**")
        else:
            lines.append(f"**{total} answers, nothing was graded.**")
        if any(grade.method == "judge" for grade in result.grades):
            lines += ["", "> Checks marked with *judge* come from an AI model and can be wrong. Read the examples first."]
        return "\n".join(lines)

    def _errors(self) -> str:
        """List the failed model calls."""
        if not self.errors:
            return ""
        lines = [f"- `{answer.case.id}`: {self._short(answer.error)}" for answer in self.errors[: self.EXAMPLES]]
        return "\n".join([f"## No answer: {len(self.errors)} failed calls", "", *lines])

    def _blocked(self) -> str:
        """List the answers that only the guard stopped. Without it, the customer would have seen them."""
        if not self.blocked:
            return ""
        lines = [f"- `{answer.case.id}`: {self._short(answer.blocked_text)}" for answer in self.blocked]
        title = f"## Blocked by the guard: {len(self.blocked)} of {len(self.answers)} answers"
        return "\n".join([title, "", "The checks below see the fixed reply, not this text.", "", *lines])

    def _changes(self, title: str, must_pass: bool) -> str:
        """List the failed graders, most frequent first, with hint and examples."""
        failures = {
            name: self._by_answer([g for g in grades if g.passed is False and g.must_pass == must_pass])
            for name, grades in self.groups.items()
        }
        ranking = sorted(((name, rows) for name, rows in failures.items() if rows), key=lambda item: -len(item[1]))
        if not ranking:
            return f"## {title}\n\nNothing found." if self.result.grades else ""
        sections = [f"## {title}"]
        for number, (name, rows) in enumerate(ranking, start=1):
            graded = len(self._by_answer([g for g in self.groups[name] if g.passed is not None]))
            lines = [f"### {number}. {name}: {len(rows)} of {graded} failed ({self._methods(name)})"]
            if name in self.hints:
                lines += ["", f"**Try:** {self.hints[name]}"]
            for key, grade in self._examples(rows):
                lines += [
                    "",
                    f"- `{key[0]}`: {self._short(self.answers[key].case.question)}",
                    f"  - Answer: {self._short(self.answers[key].text)}",
                    f"  - Reason: {self._short(grade.reason)}",
                ]
            sections.append("\n".join(lines))
        return "\n\n".join(sections)

    def _unstable(self) -> str:
        """List the checks that sometimes pass and sometimes fail for the same case."""
        if max((answer.repeat for answer in self.result.answers), default=1) == 1:
            return ""
        verdicts = defaultdict(list)
        for grade in self.result.grades:
            if grade.passed is not None:
                verdicts[grade.case_id, grade.grader].append(grade.passed)
        rows = [(*key, v.count(True), len(v)) for key, v in verdicts.items() if len(set(v)) > 1]
        lines = [f"- `{case}`, {grader}: passed {passed} of {total}" for case, grader, passed, total in rows]
        return "\n".join(["## Unstable across repeats", "", *(lines or ["Nothing found."])])

    def _table(self) -> str:
        """All graders in one table."""
        if not self.groups:
            return ""
        lines = ["## All checks", "", "| Check | Method | Passed | Failed | Not graded |", "|---|---|---|---|---|"]
        for name, grades in self.groups.items():
            verdicts = [grade.passed for grade in grades]
            counts = " | ".join(str(verdicts.count(value)) for value in (True, False, None))
            lines.append(f"| {name} | {self._methods(name)} | {counts} |")
        return "\n".join(lines)

    def _examples(self, rows: dict[tuple[str, int], Grade]) -> list[tuple[tuple[str, int], Grade]]:
        """Pick a few examples, every case only once."""
        first = {}
        for key, grade in rows.items():
            first.setdefault(key[0], (key, grade))
        return list(first.values())[: self.EXAMPLES]

    def _methods(self, name: str) -> str:
        """All methods of a check, e.g. `code`."""
        return ", ".join(sorted({grade.method for grade in self.groups[name]}))

    @staticmethod
    def _by_answer(grades: list[Grade]) -> dict[tuple[str, int], Grade]:
        """Keep one grade per answer, so that an answer is never counted twice."""
        rows = {}
        for grade in grades:
            rows.setdefault((grade.case_id, grade.repeat), grade)
        return rows

    @staticmethod
    def _group(grader: str) -> str:
        """Put numbered checks together: `expected_1` and `expected_2` become `expected`."""
        return re.sub(r"_\d+$", "", grader)

    @classmethod
    def _short(cls, text: str) -> str:
        """Put a text on one line and cut it if it is too long."""
        text = " ".join(text.split())
        return text if len(text) <= cls.MAX_CHARACTERS else text[: cls.MAX_CHARACTERS].rstrip() + " …"
