import io
import json
import urllib.error
from email.message import Message
from typing import Any
from unittest.mock import MagicMock, patch

import pytest
from django.test import override_settings

from apps.customers.termii import TermiiError, send_code_sms


@override_settings(TERMII_API_KEY="a-live-key", TERMII_SENDER_ID="Superstore")
def test_a_configured_key_calls_termii() -> None:
    response = MagicMock()
    response.__enter__.return_value = response
    response.read.return_value = b'{"message_id": "1"}'
    with patch("urllib.request.urlopen", return_value=response) as urlopen:
        send_code_sms("+2348012345678", "123456")

    request = urlopen.call_args[0][0]
    body: dict[str, Any] = json.loads(request.data)
    assert body["api_key"] == "a-live-key"
    assert body["to"] == "+2348012345678"


@override_settings(TERMII_API_KEY="a-live-key")
def test_an_http_error_from_termii_is_reported() -> None:
    error = urllib.error.HTTPError("url", 400, "Bad Request", Message(), io.BytesIO(b"bad request"))
    with patch("urllib.request.urlopen", side_effect=error), pytest.raises(TermiiError):
        send_code_sms("+2348012345678", "123456")


@override_settings(TERMII_API_KEY="a-live-key")
def test_termii_being_unreachable_is_reported() -> None:
    with (
        patch("urllib.request.urlopen", side_effect=urllib.error.URLError("no route")),
        pytest.raises(TermiiError),
    ):
        send_code_sms("+2348012345678", "123456")
