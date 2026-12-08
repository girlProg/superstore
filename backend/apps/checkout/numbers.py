"""The short reference an order gets, for a customer or a staff member to read out loud.

ADR 0001 gives every record a UUID that is not read out; an order also needs this.
"""

import secrets

# No 0/O or 1/I: read-aloud safe. 6 characters from this alphabet is over a billion
# combinations, so a collision is vanishingly unlikely; `generate_order_reference` still
# retries on one.
ALPHABET = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"
LENGTH = 6


def random_order_reference() -> str:
    return "".join(secrets.choice(ALPHABET) for _ in range(LENGTH))
