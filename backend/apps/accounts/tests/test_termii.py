import io
import json
import threading
import urllib.error
from email.message import Message
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import TYPE_CHECKING, ClassVar

import pytest

from apps.accounts.termii import TermiiError, send_code_sms

if TYPE_CHECKING:
    from collections.abc import Iterator

    from pytest_django import Settings


class _Termii(BaseHTTPRequestHandler):
    received: ClassVar[list[tuple[str, bytes]]] = []

    def do_POST(self) -> None:
        length = int(self.headers.get("Content-Length", 0))
        type(self).received.append((self.path, self.rfile.read(length)))
        body = json.dumps({"message_id": "generated-termii-message-id"}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_args: object) -> None:
        pass


@pytest.fixture
def termii(settings: Settings) -> Iterator[type[_Termii]]:
    _Termii.received = []
    server = ThreadingHTTPServer(("127.0.0.1", 0), _Termii)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    settings.TERMII_BASE_URL = f"http://127.0.0.1:{server.server_port}"
    settings.TERMII_API_KEY = "generated-termii-key-for-tests"
    settings.TERMII_SENDER_ID = "Superstore"
    try:
        yield _Termii
    finally:
        server.shutdown()
        thread.join()


def test_without_a_key_nothing_is_sent(settings: Settings) -> None:
    settings.TERMII_API_KEY = ""

    send_code_sms("+2348012345678", "123456")  # does not raise, nothing to call


def test_a_code_is_posted_to_termiis_sms_route(termii: type[_Termii]) -> None:
    send_code_sms("+2348012345678", "123456")

    path, body = termii.received[-1]
    payload = json.loads(body)
    assert path == "/api/sms/send"
    assert payload["to"] == "+2348012345678"
    assert "123456" in payload["sms"]
    assert payload["channel"] == "dnd"


def test_an_http_error_from_termii_is_raised(
    termii: type[_Termii],  # noqa: ARG001 (sets settings.TERMII_API_KEY, so the call is made)
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def failing_urlopen(*_args: object, **_kwargs: object) -> None:
        message = "url"
        raise urllib.error.HTTPError(
            message, 400, "Bad Request", Message(), io.BytesIO(b"bad request")
        )

    monkeypatch.setattr("urllib.request.urlopen", failing_urlopen)

    with pytest.raises(TermiiError, match="400"):
        send_code_sms("+2348012345678", "123456")


def test_termii_being_unreachable_is_raised(
    termii: type[_Termii],  # noqa: ARG001 (sets settings.TERMII_API_KEY, so the call is made)
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def failing_urlopen(*_args: object, **_kwargs: object) -> None:
        message = "unreachable"
        raise urllib.error.URLError(message)

    monkeypatch.setattr("urllib.request.urlopen", failing_urlopen)

    with pytest.raises(TermiiError, match="could not be reached"):
        send_code_sms("+2348012345678", "123456")
