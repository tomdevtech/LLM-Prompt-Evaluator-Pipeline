"""Step 3 without promptfoo: run a prompt version through the local model.

Usage:
    python src/runner/run_python.py --prompt v1 --limit 5
"""

import argparse
from pathlib import Path

from cases import CaseLoader
from dataset_runner import DatasetRunner
from ollama_model import OllamaModel
from prompt_builder import PromptBuilder

SRC = Path(__file__).resolve().parents[1]
RESULTS = SRC.parent / "results"

# Fixed for all prompt versions. Keep in sync with src/configs/support.yaml.
MODEL = "gemma4:e4b"
OPTIONS = {"temperature": 0, "seed": 42, "num_ctx": 8192, "num_predict": 1024}
CASE_FILES = ["edge_cases", "golden_v1"]


def parse_args() -> argparse.Namespace:
    """Read the options from the command line."""
    parser = argparse.ArgumentParser(description="Run a support prompt through the local model.")
    parser.add_argument("--prompt", default="v1", help="prompt version, e.g. v1")
    parser.add_argument("--limit", type=int, help="only run the first N cases")
    return parser.parse_args()


def main() -> None:
    """Put the parts together and run them."""
    args = parse_args()

    context_dir = SRC / "context" / "support"
    context = {
        "shop_rules_en": (context_dir / "shop_rules_v1.en.md").read_text(encoding="utf-8"),
        "shop_rules_de": (context_dir / "shop_rules_v1.de.md").read_text(encoding="utf-8"),
    }

    cases = CaseLoader(SRC / "data" / "support").load(CASE_FILES)[: args.limit]
    builder = PromptBuilder(SRC / "prompts" / "support" / f"{args.prompt}.txt", context)
    runner = DatasetRunner(builder, OllamaModel(MODEL, OPTIONS))

    path = RESULTS / f"support_{args.prompt}_python.json"
    runner.save(runner.run(cases), path, args.prompt)
    print("Saved to", path)


if __name__ == "__main__":
    main()
