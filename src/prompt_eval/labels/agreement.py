"""How far can the checks be trusted? Compares them with the verdicts of a human."""

from collections import defaultdict
from dataclasses import dataclass, field

from prompt_eval.grading.grade import Grade
from prompt_eval.reporting.run_result import RunResult


@dataclass
class MethodResult:
    """How well one method agrees with the human.

    Attributes:
        agreed: Answers with the same verdict.
        false_alarms: Answers that the human accepts, but the method does not.
        misses: Answers that the human rejects, but the method does not.
        not_graded: Answers without a complete verdict of the method.
    """

    agreed: list[str] = field(default_factory=list)
    false_alarms: list[str] = field(default_factory=list)
    misses: list[str] = field(default_factory=list)
    not_graded: list[str] = field(default_factory=list)


class Agreement:
    """Compares code and judge with the human labels of one run. Only must-pass checks count."""

    METHODS = ("code", "judge")

    def __init__(self, run: RunResult):
        """Compare all labelled answers.

        Args:
            run: A run whose grades contain the human labels.
        """
        grades: dict[tuple[str, int], list[Grade]] = defaultdict(list)
        for grade in run.grades:
            grades[grade.case_id, grade.repeat].append(grade)
        self.labels = {g.case_id + (f" ({g.repeat})" if g.repeat > 1 else ""): g for g in run.grades if g.method == "human"}
        self.methods = {method: MethodResult() for method in self.METHODS}
        self.alarms: dict[str, list[str]] = defaultdict(list)
        for name, label in self.labels.items():
            own = [grade for grade in grades[label.case_id, label.repeat] if grade.must_pass]
            for method, result in self.methods.items():
                self._compare(name, label.passed, self._verdict(own, method), result)
            if label.passed:
                for grade in own:
                    if grade.passed is False:
                        self.alarms[grade.grader].append(name)

    @staticmethod
    def _verdict(grades: list[Grade], method: str) -> bool | None:
        """Combine all checks of a method. None if there are none or the judge did not reply to one."""
        verdicts = [grade.passed for grade in grades if grade.method == method]
        if False in verdicts:
            return False
        if not verdicts or (method == "judge" and None in verdicts):
            return None
        return True

    @staticmethod
    def _compare(name: str, human: bool, machine: bool | None, result: MethodResult) -> None:
        """Sort one answer into the right list."""
        if machine is None:
            result.not_graded.append(name)
        elif machine == human:
            result.agreed.append(name)
        elif human:
            result.false_alarms.append(name)
        else:
            result.misses.append(name)

    def to_text(self) -> str:
        """Summarise the result for the terminal.

        Returns:
            A table with both methods and the answers with different verdicts.
        """
        good = sum(label.passed for label in self.labels.values())
        lines = [f"Human labels: {len(self.labels)} ({good} good, {len(self.labels) - good} bad)", ""]
        lines.append(f"{'method':<8}{'agrees':>9}{'false alarms':>14}{'misses':>8}{'not graded':>12}")
        for method, result in self.methods.items():
            graded = len(self.labels) - len(result.not_graded)
            agrees = f"{len(result.agreed)}/{graded}"
            counts = f"{len(result.false_alarms):>14}{len(result.misses):>8}{len(result.not_graded):>12}"
            lines.append(f"{method:<8}{agrees:>9}{counts}")
        if self.alarms:
            lines += ["", "Failed by a check, but good for you:"]
            lines += [f"- {check}: {', '.join(names)}" for check, names in sorted(self.alarms.items())]
        if misses := self.methods["judge"].misses:
            lines += ["", f"Bad for you, but passed by the judge: {', '.join(misses)}"]
        lines += ["", "'label' picks failed answers more often, so this is not the error rate for all answers."]
        return "\n".join(lines)
