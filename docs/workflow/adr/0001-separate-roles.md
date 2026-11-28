# 0001 Four separate agent roles, and a merger that is a rule

Status: accepted, 28 Nov 2026

A ticket passes through a test writer, a developer, a challenger and a reviewer. Each is a new session that starts with no memory of the others and may write only in its own area: the test writer in `tests/acceptance/` and `tests/rules/`, the developer in `backend/` and `frontend/`, the challenger in `tests/challenge/` by adding files, the reviewer nowhere. The merge is done by a fixed pipeline rule, not by an agent. An agent that wrote the code tends to write tests that agree with it, so the developer's own unit tests do not count as evidence.

Rejected: one agent that writes the tests, the code and the review.

Consequences: the tests that count live outside `backend/` and `frontend/`, where the developer cannot edit them. All roles act under one GitHub account, so the role is carried by the branch name (`build-FR-07`) and checked by `tools/src/superstore_tools/path_rules.py`.
