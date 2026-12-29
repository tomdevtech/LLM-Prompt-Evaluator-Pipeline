"""Runs all test cases through the model and saves the answers."""

import json
import time
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

from cases import Case
from ollama_model import OllamaModel
from prompt_builder import PromptBuilder


class DatasetRunner:
    """Connects the prompt builder with the model."""

    def __init__(self, builder: PromptBuilder, model: OllamaModel):
        """Remember which prompt and which model to use."""
        self.builder = builder
        self.model = model

    def run(self, cases: list[Case]) -> list[dict]:
        """Create one answer per case. Nothing is graded here."""
        results = []
        for number, case in enumerate(cases, start=1):
            print(f"{number}/{len(cases)} {case.id}")
            start = time.perf_counter()
            answer = self.model.generate(self.builder.build(case))
            seconds = round(time.perf_counter() - start, 2)
            results.append({**asdict(case), "answer": answer, "seconds": seconds})
        return results

    def save(self, results: list[dict], path: Path, prompt_version: str) -> None:
        """Save the answers together with the settings that produced them."""
        output = {
            "prompt_version": prompt_version,
            "model": self.model.name,
            "options": self.model.options,
            "created": datetime.now().isoformat(timespec="seconds"),
            "results": results,
        }
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8")
