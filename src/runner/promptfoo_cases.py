"""Hands the test cases to promptfoo. Used by src/configs/support.yaml."""

from pathlib import Path

from cases import Case, CaseLoader

DATA_DIR = Path(__file__).resolve().parents[1] / "data"


class PromptfooCaseConverter:
    """Translates our cases into the format promptfoo expects."""

    def convert(self, case: Case) -> dict:
        """Return one promptfoo test. `vars` fill the gaps in the prompt."""
        return {
            "description": case.id,
            "vars": {"message": case.message, "today": case.today or ""},
            "metadata": {"source": case.source, "expected": case.expected},
        }


def load_cases(config: dict) -> list[dict]:
    """Entry point for promptfoo. `config` comes from the YAML file."""
    cases = CaseLoader(DATA_DIR / config["usecase"]).load(config["files"])
    converter = PromptfooCaseConverter()
    return [converter.convert(case) for case in cases]
