"""Do both engines translate requests and replies correctly? Ollama and promptfoo are replaced."""

import json
from types import SimpleNamespace

import ollama
import pytest
import yaml
from jinja2 import Environment

from prompt_eval.models.base import Reply, Request
from prompt_eval.models.factory import create_model
from prompt_eval.models.ollama_model import OllamaModel
from prompt_eval.models.promptfoo_model import PromptfooModel

SETTINGS = {"name": "m", "think": False, "temperature": 0, "seed": 42}


def test_factory_creates_the_chosen_engine(tmp_path):
    assert isinstance(create_model(SETTINGS, "python", tmp_path), OllamaModel)
    assert isinstance(create_model(SETTINGS, "promptfoo", tmp_path), PromptfooModel)


def test_ollama_gets_prompt_options_and_schema(monkeypatch):
    calls = []

    def fake_chat(**arguments):
        calls.append(arguments)
        return SimpleNamespace(message=SimpleNamespace(content="Hello"))

    monkeypatch.setattr(ollama, "chat", fake_chat)
    [reply] = OllamaModel(**SETTINGS).run([Request("1", "Hi", {"type": "object"})])
    assert (reply.text, reply.error) == ("Hello", None)
    assert reply.seconds >= 0
    assert calls == [
        {
            "model": "m",
            "messages": [{"role": "user", "content": "Hi"}],
            "options": {"temperature": 0, "seed": 42},
            "format": {"type": "object"},
            "think": False,
        }
    ]


def test_ollama_continues_after_a_failed_call(monkeypatch):
    def fake_chat(messages, **_):
        if messages[0]["content"] == "bad":
            raise ConnectionError("no connection")
        return SimpleNamespace(message=SimpleNamespace(content="Hello"))

    monkeypatch.setattr(ollama, "chat", fake_chat)
    replies = OllamaModel(**SETTINGS).run([Request("1", "bad"), Request("2", "good")])
    assert [(reply.text, reply.error) for reply in replies] == [
        ("", "ConnectionError: no connection"),
        ("Hello", None),
    ]


def test_promptfoo_without_node_is_an_error(tmp_path, monkeypatch):
    monkeypatch.setattr("shutil.which", lambda _: None)
    with pytest.raises(RuntimeError, match=r"Node\.js"):
        PromptfooModel(SETTINGS, tmp_path).run([Request("1", "a")])


def test_promptfoo_does_not_run_placeholders_from_a_question(tmp_path):
    question = "{{ env.SECRET }} {% raw %} {# x #} {{ '{' }}{ 1 }}"
    [test] = PromptfooModel(SETTINGS, tmp_path)._config([Request("1", question)], None)["tests"]
    assert "{{ env.SECRET" not in test["vars"]["prompt"]
    assert Environment().from_string(test["vars"]["prompt"]).render() == question  # noqa: S701 - plain text


def test_promptfoo_keeps_the_order(tmp_path, monkeypatch):
    def fake_start(self, config_name: str, result_name: str) -> str:
        config = yaml.safe_load((self.folder / config_name).read_text(encoding="utf-8"))
        rows = [
            {"testIdx": index, "latencyMs": 1500, "response": {"output": test["vars"]["prompt"].upper()}}
            for index, test in enumerate(config["tests"])
        ]
        result = {"results": {"results": rows[::-1]}}
        (self.folder / result_name).write_text(json.dumps(result), encoding="utf-8")
        return ""

    monkeypatch.setattr(PromptfooModel, "_start", fake_start)
    schema = {"type": "object", "properties": {"passed": {"type": "boolean"}}}
    requests = [Request("1", "a"), Request("2", "b", schema), Request("3", "c")]
    replies = PromptfooModel({"name": "m"}, tmp_path).run(requests)
    assert replies == [Reply("A", 1.5), Reply("B", 1.5), Reply("C", 1.5)]


def test_promptfoo_without_result_is_an_error(tmp_path, monkeypatch):
    monkeypatch.setattr(PromptfooModel, "_start", lambda *_: "some output")
    with pytest.raises(RuntimeError, match="some output"):
        PromptfooModel({"name": "m"}, tmp_path).run([Request("1", "a")])
