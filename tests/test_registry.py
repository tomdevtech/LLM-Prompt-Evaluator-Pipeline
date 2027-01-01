"""Are implementations found by name, without a list that somebody has to keep?"""

import sys

import pytest

from prompt_eval.answering.guard import guards
from prompt_eval.grading.grade import METHODS
from prompt_eval.metrics.base import metrics
from prompt_eval.models.base import engines, platforms
from prompt_eval.registry import Registry


def test_everything_is_found():
    assert platforms.names == ["ollama", "openai_compatible"]
    assert engines.names == ["promptfoo", "python"]
    assert guards.names == ["prompt_leak"]
    assert METHODS["judge"].names == ["criteria", "expectations", "score"]
    assert METHODS["human"].names == ["labels"]
    assert {"max_length", "known_numbers"} <= set(METHODS["code"].names)
    assert {"pass_rate", "average_tokens"} <= set(metrics.names)


def test_a_new_file_is_enough(tmp_path, monkeypatch):
    package = tmp_path / "own_parts"
    package.mkdir()
    (package / "__init__.py").write_text("", encoding="utf-8")
    code = "import builtins\n\n\n@builtins.test_registry.register('mine')\nclass Mine:\n    pass\n"
    (package / "new.py").write_text(code, encoding="utf-8")
    registry = Registry("part", "own_parts")
    monkeypatch.syspath_prepend(tmp_path)
    monkeypatch.setattr("builtins.test_registry", registry, raising=False)
    try:
        assert registry.get("mine").name == "mine"
    finally:
        for name in ("own_parts", "own_parts.new"):
            sys.modules.pop(name, None)


def test_wrong_names_are_refused():
    with pytest.raises(ValueError, match=r"unknown engine 'x', allowed are \['promptfoo', 'python'\]"):
        engines.get("x")
    with pytest.raises(ValueError, match="'python' exists twice"):
        engines.register("python")(object)
