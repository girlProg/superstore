"""Paystack's REST API, called directly: no SDK, as the ticket asks.

Every call is checked for a transport or API error with `PaystackError`, so a caller
never mistakes a failed call for a declined payment.
"""

import hashlib
import hmac
import json
import urllib.error
import urllib.request
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from django.conf import settings

BASE_URL = "https://api.paystack.co"
CURRENCY = "NGN"
TIMEOUT = 15


class PaystackError(Exception):
    """Paystack could not be reached, or answered that the call itself was wrong."""


@dataclass(frozen=True, slots=True)
class Initialized:
    reference: str
    authorization_url: str


@dataclass(frozen=True, slots=True)
class Verified:
    reference: str
    successful: bool
    amount: Decimal
    currency: str


def naira_to_kobo(amount: Decimal) -> int:
    return int((amount * 100).to_integral_value())


def initialize_transaction(
    *, email: str, amount: Decimal, reference: str, callback_url: str
) -> Initialized:
    payload = {
        "email": email,
        "amount": naira_to_kobo(amount),
        "currency": CURRENCY,
        "reference": reference,
        "callback_url": callback_url,
    }
    data = _call("POST", "/transaction/initialize", payload)
    return Initialized(reference=data["reference"], authorization_url=data["authorization_url"])


def verify_transaction(reference: str) -> Verified:
    data = _call("GET", f"/transaction/verify/{reference}")
    return Verified(
        reference=data["reference"],
        successful=data["status"] == "success",
        amount=Decimal(data["amount"]) / 100,
        currency=data["currency"],
    )


def signature_is_valid(*, body: bytes, signature: str) -> bool:
    """Check a webhook call's `x-paystack-signature` header against the secret key."""
    expected = hmac.new(settings.PAYSTACK_SECRET_KEY.encode(), body, hashlib.sha512).hexdigest()
    return hmac.compare_digest(expected, signature)


def _call(method: str, path: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
    body = json.dumps(payload).encode() if payload is not None else None
    request = urllib.request.Request(  # noqa: S310 (api.paystack.co only, never an address a caller supplies)
        f"{BASE_URL}{path}",
        data=body,
        method=method,
        headers={
            "Authorization": f"Bearer {settings.PAYSTACK_SECRET_KEY}",
            "Content-Type": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT) as response:  # noqa: S310
            parsed = json.load(response)
    except urllib.error.HTTPError as error:
        message = f"Paystack answered {error.code}: {error.read().decode(errors='replace')}"
        raise PaystackError(message) from error
    except (urllib.error.URLError, TimeoutError) as error:
        message = "Paystack could not be reached."
        raise PaystackError(message) from error
    if not parsed.get("status"):
        message = f"Paystack refused the call: {parsed.get('message', 'no message given')}"
        raise PaystackError(message)
    data: dict[str, Any] = parsed["data"]
    return data
