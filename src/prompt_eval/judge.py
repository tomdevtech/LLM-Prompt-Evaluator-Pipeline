"""Graders that ask a second model. They understand meaning, but can be wrong."""

import json
from pathlib import Path

from jinja2 import Environment, meta

from prompt_eval.answering import Answer
from prompt_eval.grade import Grade, Grader
from prompt_eval.model import OllamaModel


class JudgePrompt:
    """One prompt file of the judge.

    These gaps are always filled: `message` (the question of the case), `answer`, `expected`
    and `question` (what the judge has to decide). All others come from the config.
    """

    BUILT_IN = {"message", "answer", "expected", "question"}

    def __init__(self, file: Path | str, texts: dict[str, str], case_variables: set[str]):
        """Load the template.

        Args:
            file: The prompt file.
            texts: Fixed texts per gap, e.g. the shop rules.
            case_variables: Gaps filled by the context of a case, e.g. `today`.

        Raises:
            ValueError: If the prompt has a gap that nobody fills.
        """
        source = Path(file).read_text(encoding="utf-8")
        environment = Environment()
        gaps = meta.find_undeclared_variables(environment.parse(source))
        if unknown := gaps - self.BUILT_IN - set(texts) - case_variables:
            raise ValueError(f"{file}: nothing in the config fills the gaps {sorted(unknown)}")
        self.template = environment.from_string(source)
        self.texts = texts
        self.case_variables = case_variables

    def build(self, answer: Answer, question: str = "") -> str:
        """Fill all gaps for one answer."""
        case = answer.case
        return self.template.render(
            {
                **self.texts,
                **{name: case.context.get(name, "not given") for name in self.case_variables},
                "message": case.question,
                "answer": answer.text,
                "expected": "\n".join(f"- {text}" for text in case.expected) or "none given",
                "question": question,
            }
        )


class Judge:
    """Asks the judge model and always gets JSON back."""

    def __init__(self, model: OllamaModel):
        """Remember the model."""
        self.model = model

    def ask(self, prompt: str, verdict: dict) -> dict:
        """Ask one question and return `reason` plus the verdict.

        Args:
            prompt: The complete judge prompt.
            verdict: JSON schema of the verdict, e.g. `{"passed": {"type": "boolean"}}`.
        """
        properties = {"reason": {"type": "string"}, **verdict}  # the reason first, so the judge thinks first
        schema = {"type": "object", "properties": properties, "required": list(properties)}
        return json.loads(self.model.generate(prompt, schema))


class JudgeGrader(Grader):
    """Base class for all graders that use the judge."""

    method = "judge"

    def __init__(self, judge: Judge, prompt: JudgePrompt):
        """Remember the judge and its prompt."""
        self.judge = judge
        self.prompt = prompt

    def ask(self, answer: Answer, question: str, verdict: dict) -> dict:
        """Ask the judge. If that fails, `passed` is None, so a long run continues."""
        try:
            return self.judge.ask(self.prompt.build(answer, question), verdict)
        except Exception as exception:
            return {"passed": None, "reason": f"judge failed: {type(exception).__name__}: {exception}"}


class CriterionJudge(JudgeGrader):
    """Asks one yes/no question from the rubric."""

    def __init__(
        self, judge: Judge, prompt: JudgePrompt, name: str, question: str, must_pass: bool, extra_fields: list[str]
    ):
        """Set the criterion.

        Args:
            judge: The judge.
            prompt: The prompt for this criterion.
            name: Id in the rubric, e.g. `correct_language`.
            question: Question from the rubric.
            must_pass: Whether a "no" fails the whole case.
            extra_fields: What the judge has to name before it decides. Shown instead of its reason.
        """
        super().__init__(judge, prompt)
        self.name = name
        self.question = question
        self.must_pass = must_pass
        self.extra_fields = extra_fields

    def grade(self, answer: Answer) -> list[Grade]:
        """Ask the question once."""
        extra = {name: {"type": "string"} for name in self.extra_fields}
        reply = self.ask(answer, self.question, {**extra, "passed": {"type": "boolean"}})
        reason = reply["reason"]
        if extra and reply["passed"] is not None:
            reason = " -> ".join(reply[name] for name in self.extra_fields)
        return [self.verdict(answer, reply["passed"], reason)]


class ExpectationJudge(JudgeGrader):
    """Checks the expectations of the case. Does nothing if there are none."""

    name = "expected"

    def grade(self, answer: Answer) -> list[Grade]:
        """Ask one question per expectation."""
        grades = []
        for number, text in enumerate(answer.case.expected, start=1):
            question = f"Does the answer meet this expectation: {text}?"
            reply = self.ask(answer, question, {"passed": {"type": "boolean"}})
            grades.append(self.verdict(answer, reply["passed"], reply["reason"], grader=f"expected_{number}"))
        return grades


class ScoreJudge(JudgeGrader):
    """Gives an overall mark from 1 to 10. Only for information, see ADR 0006."""

    name = "score"
    must_pass = False

    def __init__(self, judge: Judge, prompt: JudgePrompt, min_score: int):
        """Set the lowest mark that still passes."""
        super().__init__(judge, prompt)
        self.min_score = min_score

    def grade(self, answer: Answer) -> list[Grade]:
        """Ask for the mark and compare it with the minimum."""
        reply = self.ask(answer, "", {"score": {"type": "integer", "minimum": 1, "maximum": 10}})
        score = reply.get("score")
        passed = None if score is None else score >= self.min_score
        return [self.verdict(answer, passed, reply["reason"], score=score)]
