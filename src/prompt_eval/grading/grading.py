"""Creates the graders of a use case and runs them."""

from prompt_eval.answering.answerer import Answer
from prompt_eval.grading.grade import METHODS, Grade, Grader, GraderContext
from prompt_eval.models.base import Engine
from prompt_eval.models.factory import create_engine
from prompt_eval.settings.config import EvalConfig


class Grading:
    """Grades every answer with every active grader."""

    def __init__(self, graders: list[Grader], judge: Engine | None = None):
        """Remember the graders and the judge they can ask.

        Args:
            graders: The active graders.
            judge: Asks the judge model. Not needed if no grader has questions.
        """
        self.graders = graders
        self.judge = judge

    @classmethod
    def from_config(cls, config: EvalConfig) -> "Grading":
        """Create the graders that are listed under `grading`. What is not listed or `false` does not run.

        Args:
            config: The settings of the use case.

        Returns:
            The grading, ready to use.

        Raises:
            ValueError: If a grader, setting or name in the config is wrong.
        """
        if unknown := set(config.grading) - set(METHODS):
            raise ValueError(f"grading: unknown {sorted(unknown)}, allowed are {sorted(METHODS)}")
        graders = [grader for method in METHODS for grader in cls.create_graders(config, method)]
        judge = None
        if settings := config.grading.get("judge"):
            if "model" not in settings:
                raise ValueError("grading.judge: 'model' is missing, set 'judge_model' in config.yaml")
            judge = create_engine(settings["model"], config.engine, config.results_folder)
        return cls(graders, judge)

    @staticmethod
    def create_graders(config: EvalConfig, method: str) -> list[Grader]:
        """Create the active graders of one method.

        Args:
            config: The settings of the use case.
            method: `code`, `judge` or `human`.

        Returns:
            The graders in the order of the config.

        Raises:
            ValueError: If a grader or one of its settings is wrong.
        """
        registry = METHODS[method]
        context = GraderContext.from_config(config, method)
        graders = []
        for name, settings in (config.grading.get(method) or {}).items():
            if name in context.shared or settings is False:
                continue
            if name not in registry.names:
                allowed = sorted({*registry.names, *GraderContext.SHARED.get(method, ())})
                raise ValueError(f"grading.{method}: unknown '{name}', allowed are {allowed}")
            grader = registry.get(name)
            try:
                graders += grader.create({} if settings in (None, True) else settings, context)
            except (TypeError, ValueError) as error:  # TypeError: a setting is missing or unknown
                raise ValueError(f"grading.{method}.{name}: {error}") from error
        return graders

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
