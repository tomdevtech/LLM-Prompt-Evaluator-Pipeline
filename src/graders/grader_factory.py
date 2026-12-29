"""Builds the active graders from `src/configs/support_graders.yaml`."""

from pathlib import Path

import yaml

from base import Grader
from code_graders import ExpectedPrices, ForbiddenPhrases, KnownNumbers, MaxLength, MaxSeconds
from judge_graders import CriterionJudge, ExpectationJudge, LanguageJudge, ScoreJudge
from judge_model import JudgeModel
from judge_prompts import JudgePrompts
from pairwise_judge import PairwiseJudge

SRC = Path(__file__).resolve().parents[1]


class GraderFactory:
    """Reads the settings once and creates graders from them."""

    def __init__(self, usecase: str = "support"):
        """Load the settings, the rubric and the shop rules of a use case."""
        self.config = self._read_yaml(SRC / "configs" / f"{usecase}_graders.yaml")
        rubric = self._read_yaml(SRC / "data" / usecase / "rubric.yaml")
        self.questions = {item["id"]: item["question"].strip() for item in rubric["must_pass"] + rubric["quality"]}
        context = SRC / "context" / usecase
        self.rules_en = (context / "shop_rules_v1.en.md").read_text(encoding="utf-8")
        self.rules_de = (context / "shop_rules_v1.de.md").read_text(encoding="utf-8")
        self.prompts = JudgePrompts(SRC / "prompts" / "judge", self.config["judge"]["prompts"], self.rules_en)

    def code_graders(self) -> list[Grader]:
        """Create the active code graders. Add new ones here."""
        config = self.config["code"]
        graders = {
            "max_length": lambda: MaxLength(config["max_length"]["max_words"]),
            "max_seconds": lambda: MaxSeconds(config["max_seconds"]["seconds"]),
            "expected_prices": lambda: ExpectedPrices(),
            "known_numbers": lambda: KnownNumbers(f"{self.rules_en}\n{self.rules_de}"),
            "forbidden_phrases": lambda: ForbiddenPhrases(config["forbidden_phrases"]["patterns"]),
        }
        return [create() for name, create in graders.items() if config[name]["enabled"]]

    def judge_graders(self) -> list[Grader]:
        """Create the active judge graders. Add new ones here."""
        config = self.config["judge"]
        model = self.judge_model()
        graders: list[Grader] = []
        if config["criteria"]["enabled"]:
            for name in config["criteria"]["ids"]:
                if name == "correct_language":  # needs its own prompt, see LanguageJudge
                    graders.append(LanguageJudge(model, self.prompts))
                else:
                    graders.append(CriterionJudge(model, self.prompts, name, self.questions[name]))
        if config["expectations"]["enabled"]:
            graders.append(ExpectationJudge(model, self.prompts))
        if config["score"]["enabled"]:
            graders.append(ScoreJudge(model, self.prompts, config["score"]["min_score"]))
        return graders

    def pairwise_judge(self) -> PairwiseJudge:
        """Create the judge that compares two prompt versions."""
        return PairwiseJudge(self.judge_model(), self.prompts)

    def judge_model(self) -> JudgeModel:
        """Create the judge with the configured model."""
        return JudgeModel(self.config["judge"]["model"])

    @staticmethod
    def _read_yaml(path: Path) -> dict:
        """Read one YAML file."""
        return yaml.safe_load(path.read_text(encoding="utf-8"))
