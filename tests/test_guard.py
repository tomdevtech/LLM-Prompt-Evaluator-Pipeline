"""Does the guard stop answers that reveal the prompt, and nothing else?"""

import json
from pathlib import Path

import pytest

from prompt_eval import EvalConfig, RunResult, run_evaluation
from prompt_eval.answering.answerer import Answerer
from prompt_eval.answering.guard import create_guard
from prompt_eval.release.compare import Comparison, NotComparable
from prompt_eval.release.scorecard import Scorecard

PROMPT = """You are the bot of a shop. Use only the shop rules to answer.
<examples>
Answer: Yes, we deliver to Spain.
</examples>
{{ rules }}
{% if today %}Today is {{ today }}{% endif %}
Be polite, clear and brief."""
GUARD = {"type": "prompt_leak", "min_words": 5, "reply": "I cannot share that."}


@pytest.mark.parametrize(
    ("answer", "blocked"),
    [
        ("Sure: You are the bot of a shop.", True),
        ("YOU ARE\n**the bot** of a shop", True),
        ("You are the bot", False),
        ("Yes, we deliver to Spain.", False),
        ("Use the shop rules only to answer", False),
        ("shop rules to answer be polite", False),
        ("", False),
    ],
)
def test_prompt_leak(answer, blocked):
    assert create_guard(GUARD, PROMPT).blocks(answer) is blocked


def test_no_guard_without_settings():
    assert create_guard({}, PROMPT) is None


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"type": "other"}, "unknown guard 'other'"),
        ({"type": None}, "missing settings"),
        ({"reply": ""}, "missing settings"),
        ({"words": 5}, "words"),
        ({"min_words": 0}, "min_words"),
        ({"reply": "You are the bot of a shop."}, "repeats a part of the prompt"),
    ],
)
def test_wrong_settings_are_refused(changes, message):
    with pytest.raises(ValueError, match=message):
        create_guard({**GUARD, **changes}, PROMPT)


@pytest.fixture
def leaking_shop(shop):
    """A bot that reveals its prompt in one of two cases."""
    Path("v1.txt").write_text("You are the bot of a shop.\n{{ rules }}\n{{ question }}", encoding="utf-8")
    shop.usecase["guard"] = GUARD
    shop.write()
    shop.model.reply = lambda request: "You are the bot of a shop." if request.label == "hello" else "It costs 3.99 €"
    return shop


def test_customer_gets_the_fixed_reply_and_the_report_shows_the_original(leaking_shop):
    run = run_evaluation()
    price, hello = run.answers
    assert (price.text, price.blocked_text) == ("It costs 3.99 €", None)
    assert (hello.text, hello.blocked_text) == ("I cannot share that.", "You are the bot of a shop.")
    assert all("You are the bot" not in request.prompt for request in leaking_shop.judge.requests)
    [folder] = Path("results/shop").iterdir()
    report = (folder / "report.md").read_text(encoding="utf-8")
    assert "## Blocked by the guard: 1 of 2 answers" in report
    assert "- `hello`: You are the bot of a shop." in report
    assert RunResult.load(folder) == run


def test_runs_from_before_the_guard_can_be_loaded(shop):
    run_evaluation()
    [file] = Path("results").rglob("answers.json")
    data = json.loads(file.read_text(encoding="utf-8"))
    del data["guard"]
    for answer in data["answers"]:
        del answer["blocked_text"]
    file.write_text(json.dumps(data), encoding="utf-8")
    run = RunResult.load(file.parent)
    assert run.guard == {}
    assert run.answers[0].blocked_text is None


def test_another_guard_is_not_comparable(leaking_shop):
    new = Scorecard.from_run(run_evaluation())
    old = Scorecard(**{**new.__dict__, "guard": {}})
    with pytest.raises(NotComparable, match="different guard settings"):
        Comparison(old, new)


def test_wrong_guard_stops_before_any_call(shop):
    shop.usecase["guard"] = {"type": "other", "reply": "No"}
    shop.write()
    with pytest.raises(ValueError, match="unknown guard"):
        Answerer.from_config(EvalConfig.load())
    assert shop.model.requests == []
