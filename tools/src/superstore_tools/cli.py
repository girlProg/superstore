"""Command line for the repository tools."""

import argparse
import shutil
import subprocess
import sys
from pathlib import Path
from typing import TYPE_CHECKING

from superstore_tools import feature_map, path_rules

if TYPE_CHECKING:
    from collections.abc import Callable


def main(argv: list[str] | None = None) -> int:
    """Run one tool and return the process exit code."""
    args = _parser().parse_args(argv)
    handler: Callable[[argparse.Namespace], int] = args.handler
    return handler(args)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="superstore-tools", description=__doc__)
    commands = parser.add_subparsers(required=True)

    validate = commands.add_parser("validate-map", help="check the feature map for problems")
    validate.add_argument("path", type=Path)
    validate.set_defaults(handler=_validate_map)

    paths = commands.add_parser("check-paths", help="check a branch stays inside its role's area")
    paths.add_argument("--branch", required=True, help="the pull request's branch name")
    paths.add_argument("--base", required=True, help="the ref the pull request targets")
    paths.set_defaults(handler=_check_paths)
    return parser


def _validate_map(args: argparse.Namespace) -> int:
    path: Path = args.path
    try:
        loaded = feature_map.load(path)
    except OSError as error:
        _say(f"{path}: cannot be read ({error.strerror})")
        return 1
    except feature_map.FeatureMapError as error:
        return _report(f"{path} has {len(error.problems)} problem(s):", error.problems)
    _say(f"{path}: {len(loaded.tickets)} tickets, {len(loaded.questions)} questions, no problems")
    return 0


def _check_paths(args: argparse.Namespace) -> int:
    branch: str = args.branch
    if path_rules.parse_branch(branch) is None:
        _say(f"'{branch}' names no role. The path rules do not apply, and the pipeline will not")
        _say("merge it: a change like this is for the repository owner to merge.")
        return 0
    problems = path_rules.check_branch(branch, _changed_paths(args.base)) or []
    if problems:
        return _report(f"'{branch}' changes files outside its role's area:", problems)
    _say(f"'{branch}' stays inside its role's area")
    return 0


def _changed_paths(base: str) -> str:
    git = shutil.which("git")
    if git is None:
        message = "git is not installed"
        raise RuntimeError(message)
    command = [git, "-c", "core.quotepath=off", "diff", "--name-status", "-M", f"{base}...HEAD"]
    return subprocess.run(command, check=True, capture_output=True, text=True).stdout


def _report(heading: str, problems: list[str]) -> int:
    _say(heading)
    for problem in problems:
        _say(f"  {problem}")
    return 1


def _say(message: str) -> None:
    sys.stdout.write(f"{message}\n")


if __name__ == "__main__":
    sys.exit(main())
