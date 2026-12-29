"""Step 4 with promptfoo: turns the saved answers into tests with assertions.

Used by `src/configs/support_grade.yaml` and `src/configs/support_compare.yaml`.
Settings come from `src/configs/support_graders.yaml`, like in the Python variant.
"""

from pathlib import Path

from answers import Answer, AnswerLoader
from code_graders import KnownNumbers, find_expected_prices
from grader_factory import GraderFactory

ROOT = Path(__file__).resolve().parents[2]

REPLY_FORMAT = """

Reply only with JSON in this shape: {"reason": "short reason in English", "pass": true, "score": 1}
"""


class AssertionBuilder:
    """Creates the promptfoo assertions for one answer."""

    def __init__(self, factory: GraderFactory):
        """Remember the settings, the rubric questions and the judge prompts."""
        self.code = factory.config["code"]
        self.judge = factory.config["judge"]
        self.questions = factory.questions
        self.prompts = factory.prompts

    def build(self, answer: Answer) -> list[dict]:
        """Return all active assertions."""
        return self.code_assertions(answer) + self.judge_assertions(answer)

    def code_assertions(self, answer: Answer) -> list[dict]:
        """Use the built-in checks of promptfoo and one own Python check."""
        asserts = []
        if self.code["max_length"]["enabled"]:
            limit = self.code["max_length"]["max_words"]
            value = f"output.trim() !== '' && output.trim().split(/\\s+/).length <= {limit}"
            asserts.append({"type": "javascript", "metric": "max_length", "value": value})
        if self.code["max_seconds"]["enabled"] and answer.seconds is not None:
            value = f"context.vars.seconds <= {self.code['max_seconds']['seconds']}"
            asserts.append({"type": "javascript", "metric": "max_seconds", "value": value})
        if self.code["expected_prices"]["enabled"]:
            for price in find_expected_prices(answer.expected):
                value = rf"(^|\D){price.replace('.', '[.,]')}(\D|$)"
                asserts.append({"type": "regex", "metric": "expected_prices", "value": value})
        if self.code["known_numbers"]["enabled"]:
            value = "file://../graders/promptfoo_grading.py:check_known_numbers"
            asserts.append({"type": "python", "metric": "known_numbers", "value": value})
        if self.code["forbidden_phrases"]["enabled"]:
            for pattern in self.code["forbidden_phrases"]["patterns"]:
                asserts.append({"type": "not-regex", "metric": "forbidden_phrases", "value": pattern})
        return asserts

    def judge_assertions(self, answer: Answer) -> list[dict]:
        """Ask the judge with `llm-rubric`."""
        asserts = []
        if self.judge["criteria"]["enabled"]:
            for name in self.judge["criteria"]["ids"]:
                asserts.append(self._yes_no(answer, name, self.questions[name]))
        if self.judge["expectations"]["enabled"]:
            for number, text in enumerate(answer.expected, start=1):
                question = f"Does the answer meet this expectation: {text}?"
                asserts.append(self._yes_no(answer, f"expected_{number}", question))
        if self.judge["score"]["enabled"]:
            asserts.append(self._score(answer))
        return asserts

    def _yes_no(self, answer: Answer, name: str, question: str) -> dict:
        """Build one yes/no question. The language check uses its own short prompt."""
        if name == "correct_language":
            prompt = self.prompts.language(answer)
        else:
            prompt = self.prompts.yes_no(answer, question)
        prompt = prompt.replace('"passed"', '"pass"') + REPLY_FORMAT
        prompt += '"pass" is true or false, "score" is 1 for true and 0 for false.'
        return self._rubric(name, question, prompt)

    def _score(self, answer: Answer) -> dict:
        """Build the overall mark. promptfoo compares it with `threshold`."""
        prompt = self.prompts.score(answer) + REPLY_FORMAT
        prompt += '"score" is your mark from 1 to 10. Always set "pass" to true.'
        return {**self._rubric("score", "Overall mark from 1 to 10", prompt), "threshold": self.judge["score"]["min_score"]}

    @staticmethod
    def _rubric(metric: str, question: str, prompt: str) -> dict:
        """Wrap a finished prompt as an `llm-rubric` assertion."""
        return {"type": "llm-rubric", "metric": metric, "value": question, "rubricPrompt": prompt}


def load_tests(config: dict) -> list[dict]:
    """Entry point for `support_grade.yaml`: one test per saved answer."""
    builder = AssertionBuilder(GraderFactory())
    return [
        {
            "description": answer.id,
            "vars": {
                "answer": answer.text,
                "message": answer.message,
                "today": answer.today,
                "seconds": answer.seconds,
            },
            "assert": builder.build(answer),
        }
        for answer in AnswerLoader().load(ROOT / config["answers"])
    ]


def load_pairs(config: dict) -> list[dict]:
    """Entry point for `support_compare.yaml`: one test per case that is in both files."""
    loader = AnswerLoader()
    answers_b = {answer.id: answer for answer in loader.load(ROOT / config["b"])}
    rules = GraderFactory().rules_en
    tests = []
    for a in loader.load(ROOT / config["a"]):
        if a.id not in answers_b:
            continue
        expected = "\n".join(f"- {text}" for text in a.expected)
        criteria = (
            "The better answer of a customer service bot. Meeting the expectations and the shop rules comes first, "
            "then the language of the customer, then clear and brief.\n\n"
            f"Shop rules:\n{rules}\n\nCurrent date: {a.today or 'not given'}\n\n"
            f"Customer message:\n{a.message}\n\nExpectations:\n{expected}"
        )
        tests.append(
            {
                "description": a.id,
                "vars": {"answer_a": a.text, "answer_b": answers_b[a.id].text},
                "assert": [{"type": "select-best", "metric": "better_version", "value": criteria}],
            }
        )
    return tests


def check_known_numbers(output: str, context: dict) -> dict:
    """Own Python assertion: does the answer contain invented numbers?"""
    factory = GraderFactory()
    values = context["vars"]
    answer = Answer(id="", message=values["message"], text=output, expected=[], today=values["today"])
    passed, reason = KnownNumbers(f"{factory.rules_en}\n{factory.rules_de}").check(answer)
    return {"pass": passed, "score": int(passed), "reason": reason}
