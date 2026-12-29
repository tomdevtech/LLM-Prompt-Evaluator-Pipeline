"""Step 4 without promptfoo: which of two prompt versions is better?

Usage:
    python src/graders/run_comparison.py results/support_v1_python.json results/support_v2_python.json
"""

import argparse
import sys
from collections import Counter
from pathlib import Path

from answers import AnswerLoader
from grader_factory import GraderFactory


def parse_args() -> argparse.Namespace:
    """Read the options from the command line."""
    parser = argparse.ArgumentParser(description="Compare the answers of two prompt versions.")
    parser.add_argument("a", type=Path, help="result file of version a")
    parser.add_argument("b", type=Path, help="result file of version b")
    parser.add_argument("--limit", type=int, help="only compare the first N answers")
    return parser.parse_args()


def main() -> None:
    """Compare all cases that are in both files."""
    sys.stdout.reconfigure(encoding="utf-8")  # so that all languages can be printed on Windows
    args = parse_args()
    loader = AnswerLoader()
    answers_b = {answer.id: answer for answer in loader.load(args.b)}
    pairs = [(a, answers_b[a.id]) for a in loader.load(args.a) if a.id in answers_b][: args.limit]

    judge = GraderFactory().pairwise_judge()
    winners = Counter()
    for a, b in pairs:
        result = judge.compare(a, b)
        winners[result.winner] += 1
        print(f"{result.answer_id}: {result.winner} | {result.reason}")

    print(f"\na wins: {winners['a']}, b wins: {winners['b']}, tie: {winners['tie']}, not graded: {winners[None]}")


if __name__ == "__main__":
    main()
