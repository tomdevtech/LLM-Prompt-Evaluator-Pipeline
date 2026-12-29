"""Graders that ask a second model. They understand meaning, but can be wrong."""

from answers import Answer
from base import Grade, Grader
from judge_model import JudgeModel
from judge_prompts import JudgePrompts


class JudgeGrader(Grader):
    """Base class for all graders that use the judge."""

    method = "judge"

    def __init__(self, model: JudgeModel, prompts: JudgePrompts):
        """Remember the judge and its prompts."""
        self.model = model
        self.prompts = prompts

    def ask_yes_no(self, answer: Answer, name: str, question: str) -> Grade:
        """Ask one yes/no question about the answer."""
        reply = self.model.ask(self.prompts.yes_no(answer, question), {"passed": {"type": "boolean"}})
        if reply is None:
            return Grade(answer.id, name, self.method, None, "invalid reply from the judge")
        return Grade(answer.id, name, self.method, reply["passed"], reply["reason"])


class CriterionJudge(JudgeGrader):
    """Asks one question from the rubric."""

    def __init__(self, model: JudgeModel, prompts: JudgePrompts, name: str, question: str):
        """Set the criterion, e.g. `correct_language`, and its question."""
        super().__init__(model, prompts)
        self.name = name
        self.question = question

    def grade(self, answer: Answer) -> list[Grade]:
        """Ask the question once."""
        return [self.ask_yes_no(answer, self.name, self.question)]


class LanguageJudge(JudgeGrader):
    """Checks whether the bot answers in the language of the customer.

    The judge only sees the message and the answer. With the long shop rules in the
    prompt it overlooked wrong languages.
    """

    def grade(self, answer: Answer) -> list[Grade]:
        """Let the judge name both languages before it decides."""
        schema = {
            "message_language": {"type": "string"},
            "reply_language": {"type": "string"},
            "passed": {"type": "boolean"},
        }
        reply = self.model.ask(self.prompts.language(answer), schema)
        if reply is None:
            return [Grade(answer.id, "correct_language", self.method, None, "invalid reply from the judge")]
        reason = f"{reply['message_language']} -> {reply['reply_language']}"
        return [Grade(answer.id, "correct_language", self.method, reply["passed"], reason)]


class ExpectationJudge(JudgeGrader):
    """Checks the expectations that belong to the test case."""

    def grade(self, answer: Answer) -> list[Grade]:
        """Ask one question per expectation."""
        return [
            self.ask_yes_no(answer, f"expected_{number}", f"Does the answer meet this expectation: {text}?")
            for number, text in enumerate(answer.expected, start=1)
        ]


class ScoreJudge(JudgeGrader):
    """Gives an overall mark from 1 to 10."""

    def __init__(self, model: JudgeModel, prompts: JudgePrompts, min_score: int):
        """Set the lowest mark that still passes."""
        super().__init__(model, prompts)
        self.min_score = min_score

    def grade(self, answer: Answer) -> list[Grade]:
        """Ask for the mark and compare it with the minimum."""
        schema = {"score": {"type": "integer", "minimum": 1, "maximum": 10}}
        reply = self.model.ask(self.prompts.score(answer), schema)
        if reply is None:
            return [Grade(answer.id, "score", self.method, None, "invalid reply from the judge")]
        passed = reply["score"] >= self.min_score
        return [Grade(answer.id, "score", self.method, passed, reply["reason"], reply["score"])]
