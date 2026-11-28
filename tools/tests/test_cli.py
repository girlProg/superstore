from pathlib import Path

import pytest

from superstore_tools.cli import main

VALID = """\
questions: {}
tickets:
  - id: FR-01
    title: Offline registration
    module: registration
    risk: medium
    status: draft
    requirement: Enrol records offline.
    test: Capture offline, then sync once.
"""


def test_a_valid_map_passes(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    path = tmp_path / "features.yaml"
    path.write_text(VALID, encoding="utf-8")

    assert main(["validate-map", str(path)]) == 0
    assert "1 tickets, 0 questions, no problems" in capsys.readouterr().out


def test_a_map_with_problems_fails_and_lists_them(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "features.yaml"
    path.write_text(VALID.replace("risk: medium", "risk: severe"), encoding="utf-8")

    assert main(["validate-map", str(path)]) == 1
    assert "FR-01: 'risk' is 'severe'" in capsys.readouterr().out


def test_a_missing_map_fails_with_a_message(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["validate-map", str(tmp_path / "absent.yaml")]) == 1
    assert "cannot be read" in capsys.readouterr().out


def test_a_branch_with_no_role_passes_without_reading_git(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert main(["check-paths", "--branch", "fix-typo", "--base", "origin/main"]) == 0
    assert "names no role" in capsys.readouterr().out
