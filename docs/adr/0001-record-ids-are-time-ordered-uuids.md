# 0001 Record IDs are time-ordered UUIDs

Status: accepted, 28 Nov 2026

Every table of ours uses a time-ordered UUID (version 7) as its ID, not a number from the database. A link to an order or an account then gives nothing to guess, and a record can be given its final ID before it reaches the database.

Rejected: numbered IDs from the database.

Consequences: an order also needs a short number that customers and staff can read out. Changing the ID type after go-live is a difficult migration. Tables that belong to Django itself, such as sessions, keep their own IDs.
