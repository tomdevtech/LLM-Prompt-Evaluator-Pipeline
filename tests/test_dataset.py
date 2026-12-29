"""Are all formats read the same way, and are wrong files refused?"""

import pytest

from prompt_eval import Case, DatasetLoader

FIELDS = {"id": "nr", "question": "text", "expected": "expected", "context": ["today"]}
CASE = Case(id="7", question="Hello?", expected=["Greeting"], context={"today": "Monday"})


@pytest.mark.parametrize(
    ("name", "text"),
    [
        ("a.yaml", "- {nr: 7, text: 'Hello?', expected: [Greeting], today: Monday}"),
        ("a.json", '[{"nr": 7, "text": "Hello?", "expected": ["Greeting"], "today": "Monday"}]'),
        ("a.jsonl", '{"nr": 7, "text": "Hello?", "expected": "Greeting", "today": "Monday"}\n\n'),
        ("a.csv", "\ufeffnr,text,expected,today\n7,Hello?,Greeting,Monday\n"),
    ],
)
def test_all_formats_give_the_same_case(tmp_path, name, text):
    file = tmp_path / name
    file.write_text(text, encoding="utf-8")
    assert DatasetLoader().load(file, FIELDS) == [CASE]


def test_missing_values(tmp_path):
    file = tmp_path / "a.yaml"
    file.write_text("- {text: One, today: Monday}\n- {text: Two}\n", encoding="utf-8")
    cases = DatasetLoader().load(file, {"question": "text", "context": ["today"]})
    assert cases == [Case("1", "One", context={"today": "Monday"}), Case("2", "Two")]


@pytest.mark.parametrize(
    ("text", "fields", "message"),
    [
        ("- {text: Hi}", {"id": "text"}, "'question' is missing"),
        ("- {text: Hi}", {"question": "txt"}, "do not exist"),
        ("- {text: Hi}", {"question": "text", "answer": "text"}, "unknown fields"),
        ("- {text: Hi}", {"question": "text", "context": "text"}, "must be a list"),
        ("- {text: ' '}", {"question": "text"}, "no question"),
        ("- {text: Hi, nr: 1}\n- {text: Ho, nr: 1}", {"question": "text", "id": "nr"}, "more than once"),
        ("text: Hi", {"question": "text"}, "expected a list"),
    ],
)
def test_wrong_files_are_refused(tmp_path, text, fields, message):
    file = tmp_path / "a.yaml"
    file.write_text(text, encoding="utf-8")
    with pytest.raises(ValueError, match=message):
        DatasetLoader().load(file, fields)


def test_unknown_format_is_refused(tmp_path):
    file = tmp_path / "a.txt"
    file.write_text("Hi", encoding="utf-8")
    with pytest.raises(ValueError, match="not supported"):
        DatasetLoader().load(file, {"question": "text"})


def test_ids_must_be_unique_across_files(tmp_path):
    for name in ("a.yaml", "b.yaml"):
        (tmp_path / name).write_text("- {text: Hi}", encoding="utf-8")
    datasets = [{"file": tmp_path / name, "fields": {"question": "text"}} for name in ("a.yaml", "b.yaml")]
    with pytest.raises(ValueError, match="more than once"):
        DatasetLoader().load_all(datasets)
