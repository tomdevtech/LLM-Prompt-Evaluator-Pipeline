"""Human labels, the agreement with the checks, and the metrics of a run."""

from dataclasses import replace

import pytest

from helpers import make_answer
from prompt_eval import Answer, Case, Grade, RunResult
from prompt_eval.grading.graders.human_graders import HumanGrader
from prompt_eval.labels.agreement import Agreement
from prompt_eval.labels.label_file import LabelFile
from prompt_eval.metrics.base import metrics
from prompt_eval.metrics.overview import Overview


def make_run(answers: list[Answer], grades: list[Grade], **values) -> RunResult:
    """Create a run of prompt v1."""
    run = RunResult("shop", "v1", {"name": "m"}, "2027-01-01_00-00-01", answers, grades)
    return replace(run, **values)


@pytest.fixture
def run() -> RunResult:
    """Ten answers, the first two failed the judge."""
    answers = [make_answer(f"Line one {number}\n\n  Line two: '€'  ", f"case_{number}") for number in range(10)]
    grades = [Grade(answer.case.id, "polite", "judge", number > 1, "") for number, answer in enumerate(answers)]
    return make_run(answers, grades)


def fill(file: LabelFile, verdict: str) -> None:
    """Write the same verdict behind every answer, like a human in an editor on Windows."""
    text = file.file.read_text(encoding="utf-8").replace("passed:\n", f"passed: {verdict}\n")
    file.file.write_bytes(text.replace("\n", "\r\n").encode())


def test_half_of_the_labels_are_failures_if_possible(tmp_path, run):
    file = LabelFile(tmp_path / "new" / "labels.yaml")
    assert file.add(run, 4) == 4
    ids = [row["id"] for row in file._rows()]
    assert ids[:2] == ["case_0", "case_1"]
    assert len(set(ids)) == 4
    assert file.add(run, 99) == 6, "every answer is only added once"
    assert file.add(run, 99) == 0


def test_labels_belong_to_one_exact_answer(tmp_path, run):
    file = LabelFile(tmp_path / "labels.yaml")
    file.add(run, 1)
    assert file.verdicts() == {}, "an empty label is no verdict"
    fill(file, "yes")
    grader = HumanGrader(file.file)
    [grade] = grader.grade(run.answers[0], [])
    assert (grade.grader, grade.method, grade.passed, grade.must_pass) == ("human", "human", True, False)
    assert grader.grade(replace(run.answers[0], text="Changed"), []) == []


def test_existing_labels_survive_new_ones(tmp_path, run):
    file = LabelFile(tmp_path / "labels.yaml")
    file.add(run, 1)
    fill(file, "no")
    file.add(run, 3)
    assert list(file.verdicts().values()) == [(False, "no reason given")]


def test_wrong_label_is_refused(tmp_path, run):
    file = LabelFile(tmp_path / "labels.yaml")
    file.add(run, 1)
    fill(file, "maybe")
    with pytest.raises(ValueError, match="'case_0' has passed: maybe, allowed are yes and no"):
        file.verdicts()


def test_agreement():
    verdicts = {  # human, judge, code
        "both_good": (True, True, True),
        "both_bad": (False, False, True),
        "alarm": (True, False, True),
        "miss": (False, True, True),
        "no_judge": (True, None, True),
    }
    grades = []
    for case, (human, judge, code) in verdicts.items():
        grades += [
            Grade(case, "human", "human", human, "", must_pass=False),
            Grade(case, "polite", "judge", judge, ""),
            Grade(case, "tone", "judge", False, "", must_pass=False),
            Grade(case, "prices", "code", code, ""),
            Grade(case, "numbers", "code", None, ""),
        ]
    grades.append(Grade("not_labelled", "polite", "judge", False, ""))
    agreement = Agreement(make_run([make_answer(case_id=case) for case in verdicts], grades))
    judge = agreement.methods["judge"]
    assert judge.agreed == ["both_good", "both_bad"]
    assert (judge.false_alarms, judge.misses, judge.not_graded) == (["alarm"], ["miss"], ["no_judge"])
    assert agreement.methods["code"].misses == ["both_bad", "miss"]
    assert agreement.alarms == {"polite": ["alarm"]}
    text = agreement.to_text()
    assert "Human labels: 5 (3 good, 2 bad)" in text
    assert "- polite: alarm" in text


def test_metrics():
    answers = [
        replace(make_answer("one two", "a", seconds=1), input_tokens=10, output_tokens=5),
        make_answer("one two three four", "b", seconds=3),
        Answer(Case("c", "Hi"), "", 60, "timeout"),
        make_answer("one two three", "d", seconds=2),
    ]
    grades = [
        Grade("a", "polite", "judge", False, ""),
        Grade("b", "tone", "judge", True, "", must_pass=False),
        Grade("b", "max_length", "code", False, "", must_pass=False),
        Grade("b", "score", "judge", True, "", score=8, must_pass=False),
        Grade("b", "human", "human", False, "", must_pass=False),
    ]
    run = make_run(answers, grades)
    assert {name: metrics.get(name)().compute(run) for name in metrics.names} == {
        "pass_rate": 0.5,
        "quality_rate": 0.5,
        "average_score": 8,
        "median_seconds": 2,
        "average_words": 3,
        "average_tokens": 15,
    }


def test_metrics_without_data():
    run = make_run([Answer(Case("c", "Hi"), "", 60, "timeout")], [])
    assert {metrics.get(name)().show(run) for name in metrics.names} == {"-"}


def test_overview_keeps_the_best_run_per_version_and_marks_differences(run):
    small = replace(run, answers=run.answers[:1], created="2027-01-01_00-00-03")
    v2 = replace(run, prompt_version="v2", created="2027-01-01_00-00-02")
    other = replace(run, prompt_version="v0", created="2027-01-01_00-00-00", model={"name": "other"})
    runs = Overview.best_runs([other, run, v2, small])
    assert runs == [other, run, v2], "a short test run must not hide the full one"
    text = Overview(runs, [metrics.get("pass_rate")()]).to_text()
    assert "v1      2027-01-01_00-00-01  10       80%" in text
    assert "* v0 (2027-01-01_00-00-00): different model settings" in text
    assert "* v1" not in text
