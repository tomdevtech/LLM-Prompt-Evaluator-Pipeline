"""Step 5: what changed between two runs?"""

from dataclasses import dataclass

from prompt_eval.release.scorecard import Scorecard


class NotComparable(ValueError):
    """More than the prompt changed, so a comparison would be meaningless."""


@dataclass(frozen=True)
class Change:
    """Old and new verdicts of one grader, or of whole cases.

    Attributes:
        name: Name of the grader.
        must_pass: Whether a failure fails the whole case.
        total: How many cases were compared.
        old_passed: How many of them passed in the old run.
        new_passed: How many of them passed in the new run.
        newly_failed: Ids of the cases that only passed in the old run.
        newly_fixed: Ids of the cases that only passed in the new run.
    """

    name: str
    must_pass: bool
    total: int
    old_passed: int
    new_passed: int
    newly_failed: list[str]
    newly_fixed: list[str]


class Comparison:
    """Compares a new run with an old one, case by case."""

    def __init__(self, old: Scorecard, new: Scorecard):
        """Check that only the prompt changed.

        Args:
            old: The run to compare with, e.g. the baseline.
            new: The run with the changed prompt.

        Raises:
            NotComparable: If model, guard, graders or cases do not match.
        """
        self.old = old
        self.new = new
        self.warnings: list[str] = []
        self._check()
        self.cases = [case for case in old.cases if case in new.cases]
        self.ungraded = [
            (case, grader)
            for case in self.cases
            for grader in old.verdicts[case]
            if old.passed(case, grader) is not None and new.passed(case, grader) is None
        ]

    def _check(self) -> None:
        """Refuse what makes the result wrong, warn about what is only left out."""
        old, new = self.old, self.new
        problems = []
        if old.name != new.name:
            problems.append(f"different use cases: {old.name} / {new.name}")
        if old.model != new.model:
            problems.append(f"different model settings: {old.model} / {new.model}")
        if old.guard != new.guard:
            problems.append("different guard settings")
        if old.grading and new.grading and old.grading != new.grading:
            problems.append("different grading settings, e.g. another judge")
        elif not (old.grading and new.grading):
            self.warnings.append("grading settings are not saved, so a changed judge would go unnoticed")
        if missing := set(old.cases) - set(new.cases):
            problems.append(f"{len(missing)} cases are missing in the new run, e.g. {min(missing)}")
        if changed := [case for case in old.cases if new.cases.get(case, old.cases[case]) != old.cases[case]]:
            problems.append(f"{len(changed)} cases were edited, e.g. {changed[0]}")
        if missing := set(old.must_pass) - set(new.must_pass):
            problems.append(f"graders are missing in the new run: {sorted(missing)}")
        if changed := [g for g in old.must_pass if new.must_pass.get(g, old.must_pass[g]) != old.must_pass[g]]:
            problems.append(f"must_pass was changed for: {changed}")
        if problems:
            raise NotComparable("; ".join(problems))
        if added := set(new.cases) - set(old.cases):
            self.warnings.append(f"{len(added)} new cases are not part of the comparison")
        if added := set(new.must_pass) - set(old.must_pass):
            self.warnings.append(f"new graders are not part of the comparison: {sorted(added)}")

    def graders(self) -> list[Change]:
        """Compare every grader. Only cases that were graded in both runs count.

        Returns:
            One change per grader of the old run.
        """
        changes = []
        for grader, must_pass in self.old.must_pass.items():
            verdicts = {case: (self.old.passed(case, grader), self.new.passed(case, grader)) for case in self.cases}
            verdicts = {case: pair for case, pair in verdicts.items() if None not in pair}
            changes.append(self._change(grader, must_pass, verdicts))
        return changes

    def overall(self, only: list[str] | None = None, strict: bool = False) -> Change:
        """Compare whole cases, judged by the must-pass graders both runs share.

        Args:
            only: Limit it to these cases, e.g. the critical ones.
            strict: Every repeat has to pass, not just most of them.

        Returns:
            The change of all chosen cases.
        """
        verdicts = {}
        for case in self.cases if only is None else only:
            shared = [g for g, must_pass in self.old.must_pass.items() if must_pass and g in self.old.verdicts[case]]
            verdicts[case] = tuple(
                not any(card.passed(case, grader, strict) is False for grader in shared) for card in (self.old, self.new)
            )
        return self._change("all must-pass graders", True, verdicts)

    @staticmethod
    def _change(name: str, must_pass: bool, verdicts: dict[str, tuple[bool, bool]]) -> Change:
        """Count the verdicts and collect the cases that changed."""
        return Change(
            name=name,
            must_pass=must_pass,
            total=len(verdicts),
            old_passed=sum(old for old, _ in verdicts.values()),
            new_passed=sum(new for _, new in verdicts.values()),
            newly_failed=[case for case, (old, new) in verdicts.items() if old and not new],
            newly_fixed=[case for case, (old, new) in verdicts.items() if new and not old],
        )

    def to_text(self) -> str:
        """Summarise the comparison for the terminal.

        Returns:
            A table with all graders and the cases that changed.
        """
        lines = [f"{self.old.prompt_version} ({self.old.created}) -> {self.new.prompt_version} ({self.new.created})"]
        lines += [f"Warning: {warning}" for warning in self.warnings]
        lines.append(f"\n{'grader':<24}{'old':>9}{'new':>9}{'fixed':>7}{'failed':>8}")
        for change in [self.overall(), *self.graders()]:
            old, new = (f"{count}/{change.total}" for count in (change.old_passed, change.new_passed))
            lines.append(
                f"{change.name:<24}{old:>9}{new:>9}{len(change.newly_fixed):>7}{len(change.newly_failed):>8}"
            )
        overall = self.overall()
        lines.append(f"\nNewly failed: {', '.join(overall.newly_failed) or 'none'}")
        lines.append(f"Newly fixed:  {', '.join(overall.newly_fixed) or 'none'}")
        return "\n".join(lines)
