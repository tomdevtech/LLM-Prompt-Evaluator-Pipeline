"""Step 5: is the new version good enough?"""

from dataclasses import dataclass, field, fields
from fnmatch import fnmatch

from prompt_eval.release.compare import Change, Comparison


@dataclass(frozen=True)
class GateRules:
    """The rules from the `gate` section of the config.

    Attributes:
        min_pass_rate: Share of cases that must pass, no matter how good the baseline was.
        max_drop: How far the share of passed cases may fall below the baseline.
        max_drop_per_grader: The same for every must-pass grader. One lost case is always allowed.
        max_ungraded: How many verdicts may be missing that the baseline has.
        critical: Ids of critical cases, `*` is allowed, e.g. `payment_*`. None of them may newly fail.
        critical_must_pass: True means that every critical case has to pass, even if it failed before.
    """

    min_pass_rate: float = 0.0
    max_drop: float = 0.0
    max_drop_per_grader: float = 0.0
    max_ungraded: int = 0
    critical: list[str] = field(default_factory=list)
    critical_must_pass: bool = False

    @classmethod
    def from_config(cls, settings: dict) -> "GateRules":
        """Read the rules and find typos.

        Args:
            settings: The `gate` section of the config.

        Returns:
            The rules. What is not set keeps its default.

        Raises:
            ValueError: If a rule is unknown.
        """
        if unknown := set(settings) - {rule.name for rule in fields(cls)}:
            raise ValueError(f"unknown gate rules: {sorted(unknown)}")
        return cls(**settings)


class Gate:
    """Decides whether a run passes."""

    def __init__(self, rules: GateRules):
        """Remember the rules.

        Args:
            rules: When a run is good enough.
        """
        self.rules = rules

    def check(self, comparison: Comparison) -> list[str]:
        """Apply all rules.

        Args:
            comparison: The new run compared with the baseline.

        Returns:
            Every broken rule. An empty list means that the gate is passed.
        """
        rules = self.rules
        broken = []
        overall = comparison.overall()
        if overall.new_passed < rules.min_pass_rate * overall.total:
            broken.append(f"only {overall.new_passed}/{overall.total} cases passed, needed {rules.min_pass_rate:.0%}")
        if self._lost(overall) > rules.max_drop * overall.total:
            broken.append(f"passed cases fell from {overall.old_passed} to {overall.new_passed} of {overall.total}")
        for change in comparison.graders():
            allowed = max(1, rules.max_drop_per_grader * change.total)
            if change.must_pass and self._lost(change) > allowed:
                broken.append(f"{change.name} fell from {change.old_passed} to {change.new_passed} of {change.total}")
        if len(comparison.ungraded) > rules.max_ungraded:
            broken.append(f"{len(comparison.ungraded)} verdicts are missing, e.g. {comparison.ungraded[0]}")
        return broken + self._check_critical(comparison)

    def _check_critical(self, comparison: Comparison) -> list[str]:
        """Critical cases have no tolerance: every repeat has to pass."""
        for pattern in self.rules.critical:
            if not any(fnmatch(case, pattern) for case in comparison.cases):
                return [f"no case matches the critical pattern '{pattern}'"]
        critical = [c for c in comparison.cases if any(fnmatch(c, pattern) for pattern in self.rules.critical)]
        change = comparison.overall(only=critical, strict=True)
        broken = [f"critical case newly failed: {case}" for case in change.newly_failed]
        if self.rules.critical_must_pass and change.new_passed < change.total:
            broken.append(f"only {change.new_passed}/{change.total} critical cases passed")
        ungraded = {case for case, grader in comparison.ungraded if comparison.old.must_pass[grader]}
        return broken + [f"critical case not fully graded: {case}" for case in critical if case in ungraded]

    @staticmethod
    def _lost(change: Change) -> int:
        """How many passed cases were lost in total."""
        return change.old_passed - change.new_passed
