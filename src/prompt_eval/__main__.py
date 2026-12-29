"""Command line of the package.

Usage:
    python -m prompt_eval run src/configs/<name>.yaml --limit 5
    python -m prompt_eval grade src/configs/<name>.yaml results/<name>/<run>
    python -m prompt_eval compare|gate|baseline|regressions --help

Exit codes: 0 = all must-pass checks passed, 1 = something must change or the gate failed, 2 = the run itself failed.
"""

import argparse
import sys
import traceback

from prompt_eval.evaluation import grade_run, run_evaluation
from prompt_eval.release_commands import add_commands
from prompt_eval.report import Report


def main() -> int:
    """Run the chosen command and return the exit code."""
    sys.stdout.reconfigure(encoding="utf-8")  # so that all languages can be printed on Windows
    parser = argparse.ArgumentParser(prog="prompt_eval", description="Evaluate a prompt version.")
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run", help="create answers, grade them and write the report")
    run.add_argument("config")
    run.add_argument("--limit", type=int, help="only use the first N cases")
    grade = commands.add_parser("grade", help="grade the saved answers of a run again")
    grade.add_argument("config")
    grade.add_argument("folder")
    add_commands(commands)
    args = parser.parse_args()

    try:
        if args.command == "run":
            result = run_evaluation(args.config, args.limit)
        elif args.command != "grade":
            return args.run(args)
        else:
            result = grade_run(args.config, args.folder)
    except (ValueError, OSError) as error:  # wrong settings or missing files: a short message is enough
        print("Error:", error, file=sys.stderr)
        return 2
    except Exception:
        traceback.print_exc()
        return 2
    if all(answer.error for answer in result.answers):
        print("Error: no answer could be created", file=sys.stderr)
        return 2
    return int(Report(result).has_must_failures)


if __name__ == "__main__":
    sys.exit(main())
