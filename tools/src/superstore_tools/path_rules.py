"""Decide whether a pull request stays inside its role's write area.

Each pull request belongs to one role, named in its branch. A role may change only
its own files, so the agent that writes the code cannot edit the tests that judge it.
"""

import re
from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping


class Role(StrEnum):
    """The roles that may open a pull request for the pipeline to merge."""

    SPEC = "spec"
    BUILD = "build"
    CHALLENGE = "challenge"
    TICKET = "ticket"


# A name ending in "/" covers everything under that folder. Any other name is one file.
PROTECTED: Final = (
    ".claude/",
    ".github/",
    "deploy/",
    "docs/adr/",
    "docs/roles/",
    "docs/workflow/",
    "tools/",
    "CLAUDE.md",
    "GLOSSARY.md",
    "Makefile",
    "board/locked-tests.txt",
)

WRITE_AREAS: Final[Mapping[Role, tuple[str, ...]]] = {
    Role.SPEC: ("tests/acceptance/", "tests/rules/"),
    Role.BUILD: ("backend/", "frontend/"),
    Role.CHALLENGE: ("tests/challenge/",),
    Role.TICKET: ("board/features.yaml",),
}

# The challenger may add tests. It may not weaken or remove one that exists.
ADD_ONLY: Final = frozenset({Role.CHALLENGE})

ADDED: Final = "A"
DELETED: Final = "D"

BRANCH: Final = re.compile(
    r"(?P<role>spec|build|challenge|ticket)-(?P<ticket>(?:FR|SW|ENG|CR)-\d{2,})"
    r"(?:-[a-z0-9-]+)?"
)


@dataclass(frozen=True, slots=True)
class Change:
    """One changed path, with git's one-letter status for it."""

    status: str
    path: str


def parse_branch(name: str) -> tuple[Role, str] | None:
    """Return the role and ticket a branch name carries, or None when it names no role."""
    match = BRANCH.fullmatch(name)
    if match is None:
        return None
    return Role(match["role"]), match["ticket"]


def parse_name_status(output: str) -> list[Change]:
    """Read the output of ``git diff --name-status -M``.

    A rename is treated as removing the old path and adding the new one, so both are checked.
    """
    changes: list[Change] = []
    for line in output.splitlines():
        status, *paths = line.split("\t")
        if not status or not paths:
            message = f"not a name-status line: {line!r}"
            raise ValueError(message)
        changes.extend(Change(DELETED, old) for old in paths[:-1])
        changes.append(Change(ADDED if len(paths) > 1 else status[0], paths[-1]))
    return changes


def violations(role: Role, changes: Iterable[Change]) -> list[str]:
    """List every change the role is not allowed to make."""
    return [problem for change in changes if (problem := _problem(role, change)) is not None]


def check_branch(branch: str, name_status: str) -> list[str] | None:
    """List the violations in a branch's changes, or None when the branch names no role."""
    parsed = parse_branch(branch)
    if parsed is None:
        return None
    role, _ticket = parsed
    return violations(role, parse_name_status(name_status))


def _problem(role: Role, change: Change) -> str | None:
    if _covers(PROTECTED, change.path):
        return f"{change.path}: protected; only the repository owner changes it"
    if not _covers(WRITE_AREAS[role], change.path):
        return f"{change.path}: outside the {role} role's area"
    if role in ADD_ONLY and change.status != ADDED:
        return f"{change.path}: the {role} role may add files, not change or remove them"
    return None


def _covers(names: Iterable[str], path: str) -> bool:
    return any(path == name or (name.endswith("/") and path.startswith(name)) for name in names)
