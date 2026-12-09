import hashlib
import hmac
import json
import urllib.error
import urllib.request
from decimal import Decimal
from typing import Any, Self

import pytest
from django.test import override_settings

from apps.checkout import paystack


def test_naira_to_kobo() -> None:
    assert paystack.naira_to_kobo(Decimal("1234.56")) == 123456


@override_settings(PAYSTACK_SECRET_KEY="sk_test_secret")
def test_signature_is_valid_for_a_correctly_signed_body() -> None:
    body = b'{"event": "charge.success"}'
    signature = hmac.new(b"sk_test_secret", body, hashlib.sha512).hexdigest()

    assert paystack.signature_is_valid(body=body, signature=signature) is True


@override_settings(PAYSTACK_SECRET_KEY="sk_test_secret")
def test_signature_is_invalid_for_a_tampered_body() -> None:
    signature = hmac.new(b"sk_test_secret", b"original", hashlib.sha512).hexdigest()

    assert paystack.signature_is_valid(body=b"tampered", signature=signature) is False


class _FakeResponse:
    def __init__(self, payload: dict[str, Any]) -> None:
        self._payload = payload

    def read(self) -> bytes:
        return json.dumps(self._payload).encode()

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_args: object) -> None:
        return None


def test_initialize_transaction_reads_the_authorization_url(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    payload = {
        "status": True,
        "data": {"reference": "ref-1", "authorization_url": "https://pay.example/1"},
    }
    monkeypatch.setattr("urllib.request.urlopen", lambda *_a, **_kw: _FakeResponse(payload))

    initialized = paystack.initialize_transaction(
        email="a@example.test", amount=Decimal("100.00"), reference="ref-1"
    )

    assert initialized.reference == "ref-1"
    assert initialized.authorization_url == "https://pay.example/1"


def test_a_call_paystack_refuses_raises_paystack_error(monkeypatch: pytest.MonkeyPatch) -> None:
    payload = {"status": False, "message": "Invalid key"}
    monkeypatch.setattr("urllib.request.urlopen", lambda *_a, **_kw: _FakeResponse(payload))

    with pytest.raises(paystack.PaystackError):
        paystack.verify_transaction("ref-1")


def test_a_transport_failure_raises_paystack_error(monkeypatch: pytest.MonkeyPatch) -> None:
    def fails(*_args: object, **_kwargs: object) -> None:
        message = "no network"
        raise urllib.error.URLError(message)

    monkeypatch.setattr("urllib.request.urlopen", fails)

    with pytest.raises(paystack.PaystackError):
        paystack.verify_transaction("ref-1")


def test_calls_name_the_shop_rather_than_pythons_default_agent(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Paystack's Cloudflare edge answers "Python-urllib" with 403 "error code: 1010".
    seen: list[str] = []

    def records(request: urllib.request.Request, **_kwargs: object) -> _FakeResponse:
        seen.append(request.get_header("User-agent", ""))
        return _FakeResponse({"status": True, "data": {"status": "success", "amount": 100}})

    monkeypatch.setattr("urllib.request.urlopen", records)

    paystack.verify_transaction("ref-1")

    assert seen == [paystack.USER_AGENT]
    assert not seen[0].startswith("Python-urllib")
