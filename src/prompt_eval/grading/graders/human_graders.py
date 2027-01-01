"""Graders that use the verdicts of a human."""

from prompt_eval.answering.answerer import Answer
from prompt_eval.grading.grade import Grade, Grader, human_graders
from prompt_eval.labels.label_file import LabelFile
from prompt_eval.models.base import Reply


@human_graders.register("labels")
class HumanGrader(Grader):
    """Takes over the labels from a file. Only for information, because most answers have no label."""

    method = "human"
    must_pass = False

    def __init__(self, file: str, note: str = ""):
        """Read the labels.

        Args:
            file: The file with the labels. It may not exist yet.
            note: Text for the first lines of the file, e.g. the licence of the texts.
        """
        self.file = LabelFile(file, note)
        self.verdicts = self.file.verdicts()

    def grade(self, answer: Answer, replies: list[Reply]) -> list[Grade]:
        """Look for a label of exactly this answer.

        Args:
            answer: The answer to grade.
            replies: Always empty, because nobody is asked.

        Returns:
            One grade, or none if there is no label.
        """
        label = self.verdicts.get(LabelFile.key(answer))
        return [self.verdict(answer, *label, grader="human")] if label else []
