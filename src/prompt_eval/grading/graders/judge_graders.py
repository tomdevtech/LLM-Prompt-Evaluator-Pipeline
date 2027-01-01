"""Graders that ask a second model. They understand meaning, but can be wrong."""

import json
import re
from pathlib import Path

import yaml

from prompt_eval.answering.answerer import Answer
from prompt_eval.grading.grade import Grade, Grader, GraderContext, judge_graders
from prompt_eval.grading.judge_prompt import JudgePrompt
from prompt_eval.models.base import Reply, Request


def is_quoted(quote: str, answer: str) -> bool:
    """Check whether a quote really comes from the answer.

    Only the words count, not their case, punctuation or formatting. Parts around "..." are checked one by one.

    Args:
        quote: What the judge claims to have read.
        answer: The graded answer.

    Returns:
        True if every part is in the answer. An empty quote is fine, it means that there is no such sentence.
    """

    def words(text: str) -> str:
        return " ".join(["", *re.findall(r"\w+", text.lower()), ""])

    return all(words(part) in words(answer) for part in re.split(r"\.\.\.|…|\n", quote) if words(part).strip())


class JudgeGrader(Grader):
    """Base class for all graders that use the judge."""

    method = "judge"

    def __init__(self, prompt: JudgePrompt, check_quotes: bool = False):
        """Remember the prompt.

        Args:
            prompt: The prompt for the judge.
            check_quotes: True means that the judge has to quote the answer first. Invented quotes do not count.
        """
        self.prompt = prompt
        self.check_quotes = check_quotes

    def request(self, answer: Answer, question: str, verdict: dict) -> Request:
        """Build one question for the judge.

        Args:
            answer: The answer to grade.
            question: What the judge has to decide.
            verdict: JSON schema of the fields that the judge has to fill, without the reason.

        Returns:
            The request with prompt and reply format.
        """
        quote = {"quote": {"type": "string"}} if self.check_quotes else {}
        properties = {**quote, "reason": {"type": "string"}, **verdict}  # the reason first, so the judge thinks first
        schema = {"type": "object", "properties": properties, "required": list(properties)}
        return Request(answer.case.id, self.prompt.build(answer, question), schema)

    @staticmethod
    def shared(context: GraderContext, name: str) -> str:
        """Read a setting that several judge graders share.

        Args:
            context: Loaded texts and shared settings.
            name: Name of the setting, e.g. `prompt`.

        Returns:
            Its value.

        Raises:
            ValueError: If it is missing.
        """
        if not context.shared.get(name):
            raise ValueError(f"needs '{name}' in grading.judge")
        return context.shared[name]

    @staticmethod
    def read(reply: Reply) -> dict:
        """Read the verdict. If the judge failed, `passed` is None, so a long run continues.

        Args:
            reply: The reply of the judge.

        Returns:
            The fields of the reply, at least `reason`.
        """
        if reply.error:
            return {"passed": None, "reason": f"judge failed: {reply.error}"}
        try:
            return json.loads(reply.text)
        except json.JSONDecodeError as error:
            return {"passed": None, "reason": f"judge failed: {error}"}

    def read_quoted(self, answer: Answer, reply: Reply) -> dict:
        """Read the verdict and check its quote. A verdict with an invented quote does not count.

        Args:
            answer: The graded answer.
            reply: The reply of the judge.

        Returns:
            The fields of the reply, at least `passed` and `reason`.
        """
        verdict = self.read(reply)
        quote = verdict.get("quote", "")
        if not is_quoted(quote, answer.text):
            return {"passed": None, "reason": f"judge failed: this quote is not in the answer: {quote}"}
        return {**verdict, "reason": f'"{quote}" - {verdict["reason"]}'} if quote else verdict


@judge_graders.register("criteria")
class CriterionJudge(JudgeGrader):
    """Asks one yes/no question from the rubric."""

    def __init__(
        self,
        prompt: JudgePrompt,
        name: str,
        question: str,
        must_pass: bool,
        extra_fields: list[str],
        check_quotes: bool = False,
    ):
        """Set the criterion.

        Args:
            prompt: The prompt for this criterion.
            name: Id in the rubric, e.g. `correct_language`.
            question: Question from the rubric.
            must_pass: Whether a "no" fails the whole case.
            extra_fields: What the judge has to name before it decides. Shown instead of its reason.
            check_quotes: True means that the judge has to quote the answer first.
        """
        super().__init__(prompt, check_quotes)
        self.name = name
        self.question = question
        self.must_pass = must_pass
        self.extra_fields = extra_fields

    @classmethod
    def create(cls, settings: dict, context: GraderContext) -> list[Grader]:
        """Create one grader per chosen question of the rubric.

        Args:
            settings: Ids from the rubric, each with an optional `prompt` and `extra_fields`.
            context: Loaded texts and shared settings.

        Returns:
            One grader per id.

        Raises:
            ValueError: If an id is not in the rubric or a setting is unknown.
        """
        if not settings:
            return []
        rubric = cls._load_rubric(cls.shared(context, "rubric"))
        default = cls.shared(context, "prompt")
        if unknown := set(settings) - set(rubric):
            raise ValueError(f"unknown {sorted(unknown)}, the rubric has {sorted(rubric)}")
        graders = []
        for name, values in settings.items():
            values = values or {}
            if unknown := set(values) - {"prompt", "extra_fields"}:
                raise ValueError(f"{name}: unknown {sorted(unknown)}, allowed are ['extra_fields', 'prompt']")
            question, must_pass = rubric[name]
            prompt = JudgePrompt.create(values.get("prompt", default), context)
            quotes = context.shared.get("check_quotes", False) and "prompt" not in values  # own prompt, own reply
            graders.append(cls(prompt, name, question, must_pass, values.get("extra_fields", []), quotes))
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

    def requests(self, answer: Answer) -> list[Request]:
        """Ask the question once.

        Args:
            answer: The answer to grade.

        Returns:
            Exactly one request.
        """
        extra = {name: {"type": "string"} for name in self.extra_fields}
        return [self.request(answer, self.question, {**extra, "passed": {"type": "boolean"}})]

    def grade(self, answer: Answer, replies: list[Reply]) -> list[Grade]:
        """Take over the verdict.

        Args:
            answer: The answer to grade.
            replies: The reply to the question.

        Returns:
            Exactly one grade.
        """
        reply = self.read_quoted(answer, replies[0])
        reason = reply["reason"]
        if self.extra_fields and reply["passed"] is not None:
            reason = " -> ".join(reply[name] for name in self.extra_fields)
        return [self.verdict(answer, reply["passed"], reason)]


@judge_graders.register("expectations")
class ExpectationJudge(JudgeGrader):
    """Checks the expectations of the case. Does nothing if there are none."""

    @classmethod
    def create(cls, settings: dict, context: GraderContext) -> list[Grader]:
        """Create the grader with the shared judge prompt.

        Args:
            settings: Always empty.
            context: Loaded texts and shared settings.

        Returns:
            Exactly one grader.
        """
        prompt = JudgePrompt.create(cls.shared(context, "prompt"), context)
        return [cls(prompt, context.shared.get("check_quotes", False), **settings)]

    def requests(self, answer: Answer) -> list[Request]:
        """Ask one question per expectation.

        Args:
            answer: The answer to grade.

        Returns:
            One request per expectation.
        """
        return [
            self.request(answer, f"Does the answer meet this expectation: {text}?", {"passed": {"type": "boolean"}})
            for text in answer.case.expected
        ]

    def grade(self, answer: Answer, replies: list[Reply]) -> list[Grade]:
        """Take over one verdict per expectation.

        Args:
            answer: The answer to grade.
            replies: One reply per expectation.

        Returns:
            The grades `expected_1`, `expected_2` and so on.
        """
        verdicts = [self.read_quoted(answer, reply) for reply in replies]
        return [
            self.verdict(answer, verdict["passed"], verdict["reason"], grader=f"expected_{number}")
            for number, verdict in enumerate(verdicts, start=1)
        ]


@judge_graders.register("score")
class ScoreJudge(JudgeGrader):
    """Gives an overall mark from 1 to 10. Only for information, see ADR 0006."""

    must_pass = False

    def __init__(self, prompt: JudgePrompt, min_score: int):
        """Set prompt and limit.

        Args:
            prompt: The prompt for the mark.
            min_score: The lowest mark that still passes.
        """
        super().__init__(prompt)
        self.min_score = min_score

    @classmethod
    def create(cls, settings: dict, context: GraderContext) -> list[Grader]:
        """Create the grader with its own prompt.

        Args:
            settings: `prompt` and `min_score`.
            context: Loaded texts and shared settings.

        Returns:
            Exactly one grader.

        Raises:
            ValueError: If a setting is missing or unknown.
        """
        if set(settings) != {"prompt", "min_score"}:
            raise ValueError("needs exactly 'prompt' and 'min_score'")
        return [cls(JudgePrompt.create(settings["prompt"], context), settings["min_score"])]

    def requests(self, answer: Answer) -> list[Request]:
        """Ask for the mark.

        Args:
            answer: The answer to grade.

        Returns:
            Exactly one request.
        """
        return [self.request(answer, "", {"score": {"type": "integer", "minimum": 1, "maximum": 10}})]

    def grade(self, answer: Answer, replies: list[Reply]) -> list[Grade]:
        """Compare the mark with the minimum.

        Args:
            answer: The answer to grade.
            replies: The reply with the mark.

        Returns:
            Exactly one grade with `score`.
        """
        reply = self.read(replies[0])
        score = reply.get("score")
        passed = None if score is None else score >= self.min_score
        return [self.verdict(answer, passed, reply["reason"], score=score)]
