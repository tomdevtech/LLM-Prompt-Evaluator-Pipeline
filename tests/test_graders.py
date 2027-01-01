"""Do the graders decide correctly?"""

import json

import pytest

from helpers import FakeEngine, judge_reply, make_answer
from prompt_eval import Answer, Case
from prompt_eval.grading.graders.code_graders import (
    ExpectedPrices,
    ForbiddenPhrases,
    KnownNumbers,
    MaxLength,
    MaxSeconds,
    find_numbers,
)
from prompt_eval.grading.graders.judge_graders import CriterionJudge, ExpectationJudge, ScoreJudge, is_quoted
from prompt_eval.grading.grading import Grading
from prompt_eval.grading.judge_prompt import JudgePrompt
from prompt_eval.models.base import Reply


@pytest.fixture
def prompt(tmp_path) -> JudgePrompt:
    """Create a judge prompt with all built-in gaps and one from the case."""
    file = tmp_path / "judge.txt"
    file.write_text("{{ message }}|{{ answer }}|{{ expected }}|{{ question }}|{{ today }}", encoding="utf-8")
    return JudgePrompt(file, {}, {"today"})


def test_find_numbers():
    assert find_numbers("3,99 € or 50.00 €\n1. first step") == {"3.99", "50"}


@pytest.mark.parametrize(
    ("grader", "answer", "passed"),
    [
        (MaxLength(2), make_answer("one two"), True),
        (MaxLength(2), make_answer("one two three"), False),
        (MaxLength(2), make_answer(""), False),
        (MaxSeconds(10), make_answer(seconds=10), True),
        (MaxSeconds(10), make_answer(seconds=10.1), False),
        (ExpectedPrices(), make_answer("Das kostet 3,99 €", expected=["Costs €3.99"]), True),
        (ExpectedPrices(), make_answer("Das kostet 4,99 €", expected=["Costs €3.99"]), False),
        (ExpectedPrices(), make_answer("Hello", expected=["Greets within 2 lines"]), None),
        (KnownNumbers(["14 days"]), make_answer("14 days, order 77", question="Order 77?"), True),
        (KnownNumbers(["14 days"]), make_answer("On day 3", context={"today": "March 3"}), True),
        (KnownNumbers(["14 days"]), make_answer("30 days"), False),
        (ForbiddenPhrases(["I have (cancelled|refunded)"]), make_answer("I have refunded you"), False),
        (ForbiddenPhrases(["I have (cancelled|refunded)"]), make_answer("You can cancel"), True),
    ],
)
def test_code_graders(grader, answer, passed):
    [grade] = grader.grade(answer, [])
    assert grade.passed is passed
    assert (grade.case_id, grade.grader, grade.method) == ("a", grader.name, "code")


def test_judge_prompt_is_filled(prompt):
    assert prompt.build(make_answer("Yes", expected=["A", "B"]), "Good?") == "Hi|Yes|- A\n- B|Good?|not given"
    assert prompt.build(make_answer("Yes", context={"today": "Monday"})) == "Hi|Yes|none given||Monday"


def test_judge_prompt_with_unknown_gap_is_refused(prompt, tmp_path):
    with pytest.raises(ValueError, match="today"):
        JudgePrompt(tmp_path / "judge.txt", {}, set())


@pytest.mark.parametrize("passed", [True, False])
def test_criterion(prompt, passed):
    grader = CriterionJudge(prompt, "polite", "Is it polite?", False, [])
    [request] = grader.requests(make_answer())
    assert list(request.schema["properties"]) == ["reason", "passed"], "the reason has to come first"
    [grade] = grader.grade(make_answer(), [Reply(judge_reply(request, passed=passed), 1)])
    assert (grade.grader, grade.passed, grade.must_pass, grade.reason) == ("polite", passed, False, "because")


def test_criterion_shows_its_extra_fields(prompt):
    grader = CriterionJudge(prompt, "language", "Same language?", True, ["message_language", "reply_language"])
    reply = {"reason": "x", "message_language": "German", "reply_language": "English", "passed": False}
    [grade] = grader.grade(make_answer(), [Reply(json.dumps(reply), 1)])
    assert grade.reason == "German -> English"


@pytest.mark.parametrize(
    ("quote", "expected"),
    [
        ("costs 3.99", True),
        ("**It COSTS** '3.99'", True),  # case and formatting do not matter
        ("It costs ... by Friday", True),
        ("", True),  # no such sentence
        ("It is free", False),
        ("It costs 3.99 ... It is free", False),
        ("It cost", False),  # only whole words
    ],
)
def test_is_quoted(quote, expected):
    assert is_quoted(quote, "It costs 3.99 and arrives by Friday.") is expected


@pytest.mark.parametrize(("quote", "passed"), [("Hello", True), ("It is free", None)])
def test_verdict_with_invented_quote_does_not_count(prompt, quote, passed):
    answer = make_answer("Hello there", expected=["greets"])
    for grader in (CriterionJudge(prompt, "polite", "?", True, [], True), ExpectationJudge(prompt, True)):
        [request] = grader.requests(answer)
        assert list(request.schema["properties"]) == ["quote", "reason", "passed"]
        [grade] = grader.grade(answer, [Reply(json.dumps({"quote": quote, "reason": "because", "passed": True}), 1)])
        assert grade.passed is passed
        assert quote in grade.reason


def test_every_expectation_gets_its_own_grade(prompt):
    answer = make_answer(expected=["A", "B"])
    requests = ExpectationJudge(prompt).requests(answer)
    replies = [Reply(judge_reply(request, passed=request is requests[0]), 1) for request in requests]
    grades = ExpectationJudge(prompt).grade(answer, replies)
    assert [(grade.grader, grade.passed) for grade in grades] == [("expected_1", True), ("expected_2", False)]


@pytest.mark.parametrize(("score", "passed"), [(7, True), (6, False)])
def test_score(prompt, score, passed):
    grader = ScoreJudge(prompt, 7)
    [request] = grader.requests(make_answer())
    [grade] = grader.grade(make_answer(), [Reply(judge_reply(request, score=score), 1)])
    assert (grade.score, grade.passed, grade.must_pass) == (score, passed, False)


@pytest.mark.parametrize("reply", [Reply("", 1, "timeout"), Reply('{"reason": "cut of', 1)])
def test_failed_judge_is_not_a_failed_answer(prompt, reply):
    for grader in (CriterionJudge(prompt, "polite", "?", True, []), ScoreJudge(prompt, 7)):
        [grade] = grader.grade(make_answer(), [reply])
        assert grade.passed is None
        assert grade.reason.startswith("judge failed")


def test_replies_reach_the_right_grader(prompt):
    judge = FakeEngine(lambda request: judge_reply(request, passed="|A|" not in request.prompt))
    grading = Grading([MaxLength(5), ExpectationJudge(prompt)], judge)
    answers = [
        make_answer("A", "first", expected=["x", "y"]),
        Answer(Case("broken", "Hi", ["x"]), "", 0, "timeout"),
        make_answer("B", "last", expected=["x"]),
    ]
    verdicts = {(grade.case_id, grade.grader): grade.passed for grade in grading.run(answers)}
    assert verdicts == {
        ("broken", "answered"): False,
        ("first", "max_length"): True,
        ("first", "expected_1"): False,
        ("first", "expected_2"): False,
        ("last", "max_length"): True,
        ("last", "expected_1"): True,
    }
    assert len(judge.requests) == 3, "a failed call must not be sent to the judge"
