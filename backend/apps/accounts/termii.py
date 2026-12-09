"""Termii's REST API, called directly: no SDK, as the ticket asks.

Until the owner gives a live key, `TERMII_API_KEY` is empty and a message is logged
instead of sent, the same way the console email backend stands in for real mail.
"""

import json
import logging
import urllib.error
import urllib.request
from typing import Any

from django.conf import settings

TIMEOUT = 15
logger = logging.getLogger(__name__)


class TermiiError(Exception):
    """Termii could not be reached, or answered that the call itself was wrong."""


def send_code_sms(to: str, code: str) -> None:
    message = f"Your sign-in code is {code}. It expires in 10 minutes."
    if not settings.TERMII_API_KEY:
        logger.info("Termii is not configured; would send to %s: %s", to, message)
        return
    payload = {
        "api_key": settings.TERMII_API_KEY,
        "to": to,
        "from": settings.TERMII_SENDER_ID,
        "sms": message,
        "type": "plain",
        "channel": "dnd",
    }
    _call("/api/sms/send", payload)


def _call(path: str, payload: dict[str, Any]) -> None:
    body = json.dumps(payload).encode()
    request = urllib.request.Request(  # noqa: S310 (settings.TERMII_BASE_URL, never a caller-supplied address)
        f"{settings.TERMII_BASE_URL}{path}",
        data=body,
        method="POST",
        # Named, as for Paystack: some API edges refuse Python's default urllib agent.
        headers={"Content-Type": "application/json", "User-Agent": "Superstore/1.0"},
    )
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT) as response:  # noqa: S310
            json.load(response)
    except urllib.error.HTTPError as error:
        message = f"Termii answered {error.code}: {error.read().decode(errors='replace')}"
        raise TermiiError(message) from error
    except (urllib.error.URLError, TimeoutError) as error:
        message = "Termii could not be reached."
        raise TermiiError(message) from error
