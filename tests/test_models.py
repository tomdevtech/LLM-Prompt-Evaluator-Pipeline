"""Do platforms and engines translate requests and replies correctly? Ollama, httpx and promptfoo are replaced."""

import json
from types import SimpleNamespace

import httpx
import ollama
import pytest
import yaml
from jinja2 import Environment

from prompt_eval.models.base import ModelSettings, Platform, Reply, Request
from prompt_eval.models.engines.promptfoo_engine import PromptfooEngine
from prompt_eval.models.engines.python_engine import PythonEngine
from prompt_eval.models.factory import create_engine
from prompt_eval.models.platforms.ollama_platform import OllamaPlatform
from prompt_eval.models.platforms.openai_compatible_platform import OpenAICompatiblePlatform

OLLAMA = {"name": "m", "temperature": 0, "seed": 42, "max_tokens": 9, "options": {"num_ctx": 5, "think": True}}
OPENAI = {
    "platform": "openai_compatible",
    "url": "http://localhost:1/v1/",
    "name": "m",
    "temperature": 0,
    "seed": 42,
    "max_tokens": 9,
    "options": {"top_p": 1},
}
SCHEMA = {"type": "object", "properties": {"passed": {"type": "boolean"}}}


class EchoPlatform(Platform):
    """Repeats the prompt. Shows that a new platform only needs `ask`."""

    def ask(self, request: Request) -> Reply:
        """Fail for one prompt, repeat all others."""
        if request.prompt == "bad":
            raise ConnectionError("no connection")
        return Reply(request.prompt, input_tokens=1, output_tokens=2)


@pytest.fixture
def post(monkeypatch) -> list[dict]:
    """Replace the connection to an OpenAI compatible service and remember the calls."""
    calls = []

    def fake_post(url: str, **arguments) -> httpx.Response:
        calls.append({"url": url, **arguments})
        prompt = arguments["json"]["messages"][0]["content"]
        if prompt == "refused":
            return httpx.Response(429, text="too many requests")
        content = None if prompt == "empty" else "Hello"
        usage = {"prompt_tokens": 3, "completion_tokens": 4}
        return httpx.Response(200, json={"choices": [{"message": {"content": content}}], "usage": usage})

    monkeypatch.setattr(httpx, "post", fake_post)
    return calls


@pytest.mark.parametrize(("name", "engine"), [("python", PythonEngine), ("promptfoo", PromptfooEngine)])
@pytest.mark.parametrize(("model", "platform"), [(OLLAMA, OllamaPlatform), (OPENAI, OpenAICompatiblePlatform)])
def test_every_engine_works_with_every_platform(tmp_path, name, engine, model, platform):
    created = create_engine(model, name, tmp_path)
    assert isinstance(created, engine)
    assert isinstance(created.platform, platform)
    assert created.platform.promptfoo_provider(None)["id"].endswith(":chat:m")


def test_python_engine_continues_after_a_failed_call(tmp_path):
    engine = PythonEngine(EchoPlatform(ModelSettings("m")), tmp_path)
    bad, good = engine.run([Request("1", "bad"), Request("2", "good")])
    assert (bad.text, bad.error) == ("", "ConnectionError: no connection")
    assert (good.text, good.error, good.input_tokens, good.output_tokens) == ("good", None, 1, 2)
    assert good.seconds >= 0


def test_platform_without_promptfoo_is_an_error(tmp_path):
    EchoPlatform.name = "echo"
    with pytest.raises(ValueError, match="'echo' does not work with the engine 'promptfoo'"):
        PromptfooEngine(EchoPlatform(ModelSettings("m")), tmp_path).run([Request("1", "a")])


def test_ollama_gets_all_settings(monkeypatch):
    calls = []

    def fake_chat(self, **arguments):
        calls.append(arguments)
        return SimpleNamespace(message=SimpleNamespace(content="Hello"), prompt_eval_count=3, eval_count=4)

    monkeypatch.setattr(ollama.Client, "chat", fake_chat)
    platform = OllamaPlatform(ModelSettings.from_config(OLLAMA))
    assert platform.ask(Request("1", "Hi", SCHEMA)) == Reply("Hello", input_tokens=3, output_tokens=4)
    options = {"temperature": 0, "seed": 42, "num_predict": 9, "num_ctx": 5}
    assert calls == [
        {
            "model": "m",
            "messages": [{"role": "user", "content": "Hi"}],
            "options": options,
            "format": SCHEMA,
            "think": True,
        }
    ]
    assert platform.promptfoo_provider(SCHEMA) == {
        "id": "ollama:chat:m",
        "config": {**options, "think": True, "passthrough": {"format": SCHEMA}},
    }


def test_system_message_is_sent_separately(post, monkeypatch):
    calls = []

    def fake_chat(self, **arguments):
        calls.append(arguments["messages"])
        return SimpleNamespace(message=SimpleNamespace(content="Hello"), prompt_eval_count=3, eval_count=4)

    monkeypatch.setattr(ollama.Client, "chat", fake_chat)
    request = Request("1", "Hi", system="Be nice")
    OllamaPlatform(ModelSettings("m")).ask(request)
    OpenAICompatiblePlatform(ModelSettings.from_config(OPENAI)).ask(request)
    expected = [{"role": "system", "content": "Be nice"}, {"role": "user", "content": "Hi"}]
    assert calls == [expected]
    assert post[0]["json"]["messages"] == expected


def test_ollama_on_another_computer():
    platform = OllamaPlatform(ModelSettings("m", url="http://server:11434"))
    assert platform.promptfoo_provider(None)["env"] == {"OLLAMA_BASE_URL": "http://server:11434"}


def test_openai_compatible_gets_all_settings(post):
    platform = OpenAICompatiblePlatform(ModelSettings.from_config(OPENAI))
    assert platform.ask(Request("1", "Hi", SCHEMA)) == Reply("Hello", input_tokens=3, output_tokens=4)
    [call] = post
    assert call["url"] == "http://localhost:1/v1/chat/completions"
    assert call["headers"] == {}
    body = call["json"]
    assert body["response_format"]["json_schema"]["schema"] == {**SCHEMA, "additionalProperties": False}
    assert {name: body[name] for name in ("model", "temperature", "seed", "max_tokens", "top_p")} == {
        "model": "m",
        "temperature": 0,
        "seed": 42,
        "max_tokens": 9,
        "top_p": 1,
    }


@pytest.mark.parametrize(("prompt", "message"), [("refused", "status 429: too many"), ("empty", "no text")])
def test_openai_compatible_explains_errors(post, prompt, message):
    with pytest.raises(RuntimeError, match=message):
        OpenAICompatiblePlatform(ModelSettings.from_config(OPENAI)).ask(Request("1", prompt))


def test_api_key_is_sent_but_never_written(post, monkeypatch):
    monkeypatch.setenv("TEST_KEY", "secret")
    platform = OpenAICompatiblePlatform(ModelSettings.from_config({**OPENAI, "api_key_env": "TEST_KEY"}))
    platform.ask(Request("1", "Hi"))
    assert post[0]["headers"] == {"Authorization": "Bearer secret"}
    provider = platform.promptfoo_provider(None)
    assert provider["config"]["apiKeyEnvar"] == "TEST_KEY"
    assert "secret" not in str(provider)


def test_without_own_key_promptfoo_does_not_send_another_one():
    provider = OpenAICompatiblePlatform(ModelSettings.from_config(OPENAI)).promptfoo_provider(None)
    assert provider["config"]["apiKey"] == "not-needed", "otherwise promptfoo sends OPENAI_API_KEY to this address"


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"url": None}, "needs 'url'"),
        ({"api_key_env": "NOT_SET_ANYWHERE"}, "'NOT_SET_ANYWHERE' with the API key is not set"),
        ({"api_key": "secret"}, "unknown settings"),
        ({"name": ""}, "'name' is missing"),
    ],
)
def test_wrong_model_settings_are_refused(tmp_path, changes, message):
    with pytest.raises(ValueError, match=message):
        create_engine({**OPENAI, **changes}, "python", tmp_path)


def test_promptfoo_without_node_is_an_error(tmp_path, monkeypatch):
    monkeypatch.setattr("shutil.which", lambda _: None)
    with pytest.raises(RuntimeError, match=r"Node\.js"):
        create_engine(OLLAMA, "promptfoo", tmp_path).run([Request("1", "a")])


def test_promptfoo_does_not_run_placeholders_from_a_question(tmp_path):
    question = "{{ env.SECRET }} {% raw %} {# x #} {{ '{' }}{ 1 }}"
    [test] = create_engine(OLLAMA, "promptfoo", tmp_path)._config([Request("1", question)], None)["tests"]
    assert "{{ env.SECRET" not in test["vars"]["prompt"]
    assert Environment().from_string(test["vars"]["prompt"]).render() == question  # noqa: S701 - plain text


def test_promptfoo_gets_system_and_user_message_as_json(tmp_path):
    request = Request("1", 'Say "{{ env.SECRET }}"\n[x]', system="Be nice")
    [test] = create_engine(OLLAMA, "promptfoo", tmp_path)._config([request], None)["tests"]
    text = Environment().from_string(test["vars"]["prompt"]).render()  # noqa: S701 - plain text
    assert json.loads(text) == request.messages


def test_promptfoo_keeps_the_order(tmp_path, monkeypatch):
    def fake_start(self, config_name: str, result_name: str) -> str:
        config = yaml.safe_load((self.folder / config_name).read_text(encoding="utf-8"))
        rows = [
            {
                "testIdx": index,
                "latencyMs": 1500,
                "response": {
                    "output": test["vars"]["prompt"].upper(),
                    "tokenUsage": {"prompt": 3, "completion": 4},
                },
            }
            for index, test in enumerate(config["tests"])
        ]
        result = {"results": {"results": rows[::-1]}}
        (self.folder / result_name).write_text(json.dumps(result), encoding="utf-8")
        return ""

    monkeypatch.setattr(PromptfooEngine, "_start", fake_start)
    requests = [Request("1", "a"), Request("2", "b", SCHEMA), Request("3", "c")]
    replies = create_engine(OLLAMA, "promptfoo", tmp_path).run(requests)
    assert replies == [Reply(text, 1.5, None, 3, 4) for text in "ABC"]


def test_promptfoo_without_result_is_an_error(tmp_path, monkeypatch):
    monkeypatch.setattr(PromptfooEngine, "_start", lambda *_: "some output")
    with pytest.raises(RuntimeError, match="some output"):
        create_engine(OLLAMA, "promptfoo", tmp_path).run([Request("1", "a")])
