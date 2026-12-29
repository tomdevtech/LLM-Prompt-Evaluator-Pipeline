"""The common format for test cases."""

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Case:
    """One test case, no matter which dataset it comes from.

    Attributes:
        id: Unique name, used to find the case again.
        question: The text that goes to the model.
        expected: What a good answer must contain. Checked strictly.
        reference: Sample answer from the dataset. Only for comparison, because it can be wrong.
        context: Extra values for the prompt, e.g. the current date.
    """

    id: str
    question: str
    expected: list[str] = field(default_factory=list)
    reference: str | None = None
    context: dict[str, str] = field(default_factory=dict)
