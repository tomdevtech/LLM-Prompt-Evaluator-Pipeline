"""A small use case in a temporary folder, answered and graded by fake models."""

import json
from pathlib import Path

import pytest
import yaml

from helpers import FakeEngine, judge_reply

CENTRAL = {
    "usecase": "shop.yaml",
    "model": {"name": "answer-model", "temperature": 0},
    "judge_model": {"name": "judge-model", "temperature": 0},
    "run": {"engine": "python", "repeats": 1, "limit": None, "results_folder": "results"},
    "limits": {"max_words": 5, "max_seconds": 10, "min_score": 7},
    "gate": {"min_pass_rate": 0.5},
    "metrics": ["pass_rate", "average_words"],
}
USECASE = {
    "name": "shop",
    "datasets": [{"file": "cases.json", "fields": {"id": "id", "question": "text", "expected": "expected"}}],
    "prompt": "v1.txt",
    "context_files": {"rules": "rules.md"},
    "grading": {
        "code": {"max_length": None, "expected_prices": None, "known_numbers": {"sources": ["rules"]}},
        "judge": {
            "context": {"shop_rules": "rules"},
            "prompt": "judge.txt",
            "rubric": "rubric.yaml",
            "criteria": {"polite": None},
            "expectations": True,
            "score": {"prompt": "judge.txt"},
            "pairwise": "pairwise.txt",
        },
        "human": {"labels": {"file": "labels.yaml", "note": "Invented answers"}},
    },
    "baseline": "baselines/shop.json",
    "gate": {"critical": ["price*"]},
    "regressions": {"file": "regressions.yaml", "note": "Invented texts"},
}
CASES = [
    {"id": "price", "text": "What is shipping?", "expected": ["Shipping costs €3.99"]},
    {"id": "hello", "text": "Hello?", "expected": []},
]


class Shop:
    """The use case and its fake models. Change the attributes and call `write` to test something else."""

    def __init__(self):
        """Start with a use case that passes everything."""
        self.central = json.loads(json.dumps(CENTRAL))
        self.usecase = json.loads(json.dumps(USECASE))
        self.model = FakeEngine(lambda request: "It costs 3,99 €")
        self.judge = FakeEngine(judge_reply)

    def write(self) -> None:
        """Write both config files."""
        Path("config.yaml").write_text(yaml.safe_dump(self.central, sort_keys=False), encoding="utf-8")
        Path("shop.yaml").write_text(yaml.safe_dump(self.usecase, sort_keys=False), encoding="utf-8")

    def create_engine(self, model: dict, engine: str, folder: Path) -> FakeEngine:
        """Replace the real `create_engine`."""
        return self.model if model["name"] == "answer-model" else self.judge


@pytest.fixture
def shop(tmp_path, monkeypatch) -> Shop:
    """Create the use case and start in its folder."""
    monkeypatch.chdir(tmp_path)
    files = {
        "cases.json": json.dumps(CASES),
        "v1.txt": "{{ rules }}\n{{ question }}",
        "rules.md": "Shipping costs 3.99 euros.",
        "judge.txt": "{{ shop_rules }} {{ message }} {{ answer }} {{ expected }} {{ question }}",
        "pairwise.txt": "{{ message }} 1: {{ answer_1 }} 2: {{ answer_2 }}",
        "rubric.yaml": "must_pass:\n  - {id: polite, question: 'Is it polite?'}\n",
    }
    for name, text in files.items():
        Path(name).write_text(text, encoding="utf-8")
    shop = Shop()
    shop.write()
    for module in ("answering.answerer", "grading.grading", "release.pairwise"):
        monkeypatch.setattr(f"prompt_eval.{module}.create_engine", shop.create_engine)
    return shop
