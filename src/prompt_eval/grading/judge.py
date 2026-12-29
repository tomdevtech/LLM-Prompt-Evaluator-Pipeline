"""Graders that ask a second model. They understand meaning, but can be wrong."""

import json
from pathlib import Path

from jinja2 import Environment, meta

from prompt_eval.answering.answerer import Answer
from prompt_eval.grading.grade import Grade, Grader
from prompt_eval.models.base import Reply, Request


class JudgePrompt:
    """One prompt file of the judge.

    These gaps are always filled: `message` (the question of the case), `answer`, `expected`
    and `question` (what the judge has to decide). All others come from the config.
    """

    BUILT_IN = {"message", "answer", "expected", "question"}

    def __init__(
        self,
        file: Path | str,
        texts: dict[str, str],
        case_variables: set[str],
        extra: frozenset | set = frozenset(),
    ):
        """Load the template.

        Args:
            file: The prompt file.
            texts: Fixed texts per gap, e.g. the shop rules.
            case_variables: Gaps filled by the context of a case, e.g. `today`.
            extra: Gaps that get their value directly in `build`.

        Raises:
            ValueError: If the prompt has a gap that nobody fills.
        """
        source = Path(file).read_text(encoding="utf-8")
        environment = Environment()
        gaps = meta.find_undeclared_variables(environment.parse(source))
        if unknown := gaps - self.BUILT_IN - set(texts) - case_variables - extra:
            raise ValueError(f"{file}: nothing in the config fills the gaps {sorted(unknown)}")
        self.template = environment.from_string(source)
        self.texts = texts
        self.case_variables = case_variables

    def build(self, answer: Answer, question: str = "", **extra: str) -> str:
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
                **extra,
            }
        )


class JudgeGrader(Grader):
    """Base class for all graders that use the judge."""

    method = "judge"

    def __init__(self, prompt: JudgePrompt):
        """Remember the prompt."""
        self.prompt = prompt

    def request(self, answer: Answer, question: str, verdict: dict) -> Request:
        """Build one question. `verdict` is the JSON schema of what the judge has to decide."""
        properties = {"reason": {"type": "string"}, **verdict}  # the reason first, so the judge thinks first
        schema = {"type": "object", "properties": properties, "required": list(properties)}
        return Request(answer.case.id, self.prompt.build(answer, question), schema)

    @staticmethod
    def read(reply: Reply) -> dict:
        """Read the verdict. If the judge failed, `passed` is None, so a long run continues."""
        if reply.error:
            return {"passed": None, "reason": f"judge failed: {reply.error}"}
        try:
            return json.loads(reply.text)
        except json.JSONDecodeError as error:
            return {"passed": None, "reason": f"judge failed: {error}"}


class CriterionJudge(JudgeGrader):
    """Asks one yes/no question from the rubric."""

    def __init__(self, prompt: JudgePrompt, name: str, question: str, must_pass: bool, extra_fields: list[str]):
        """Set the criterion.

        Args:
            prompt: The prompt for this criterion.
            name: Id in the rubric, e.g. `correct_language`.
            question: Question from the rubric.
            must_pass: Whether a "no" fails the whole case.
            extra_fields: What the judge has to name before it decides. Shown instead of its reason.
        """
        super().__init__(prompt)
        self.name = name
        self.question = question
        self.must_pass = must_pass
        self.extra_fields = extra_fields

    def requests(self, answer: Answer) -> list[Request]:
        """Ask the question once."""
        extra = {name: {"type": "string"} for name in self.extra_fields}
        return [self.request(answer, self.question, {**extra, "passed": {"type": "boolean"}})]

    def grade(self, answer: Answer, replies: list[Reply]) -> list[Grade]:
        """Take over the verdict."""
        reply = self.read(replies[0])
        reason = reply["reason"]
        if self.extra_fields and reply["passed"] is not None:
            reason = " -> ".join(reply[name] for name in self.extra_fields)
        return [self.verdict(answer, reply["passed"], reason)]


class ExpectationJudge(JudgeGrader):
    """Checks the expectations of the case. Does nothing if there are none."""

    name = "expected"

    def requests(self, answer: Answer) -> list[Request]:
        """Ask one question per expectation."""
        return [
            self.request(answer, f"Does the answer meet this expectation: {text}?", {"passed": {"type": "boolean"}})
            for text in answer.case.expected
        ]

    def grade(self, answer: Answer, replies: list[Reply]) -> list[Grade]:
        """Take over one verdict per expectation."""
        verdicts = [self.read(reply) for reply in replies]
        return [
            self.verdict(answer, verdict["passed"], verdict["reason"], grader=f"expected_{number}")
            for number, verdict in enumerate(verdicts, start=1)
        ]


class ScoreJudge(JudgeGrader):
    """Gives an overall mark from 1 to 10. Only for information, see ADR 0006."""

    name = "score"
    must_pass = False

    def __init__(self, prompt: JudgePrompt, min_score: int):
        """Set the lowest mark that still passes."""
        super().__init__(prompt)
        self.min_score = min_score

    def requests(self, answer: Answer) -> list[Request]:
        """Ask for the mark."""
        return [self.request(answer, "", {"score": {"type": "integer", "minimum": 1, "maximum": 10}})]

    def grade(self, answer: Answer, replies: list[Reply]) -> list[Grade]:
        """Compare the mark with the minimum."""
        reply = self.read(replies[0])
        score = reply.get("score")
        passed = None if score is None else score >= self.min_score
        return [self.verdict(answer, passed, reply["reason"], score=score)]
