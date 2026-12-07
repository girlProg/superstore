"""Shared setup for the role tests, which run from backend/ with the backend's settings.

Run them with `make backend-test`, and the ones that drive a browser with `make browser-check`.
Run alone, without the backend's settings, pytest skips these tests silently or fails on
import, so the run stops here instead.

A test drives a browser by asking for Playwright's `page` (or `context`, `new_context` or
`browser`). It then gets a phone-sized screen, the backend and the built shop on one address,
and a database it can fill through the models before it opens a screen.
"""

import mimetypes
from pathlib import Path
from typing import TYPE_CHECKING, Any, Final

import pytest
from django.conf import settings
from django.urls import Resolver404, resolve
from pytest_django.live_server_helper import LiveServer

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator
    from wsgiref.types import StartResponse, WSGIApplication, WSGIEnvironment

    from playwright.sync_api import BrowserContext, Playwright, Response, WebError
    from pytest_playwright.pytest_playwright import CreateContextCallback

EXPECTED_SETTINGS = "config.settings.test"

# Where `make frontend-build` leaves the shop.
BUILT_SHOP: Final = Path(__file__).resolve().parent.parent / "frontend" / "dist"

# FR-02 judges the shop on a screen 360 px wide. 800 is a common height at that width.
PHONE: Final = {"width": 360, "height": 800}


def pytest_configure(config: pytest.Config) -> None:
    config.addinivalue_line("markers", "browser: drives a real browser (make browser-test)")


def pytest_sessionstart(session: pytest.Session) -> None:
    if not settings.configured or settings.SETTINGS_MODULE != EXPECTED_SETTINGS:
        pytest.exit(
            f"The role tests need the backend settings ({EXPECTED_SETTINGS}). "
            "Run them with `make backend-test`.",
            returncode=pytest.ExitCode.USAGE_ERROR,
        )


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    # Every way to reach a browser goes through the `playwright` fixture, so this marks
    # each browser test without relying on its writer to.
    for item in items:
        if "playwright" in getattr(item, "fixturenames", ()):
            item.add_marker(pytest.mark.browser)


@pytest.fixture(scope="session")
def live_server() -> Iterator[LiveServer]:
    """The backend, with the built shop answering every address the backend does not."""
    if not (BUILT_SHOP / "index.html").is_file():
        pytest.fail(f"The shop is not built in {BUILT_SHOP}. Run `make browser-check`.")
    server = LiveServer("localhost", start=False)
    backend = server.thread.static_handler
    server.thread.static_handler = lambda application: ShopFiles(backend(application))
    server.start()
    yield server
    server.stop()


@pytest.fixture(scope="session")
def base_url(live_server: LiveServer) -> str:
    return live_server.url


@pytest.fixture(scope="session")
def playwright(playwright: Playwright) -> Iterator[Playwright]:
    # Playwright's synchronous API keeps an event loop running in the tests' thread, and
    # Django refuses database calls from such a thread unless this is set. The live server
    # answers the browser from a thread of its own, which this does not touch.
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("DJANGO_ALLOW_ASYNC_UNSAFE", "true")
        yield playwright


@pytest.fixture(scope="session")
def browser_context_args(browser_context_args: dict[str, Any]) -> dict[str, Any]:
    return {
        **browser_context_args,
        "viewport": PHONE,
        "is_mobile": True,
        "has_touch": True,
        # Numbers, prices and times read the same on every machine that runs the tests.
        "locale": settings.LANGUAGE_CODE,
        "timezone_id": settings.TIME_ZONE,
    }


@pytest.fixture
def new_context(new_context: CreateContextCallback) -> Iterator[CreateContextCallback]:
    """Fail the test when a screen it opened threw, lost its code or got a backend error.

    This holds whatever the test itself checks, so a broken screen cannot pass unseen.
    """
    contexts: list[BrowserContext] = []
    problems: list[str] = []

    def watched(**kwargs: Any) -> BrowserContext:
        context = new_context(**kwargs)
        context.on("weberror", lambda error: problems.append(_script_error(error)))
        context.on("response", lambda response: problems.extend(_failed_response(response)))
        contexts.append(context)
        return context

    yield watched
    for context in contexts:
        # Closing first delivers every event the browser has not reported yet.
        context.close()
    if problems:
        pytest.fail("\n".join(problems), pytrace=False)


def _script_error(error: WebError) -> str:
    where = error.page.url if error.page else "a closed page"
    return f"A script on {where} threw: {error.error.message}"


def _failed_response(response: Response) -> list[str]:
    request = response.request
    code_lost = response.status >= 400 and request.resource_type in {"script", "stylesheet"}
    if response.status >= 500 or code_lost:
        return [f"{request.method} {response.url} answered {response.status}"]
    return []


class ShopFiles:
    """Serve the built shop on the backend's own address, for addresses the backend lacks.

    A page load at any address the shop has no file for gets the shop's index page, so the
    shop can draw that screen itself.
    """

    def __init__(self, backend: WSGIApplication) -> None:
        self.backend = backend

    def __call__(self, environ: WSGIEnvironment, start_response: StartResponse) -> Iterable[bytes]:
        method = environ["REQUEST_METHOD"]
        path = environ.get("PATH_INFO", "/")
        if method not in {"GET", "HEAD"} or _backend_answers(path):
            return self.backend(environ, start_response)
        file = _built_file(path)
        if file is None and "text/html" in environ.get("HTTP_ACCEPT", ""):
            file = BUILT_SHOP / "index.html"
        if file is None:
            start_response("404 Not Found", [("Content-Type", "text/plain")])
            return [b"Not found"]
        body = file.read_bytes()
        content_type = mimetypes.guess_type(file.name)[0] or "application/octet-stream"
        start_response(
            "200 OK", [("Content-Type", content_type), ("Content-Length", str(len(body)))]
        )
        return [] if method == "HEAD" else [body]


def _backend_answers(path: str) -> bool:
    if path.startswith((settings.STATIC_URL, settings.MEDIA_URL)):
        return True
    # Django's CommonMiddleware sends an address without its final slash on to the one with it.
    return _resolves(path) or _resolves(f"{path}/")


def _resolves(path: str) -> bool:
    try:
        resolve(path)
    except Resolver404:
        return False
    return True


def _built_file(path: str) -> Path | None:
    file = (BUILT_SHOP / path.lstrip("/")).resolve()
    if file.is_relative_to(BUILT_SHOP) and file.is_file():
        return file
    return None
