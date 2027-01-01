"""Comparison, gate, pairwise judge and regressions."""

import json
from dataclasses import replace

import pytest
import yaml

from helpers import FakeEngine, judge_reply, make_answer
from prompt_eval import Case, DatasetLoader, Grade, RunResult
from prompt_eval.grading.judge_prompt import JudgePrompt
from prompt_eval.release.compare import Comparison, NotComparable
from prompt_eval.release.gate import Gate, GateRules
from prompt_eval.release.pairwise import PairwiseJudge
from prompt_eval.release.regressions import RegressionFile
from prompt_eval.release.scorecard import Scorecard


def make_card(passed: int, total: int = 100, **values) -> Scorecard:
    """Create a scorecard where the first cases pass the only grader."""
    ids = [f"case_{number}" for number in range(total)]
    verdicts = {case: {"g": 1.0 if number < passed else 0.0} for number, case in enumerate(ids)}
    card = Scorecard("shop", "v1", "now", {"name": "m"}, {"code": {}}, dict.fromkeys(ids, "x"), {"g": True}, verdicts)
    return replace(card, **values)


def make_run(verdicts: list[bool | None]) -> RunResult:
    """Create a run with one case, one grader and one verdict per repeat."""
    answers = [make_answer(repeat=number) for number in range(1, len(verdicts) + 1)]
    grades = [Grade("a", "g", "code", passed, "", repeat=number) for number, passed in enumerate(verdicts, start=1)]
    return RunResult("shop", "v1", {"name": "m"}, "now", answers, grades)


@pytest.mark.parametrize(
    ("verdicts", "passed", "strict"),
    [
        ([True], True, True),
        ([True, True, False], True, False),
        ([True, False], False, False),
        ([True, None], True, True),
        ([None], None, None),
    ],
)
def test_repeats_are_combined(verdicts, passed, strict):
    card = Scorecard.from_run(make_run(verdicts))
    assert card.passed("a", "g") is passed
    assert card.passed("a", "g", strict=True) is strict


def test_scorecard_survives_saving_and_contains_no_texts(tmp_path):
    run = make_run([True])
    card = Scorecard.from_run(replace(run, answers=[make_answer("Secret answer", question="Secret question")]))
    card.save(tmp_path / "new" / "base.json")
    assert Scorecard.load(tmp_path / "new" / "base.json") == card
    assert "Secret" not in (tmp_path / "new" / "base.json").read_text(encoding="utf-8")


def test_human_labels_do_not_change_the_comparison():
    run = make_run([True])
    human = Grade("a", "human", "human", False, "", must_pass=False)
    labelled = replace(run, grades=[*run.grades, human], grading={"human": {"labels": {}}})
    assert Scorecard.from_run(labelled) == Scorecard.from_run(run)


@pytest.mark.parametrize(
    "values",
    [
        {"name": "other"},
        {"model": {"name": "other"}},
        {"grading": {"judge": {}}},
        {"cases": {"case_0": "x"}},
        {"cases": {"case_0": "edited", "case_1": "x"}},
        {"must_pass": {}},
        {"must_pass": {"g": False}},
    ],
)
def test_only_the_prompt_may_change(values):
    with pytest.raises(NotComparable):
        Comparison(make_card(2, 2), make_card(2, 2, **values))


def test_new_cases_are_only_a_warning():
    comparison = Comparison(make_card(2, 2), make_card(2, 3))
    assert comparison.overall().total == 2
    assert len(comparison.warnings) == 1


def test_changes_are_listed():
    change = Comparison(make_card(1, 3), make_card(3, 3)).overall()
    assert (change.newly_fixed, change.newly_failed) == (["case_1", "case_2"], [])
    change = Comparison(make_card(3, 3), make_card(1, 3)).overall()
    assert (change.newly_fixed, change.newly_failed) == ([], ["case_1", "case_2"])


@pytest.mark.parametrize(
    ("rules", "new", "passed"),
    [
        ({"min_pass_rate": 0.5}, 50, True),
        ({"min_pass_rate": 0.5}, 49, False),
        ({"max_drop": 0.03}, 57, True),
        ({"max_drop": 0.03}, 56, False),
        ({"max_drop_per_grader": 0.05}, 55, True),
        ({"max_drop_per_grader": 0.05}, 54, False),
        ({"max_drop_per_grader": 0}, 59, True),
        ({"max_drop_per_grader": 0}, 58, False),
        ({"critical": ["case_5?"]}, 60, True),
        ({"critical": ["case_5?"]}, 59, False),
        ({"critical": ["case_9*"]}, 60, True),
        ({"critical": ["case_9*"], "critical_must_pass": True}, 60, False),
        ({"critical": ["typo_*"]}, 60, False),
    ],
)
def test_gate_rules(rules, new, passed):
    tolerant = {"max_drop": 1, "max_drop_per_grader": 1}
    gate = Gate(GateRules.from_config({**tolerant, **rules}))
    assert (gate.check(Comparison(make_card(60), make_card(new))) == []) is passed


def test_missing_verdicts_break_the_gate():
    old, new = make_card(2, 2), make_card(2, 2)
    new.verdicts["case_1"]["g"] = None
    comparison = Comparison(old, new)
    assert Gate(GateRules(max_ungraded=1)).check(comparison) == []
    assert Gate(GateRules(max_ungraded=0)).check(comparison)
    assert Gate(GateRules(max_ungraded=1, critical=["case_1"])).check(comparison)


def test_critical_case_must_pass_every_repeat():
    old, new = make_card(1, 1), make_card(1, 1)
    new.verdicts["case_0"]["g"] = 0.667
    comparison = Comparison(old, new)
    assert Gate(GateRules()).check(comparison) == []
    assert Gate(GateRules(critical=["case_0"])).check(comparison) == ["critical case newly failed: case_0"]


def test_unknown_gate_rule_is_refused():
    with pytest.raises(ValueError, match="min_rate"):
        GateRules.from_config({"min_rate": 1})


@pytest.mark.parametrize(
    ("reply", "version"),
    [
        (lambda request: judge_reply(request, winner="1" if "1: good" in request.prompt else "2"), "new"),
        (lambda request: judge_reply(request, winner="1"), "tie"),
        (lambda request: "no json", None),
    ],
)
def test_pairwise_needs_both_orders(tmp_path, reply, version):
    file = tmp_path / "pairwise.txt"
    file.write_text("1: {{ answer_1 }} 2: {{ answer_2 }}", encoding="utf-8")
    prompt = JudgePrompt(file, {}, set(), {"answer_1", "answer_2"})
    old, new = (
        replace(make_run([True]), answers=[make_answer(text), make_answer("same", "b")]) for text in ("bad", "good")
    )
    model = FakeEngine(reply)
    winners = PairwiseJudge(model, prompt).compare(old, new)
    assert [winner.version for winner in winners] == [version, "tie"]
    assert len(model.requests) == 2, "identical answers need no judge"


def test_regressions_can_be_loaded_again(tmp_path):
    case = Case("a", "Straße?", ["A"], "Sample", {"today": "Monday"})
    file = RegressionFile(tmp_path / "regressions.yaml", "Licence: X")
    assert file.add([case]) == ["a"]
    assert file.add([case, Case("b", "Hi")]) == ["b"]
    assert "# Licence: X" in file.file.read_text(encoding="utf-8")
    fields = {name: name for name in ("id", "question", "expected", "reference")} | {"context": ["today"]}
    assert DatasetLoader().load(file.file, fields) == [case, Case("b", "Hi")]
    assert len(yaml.safe_load(file.file.read_text(encoding="utf-8"))) == 2


def test_run_survives_saving(tmp_path):
    run = make_run([True, None])
    run.save(tmp_path)
    assert RunResult.load(tmp_path) == run
    assert "grades" not in json.loads((tmp_path / "answers.json").read_text(encoding="utf-8"))
