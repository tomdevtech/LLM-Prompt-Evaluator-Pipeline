"""Prints and saves the grades."""

import json
from dataclasses import asdict
from pathlib import Path

from base import Grade


class Report:
    """Summary of one grading run."""

    def __init__(self, grades: list[Grade]):
        """Remember all grades of the run."""
        self.grades = grades

    def print_summary(self) -> None:
        """Print how many answers passed per grader."""
        print(f"\n{'method':<8}{'grader':<22}{'passed':>8}{'failed':>8}{'skipped':>9}")
        for method, name in dict.fromkeys((grade.method, grade.grader) for grade in self.grades):
            verdicts = [g.passed for g in self.grades if (g.method, g.grader) == (method, name)]
            print(
                f"{method:<8}{name:<22}{verdicts.count(True):>8}{verdicts.count(False):>8}{verdicts.count(None):>9}"
            )

    def print_failures(self) -> None:
        """Print every failed check with its reason."""
        print("\nFailures:")
        for grade in self.grades:
            if grade.passed is False:
                print(f"- {grade.answer_id} | {grade.method} | {grade.grader} | {grade.reason}")

    def save(self, path: Path) -> None:
        """Save all grades as JSON."""
        path.write_text(json.dumps([asdict(g) for g in self.grades], ensure_ascii=False, indent=2), encoding="utf-8")
        print("\nSaved to", path)
