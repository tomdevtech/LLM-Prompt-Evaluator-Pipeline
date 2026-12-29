"""Step 4 without promptfoo: grade the saved answers.

Usage:
    python src/graders/run_grading.py results/support_v1_promptfoo.json --only code
    python src/graders/run_grading.py results/support_v1_promptfoo.json --limit 5
"""

import argparse
import sys
from pathlib import Path

from answers import AnswerLoader
from grader_factory import GraderFactory
from report import Report


def parse_args() -> argparse.Namespace:
    """Read the options from the command line."""
    parser = argparse.ArgumentParser(description="Grade saved answers.")
    parser.add_argument("answers", type=Path, help="result file from step 3")
    parser.add_argument("--only", choices=["code", "judge"], help="only use one method")
    parser.add_argument("--limit", type=int, help="only grade the first N answers")
    return parser.parse_args()


def main() -> None:
    """Grade every answer with every active grader."""
    sys.stdout.reconfigure(encoding="utf-8")  # so that all languages can be printed on Windows
    args = parse_args()
    answers = AnswerLoader().load(args.answers)[: args.limit]

    factory = GraderFactory()
    graders = []
    if args.only != "judge":
        graders += factory.code_graders()
    if args.only != "code":
        graders += factory.judge_graders()

    grades = []
    for number, answer in enumerate(answers, start=1):
        print(f"{number}/{len(answers)} {answer.id}")
        for grader in graders:
            grades.extend(grader.grade(answer))

    report = Report(grades)
    report.print_failures()
    report.print_summary()
    suffix = f"_{args.only}" if args.only else ""
    report.save(args.answers.with_name(f"{args.answers.stem}_grades{suffix}.json"))


if __name__ == "__main__":
    main()
