"""Command line of the package.

Everything is set in `config.yaml`, so start it from the repo root:
    python -m prompt_eval run            create answers, grade them, write the report
    python -m prompt_eval grade          grade the latest answers again
    python -m prompt_eval compare        what changed between the two latest runs?
    python -m prompt_eval gate           is the latest run good enough?
    python -m prompt_eval baseline       make the latest run the new baseline
    python -m prompt_eval regressions    show failed cases and keep chosen ones
    python -m prompt_eval metrics        all prompt versions in one table
    python -m prompt_eval label          collect answers that you grade yourself
    python -m prompt_eval agreement      do the checks agree with your labels?

Exit codes: 0 = all must-pass checks passed, 1 = something must change or the gate failed, 2 = the run itself failed.
"""

import argparse
import sys
import traceback

from prompt_eval.evaluation import grade_run, run_evaluation
from prompt_eval.release.commands import add_commands
from prompt_eval.reporting.report import Report


def main() -> int:
    """Run the chosen command.

    Returns:
        The exit code, see the top of this file.
    """
    sys.stdout.reconfigure(encoding="utf-8")  # so that all languages can be printed on Windows
    parser = argparse.ArgumentParser(prog="prompt_eval", description="Evaluate a prompt version.")
    commands = parser.add_subparsers(dest="command", required=True)
    shared = argparse.ArgumentParser(add_help=False)
    shared.add_argument("--config", help="another use case than the one in config.yaml")
    run = commands.add_parser("run", parents=[shared], help="create answers, grade them and write the report")
    run.add_argument("--limit", type=int, help="only use the first N cases")
    grade = commands.add_parser("grade", parents=[shared], help="grade the saved answers of a run again")
    grade.add_argument("folder", nargs="?", help="default: the latest run")
    add_commands(commands, shared)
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
    except Exception:  # noqa: BLE001 - a crash is reported as exit code 2
        traceback.print_exc()
        return 2
    if all(answer.error for answer in result.answers):
        print("Error: no answer could be created", file=sys.stderr)
        return 2
    return int(Report(result).has_must_failures)


if __name__ == "__main__":
    sys.exit(main())
