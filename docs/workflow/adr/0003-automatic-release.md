# 0003 Release is automatic; High-risk changes wait for a tap

Status: accepted, 28 Nov 2026

A commit that passes the tests on staging is released to production with no one at a computer. If it touches a ticket marked `risk: high` in `board/features.yaml`, a listener on the production server sends the owner a Telegram message with Release and Hold buttons, and waits.

Rejected: a release button for every change.

Consequences: a change that touches no High-risk ticket reaches production with no person in the loop. The staging tests, the challenger, the review and the path rules are what stand in the way. An approval is as safe as the owner's Telegram account.
