"""The complete program with fake models, started like on the command line."""

import json
import sys
from pathlib import Path

import pytest

from helpers import judge_reply
from prompt_eval.__main__ import main
from prompt_eval.models.base import Reply, Request


@pytest.fixture
def start(monkeypatch, shop):
    """Return a function that runs a command and returns the exit code."""

    def run(*arguments: str) -> int:
        monkeypatch.setattr(sys, "argv", ["prompt_eval", *arguments])
        return main()

    return run


def set_time(monkeypatch, second: int) -> None:
    """Give the next run its own folder, because the folder name only contains seconds."""

    class Clock:
        @staticmethod
        def now():
            return Clock()

        def strftime(self, _: str) -> str:
            return f"2027-01-01_00-00-0{second}"

    monkeypatch.setattr("prompt_eval.evaluation.datetime", Clock)


def test_run_writes_all_files(start, shop):
    assert start("run") == 0
    [folder] = Path("results/shop").iterdir()
    assert sorted(file.name for file in folder.iterdir()) == ["answers.json", "grades.json", "report.md"]
    assert shop.model.requests[0].prompt == "Shipping costs 3.99 euros.\nWhat is shipping?"
    grades = json.loads((folder / "grades.json").read_text(encoding="utf-8"))
    names = [grade["grader"] for grade in grades if grade["case_id"] == "price"]
    assert names == ["max_length", "expected_prices", "known_numbers", "polite", "expected_1", "score"]
    assert "**2 of 2 answers passed all must-pass checks.**" in (folder / "report.md").read_text(encoding="utf-8")


def test_failed_check_gives_exit_code_1(start, shop):
    shop.model.reply = lambda request: "It costs 5 €"
    assert start("run") == 1
    [report] = Path("results").rglob("report.md")
    assert "expected_prices: 1 of 1 failed" in report.read_text(encoding="utf-8")


def test_quality_failure_gives_exit_code_0(start, shop):
    shop.model.reply = lambda request: "It costs 3.99 and this answer is far too long"
    assert start("run") == 0


def test_one_failed_call_does_not_stop_the_run(start, shop):
    shop.model.reply = lambda request: Reply("", 1, "timeout") if request.label == "hello" else "3.99"
    assert start("run") == 1
    [report] = Path("results").rglob("report.md")
    assert "No answer: 1 failed calls" in report.read_text(encoding="utf-8")


def test_no_answer_at_all_gives_exit_code_2(start, shop):
    shop.model.reply = lambda request: Reply("", 1, "connection refused")
    assert start("run") == 2


def test_wrong_setting_gives_exit_code_2_before_any_call(start, shop, capsys):
    shop.usecase["grading"]["code"]["typo"] = None
    shop.write()
    assert start("run") == 2
    assert "typo" in capsys.readouterr().err
    assert shop.model.requests == []


def test_limit_and_repeats(start, shop):
    shop.usecase["repeats"] = 3
    shop.write()
    assert start("run", "--limit", "1") == 0
    assert [request.label for request in shop.model.requests] == ["price"] * 3


def test_grade_uses_the_saved_answers(start, shop):
    start("run")
    shop.judge.reply = lambda request: judge_reply(request, passed=False)
    assert start("grade") == 1
    assert len(shop.model.requests) == 2, "the answer model must not be asked again"


def test_answers_survive_a_crash_while_grading(start, shop):
    def crash(request: Request) -> str:
        raise RuntimeError("judge crashed")

    shop.judge.reply = crash
    assert start("run") == 2
    shop.judge.reply = judge_reply
    assert start("grade") == 0


def test_from_baseline_to_regression(start, shop, monkeypatch, capsys):
    set_time(monkeypatch, 1)
    start("run")
    assert start("gate") == 2, "there is no baseline yet"
    assert start("baseline") == 0
    assert start("gate") == 0

    set_time(monkeypatch, 2)
    shop.model.reply = lambda request: "It costs 5 €"
    start("run")
    capsys.readouterr()
    assert start("compare", "--judge") == 0
    assert "old wins 0, new wins 0, tie 2" in capsys.readouterr().out
    assert start("gate") == 1
    assert "critical case newly failed: price" in capsys.readouterr().out
    assert start("baseline") == 1, "a worse run must not become the baseline"

    assert start("regressions") == 0
    assert start("regressions", "--add", "price") == 0
    assert "What is shipping?" in Path("regressions.yaml").read_text(encoding="utf-8")
    assert start("regressions", "--add", "unknown") == 2
    assert start("baseline", "--force") == 0


def test_from_labels_to_agreement(start, shop, capsys):
    start("run")
    assert start("agreement") == 2, "there are no labels yet"
    assert start("label", "--count", "0") == 2
    assert start("label") == 0
    labels = Path("labels.yaml")
    assert "# Invented answers" in labels.read_text(encoding="utf-8")
    labels.write_text(labels.read_text(encoding="utf-8").replace("passed:", "passed: no", 1), encoding="utf-8")

    asked = len(shop.judge.requests)
    capsys.readouterr()
    assert start("agreement") == 0
    assert start("agreement") == 0, "a second start must not add the labels twice"
    assert "Human labels: 1 (0 good, 1 bad)" in capsys.readouterr().out
    assert len(shop.judge.requests) == asked, "no model is needed"
    [report] = Path("results").rglob("report.md")
    assert "| human | human | 0 | 1 | 0 |" in report.read_text(encoding="utf-8")


def test_metrics_of_all_versions(start, shop, monkeypatch, capsys):
    assert start("metrics") == 2, "there is no run yet"
    set_time(monkeypatch, 1)
    start("run")
    Path("v2.txt").write_text("{{ rules }} {{ question }}", encoding="utf-8")
    shop.usecase["prompt"] = "v2.txt"
    shop.write()
    shop.model.reply = lambda request: "It costs 5 €"
    set_time(monkeypatch, 2)
    start("run")
    capsys.readouterr()
    assert start("metrics") == 0
    header, v1, v2 = capsys.readouterr().out.splitlines()
    assert header.split() == ["prompt", "run", "answers", "pass_rate", "average_words"]
    assert v1.split() == ["v1", "2027-01-01_00-00-01", "2", "100%", "4"]
    assert v2.split()[0::3] == ["v2", "0%"]
