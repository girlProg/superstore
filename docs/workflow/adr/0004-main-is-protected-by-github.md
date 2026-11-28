# 0004 GitHub's branch protection guards `main`

Status: accepted, 28 Nov 2026

The repository is public, so GitHub Free gives it branch protection. `main` takes changes only through a pull request whose checks (Tools and feature map, Backend, Frontend) pass on its latest commit. Force pushes and deleting `main` are refused, and the rules apply to the owner's account too, because every agent acts under that account.

Rejected: leaving `main` open and relying on the pipeline alone to detect a direct push after it happens.

Consequences: no one, the owner included, pushes straight to `main`; every change, even a one-line fix, goes through a pull request. A pull request needs no approving review, since there is one person. Turning the rules off is a setting only the owner can change, and doing so should be recorded here.
