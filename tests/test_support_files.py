"""Do the real files of the use cases fit together? No model is asked."""

import re
from fnmatch import fnmatch
from pathlib import Path

import pytest

from prompt_eval import DatasetLoader, EvalConfig
from prompt_eval.answering.prompt import PromptBuilder
from prompt_eval.grading.grading import Grading
from prompt_eval.release.gate import GateRules
from prompt_eval.release.pairwise import PairwiseJudge

ROOT = Path(__file__).parent.parent
SUPPORT = "src/configs/support.yaml"
HOLDOUT = "src/data/support/holdout_v1.yaml"


@pytest.fixture(autouse=True)
def start_in_repo_root(monkeypatch):
    """Paths in the configs are relative to the repo root."""
    monkeypatch.chdir(ROOT)


@pytest.mark.parametrize("file", [None, *sorted(path.name for path in (ROOT / "src/configs").glob("*.yaml"))])
def test_usecase_is_ready_to_run(file):
    config = EvalConfig.load(file and f"src/configs/{file}")
    cases = DatasetLoader().load_all(config.datasets)
    builder = PromptBuilder.from_config(config)
    assert all(case.question in builder.build(case) for case in cases)
    Grading.from_config(config)
    if "pairwise" in config.grading.get("judge", {}):
        PairwiseJudge.from_config(config)
    for pattern in GateRules.from_config(config.gate).critical:
        assert any(fnmatch(case.id, pattern) for case in cases), f"no case matches {pattern}"


def test_every_support_case_has_expectations():
    cases = DatasetLoader().load_all(EvalConfig.load(SUPPORT).datasets)
    assert [case.id for case in cases if not case.expected] == []


def test_holdout_is_separate():
    config = EvalConfig.load(SUPPORT)
    used = DatasetLoader().load_all(config.datasets)
    holdout = DatasetLoader().load(HOLDOUT, config.datasets[0]["fields"])
    assert not {case.id for case in used} & {case.id for case in holdout}
    assert not {case.question for case in used} & {case.question for case in holdout}


def test_only_invented_addresses_and_no_placeholders():
    config = EvalConfig.load(SUPPORT)
    files = [*(Path(dataset["file"]) for dataset in config.datasets), Path(HOLDOUT), *config.context_files.values()]
    for file in files:
        text = file.read_text(encoding="utf-8")
        assert "{{" not in text, f"{file}: placeholder left"
        addresses = re.findall(r"[\w.+-]+@[\w.-]+\w", text)
        assert [address for address in addresses if not address.endswith(".example")] == [], file
