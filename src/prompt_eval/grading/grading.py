"""Creates the graders of a use case and runs them."""

from pathlib import Path

import yaml

from prompt_eval.answering.answerer import Answer
from prompt_eval.grading.code_graders import CODE_GRADERS
from prompt_eval.grading.grade import Grade, Grader
from prompt_eval.grading.judge import CriterionJudge, ExpectationJudge, JudgePrompt, ScoreJudge
from prompt_eval.models.base import Model
from prompt_eval.models.factory import create_model
from prompt_eval.settings.config import EvalConfig


class Grading:
    """Grades every answer with every active grader."""

    def __init__(self, graders: list[Grader], judge: Model | None = None):
        """Remember the graders and the model they can ask.

        Args:
            graders: The active graders.
            judge: The judge model. Not needed if there are only code graders.
        """
        self.graders = graders
        self.judge = judge

    @classmethod
    def from_config(cls, config: EvalConfig) -> "Grading":
        """Create the graders that are listed under `grading`. What is not listed does not run.

        Args:
            config: The settings of the use case.

        Returns:
            The grading, ready to use.

        Raises:
            ValueError: If a grader, setting or name in the config is wrong.
        """
        cls._check_keys("grading", config.grading, {"code", "judge"})
        texts = {name: path.read_text(encoding="utf-8") for name, path in config.context_files.items()}
        graders = cls._code_graders(config.grading.get("code") or {}, texts)
        judge = None
        if settings := config.grading.get("judge"):
            graders += cls._judge_graders(settings, texts, config.case_variables)
            judge = create_model(settings["model"], config.engine, config.promptfoo_folder)
        return cls(graders, judge)

    def run(self, answers: list[Answer]) -> list[Grade]:
        """Grade all answers. A failed model call gets one failed grade instead.

        Args:
            answers: The answers to grade.

        Returns:
            The grades of all answers.
        """
        answered = [answer for answer in answers if not answer.error]
        jobs = [(answer, grader, grader.requests(answer)) for answer in answered for grader in self.graders]
        requests = [request for _, _, own in jobs for request in own]
        if requests:
            print("Grading")
        replies = iter(self.judge.run(requests) if requests else [])
        grades = [
            Grade(answer.case.id, "answered", "code", False, answer.error, repeat=answer.repeat)
            for answer in answers
            if answer.error
        ]
        for answer, grader, own in jobs:
            grades.extend(grader.grade(answer, [next(replies) for _ in own]))
        return grades

    @classmethod
    def _code_graders(cls, settings: dict, texts: dict[str, str]) -> list[Grader]:
        """Create the code graders."""
        cls._check_keys("grading.code", settings, set(CODE_GRADERS))
        graders = []
        for name, values in settings.items():
            try:
                graders.append(CODE_GRADERS[name].create(values or {}, texts))
            except TypeError as error:  # missing or unknown setting
                raise ValueError(f"grading.code.{name}: {error}") from error
            except KeyError as error:
                raise ValueError(f"grading.code.{name}: {error} is not in context_files") from error
        return graders

    @classmethod
    def _judge_graders(cls, settings: dict, texts: dict[str, str], case_variables: set[str]) -> list[Grader]:
        """Create the judge graders."""
        where = "grading.judge"
        allowed = {"model", "context", "prompt", "rubric", "criteria", "expectations", "score", "pairwise"}
        cls._check_keys(where, settings, allowed)
        criteria = settings.get("criteria") or {}
        needed = {"model"}
        if criteria:
            needed |= {"rubric", "prompt"}
        if settings.get("expectations"):
            needed |= {"prompt"}
        if missing := needed - set(settings):
            raise ValueError(f"{where}: missing settings {sorted(missing)}")
        context = settings.get("context") or {}
        if unknown := set(context.values()) - set(texts):
            raise ValueError(f"{where}.context: {sorted(unknown)} not in context_files")

        judge_texts = {gap: texts[name] for gap, name in context.items()}

        def prompt(file: str) -> JudgePrompt:
            """Load a judge prompt with the texts of this use case."""
            return JudgePrompt(file, judge_texts, case_variables)

        graders: list[Grader] = []
        rubric = cls._load_rubric(settings["rubric"]) if criteria else {}
        cls._check_keys(f"{where}.criteria", criteria, set(rubric))
        for name, values in criteria.items():
            values = values or {}
            cls._check_keys(f"{where}.criteria.{name}", values, {"prompt", "extra_fields"})
            question, must_pass = rubric[name]
            file = values.get("prompt", settings["prompt"])
            graders.append(
                CriterionJudge(prompt(file), name, question, must_pass, values.get("extra_fields", []))
            )
        if settings.get("expectations"):
            graders.append(ExpectationJudge(prompt(settings["prompt"])))
        if score := settings.get("score"):
            if set(score) != {"prompt", "min_score"}:
                raise ValueError(f"{where}.score: needs exactly 'prompt' and 'min_score'")
            graders.append(ScoreJudge(prompt(score["prompt"]), score["min_score"]))
        return graders

    @staticmethod
    def _load_rubric(file: str) -> dict[str, tuple[str, bool]]:
        """Return question and must_pass per criterion."""
        rubric = yaml.safe_load(Path(file).read_text(encoding="utf-8"))
        return {
            item["id"]: (item["question"].strip(), group == "must_pass")
            for group in ("must_pass", "quality")
            for item in rubric.get(group) or []
        }

    @staticmethod
    def _check_keys(where: str, settings: dict, allowed: set[str]) -> None:
        """Find typos in the config."""
        if unknown := set(settings) - allowed:
            raise ValueError(f"{where}: unknown {sorted(unknown)}, allowed are {sorted(allowed)}")
