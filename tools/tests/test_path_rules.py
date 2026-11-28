import pytest

from superstore_tools.path_rules import (
    Change,
    Role,
    check_branch,
    parse_branch,
    parse_name_status,
    violations,
)


@pytest.mark.parametrize(
    ("role", "change"),
    [
        (Role.SPEC, Change("A", "tests/acceptance/FR-07/test_attendance.py")),
        (Role.SPEC, Change("M", "tests/rules/eligibility/test_threshold.py")),
        (Role.BUILD, Change("M", "backend/eligibility/services.py")),
        (Role.BUILD, Change("A", "backend/eligibility/migrations/0002_decision.py")),
        (Role.BUILD, Change("D", "frontend/src/pages/old.tsx")),
        (Role.CHALLENGE, Change("A", "tests/challenge/FR-07/test_boundaries.py")),
        (Role.TICKET, Change("M", "board/features.yaml")),
    ],
)
def test_a_role_may_change_files_in_its_own_area(role: Role, change: Change) -> None:
    assert violations(role, [change]) == []


@pytest.mark.parametrize(
    ("role", "path"),
    [
        (Role.BUILD, "tests/acceptance/FR-07/test_attendance.py"),
        (Role.BUILD, "tests/challenge/FR-07/test_boundaries.py"),
        (Role.BUILD, "board/features.yaml"),
        (Role.SPEC, "backend/eligibility/services.py"),
        (Role.CHALLENGE, "tests/acceptance/FR-07/test_attendance.py"),
        (Role.TICKET, "backend/eligibility/services.py"),
        (Role.BUILD, "backendish/notes.md"),
    ],
)
def test_a_role_may_not_change_files_outside_its_area(role: Role, path: str) -> None:
    assert violations(role, [Change("M", path)]) == [f"{path}: outside the {role} role's area"]


@pytest.mark.parametrize(
    "path",
    [
        ".github/workflows/checks.yml",
        ".claude/settings.json",
        "deploy/deploy.sh",
        "docs/adr/0005-record-ids-are-time-ordered-uuids.md",
        "docs/roles/reviewer.md",
        "docs/workflow/adr/0001-separate-roles.md",
        "tools/src/superstore_tools/path_rules.py",
        "CLAUDE.md",
        "GLOSSARY.md",
        "Makefile",
        "board/locked-tests.txt",
    ],
)
@pytest.mark.parametrize("role", list(Role))
def test_no_role_may_change_a_protected_file(role: Role, path: str) -> None:
    assert violations(role, [Change("M", path)]) == [
        f"{path}: protected; only the repository owner changes it"
    ]


@pytest.mark.parametrize("status", ["M", "D"])
def test_the_challenger_may_only_add_tests(status: str) -> None:
    change = Change(status, "tests/challenge/FR-07/test_boundaries.py")

    assert violations(Role.CHALLENGE, [change]) == [
        f"{change.path}: the challenge role may add files, not change or remove them"
    ]


def test_a_rename_is_checked_at_both_ends() -> None:
    output = "M\tbackend/a.py\nR087\ttests/acceptance/FR-07/test_x.py\tbackend/test_x.py\n"

    assert parse_name_status(output) == [
        Change("M", "backend/a.py"),
        Change("D", "tests/acceptance/FR-07/test_x.py"),
        Change("A", "backend/test_x.py"),
    ]


def test_a_malformed_line_is_refused() -> None:
    with pytest.raises(ValueError, match="not a name-status line"):
        parse_name_status("backend/a.py\n")


@pytest.mark.parametrize(
    ("branch", "expected"),
    [
        ("spec-FR-07", (Role.SPEC, "FR-07")),
        ("build-FR-07-attendance-capture", (Role.BUILD, "FR-07")),
        ("challenge-CR-12", (Role.CHALLENGE, "CR-12")),
        ("ticket-ENG-03", (Role.TICKET, "ENG-03")),
        ("main", None),
        ("claude/build-FR-07", None),
        ("build-FR-7", None),
        ("review-FR-07", None),
        ("build-FR-07/extra", None),
    ],
)
def test_the_branch_name_carries_the_role_and_ticket(
    branch: str, expected: tuple[Role, str] | None
) -> None:
    assert parse_branch(branch) == expected


def test_a_build_branch_that_moves_a_test_into_the_backend_is_caught() -> None:
    output = "R100\ttests/acceptance/FR-07/test_x.py\tbackend/test_x.py\n"

    assert check_branch("build-FR-07", output) == [
        "tests/acceptance/FR-07/test_x.py: outside the build role's area"
    ]


def test_a_branch_with_no_role_is_not_judged() -> None:
    assert check_branch("fix-typo", "M\ttools/pyproject.toml\n") is None
