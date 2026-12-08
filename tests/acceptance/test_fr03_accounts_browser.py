"""Browser tests for ticket FR-03, customer accounts: signing in only, in board/features.yaml.

No reference picture exists yet for the sign-in screen (the gap between reference pictures
11 and 13 is presumably reserved for it) — flagged to the owner, who gives one for every
screen before it is built. Until then these tests assume nothing about layout or colour, only
what the ticket's own words require, and check being signed in by asking the backend's own
session address rather than guessing at signed-in wording or an account screen the owner has
not pictured either:

- "/sign-in" has a labelled textbox "Email or phone" and a button "Send code". Submitting
  sends POST /api/v1/auth/code/, test_fr03_accounts.py's shape, with whichever of "email" or
  "phone" the value looks like.
- Once a code is sent, a labelled textbox "Code" and a button "Sign in" are visible (on the
  same screen or the next); submitting sends POST /api/v1/auth/sign-in/. A wrong code shows
  some visible text and leaves the visitor signed out.
- On the right code the visitor is signed in: GET /api/v1/session/ answers
  "is_signed_in": true from then on, as test_fr03_accounts.py describes.

These tests are skipped until the build adds /api/v1/auth/code/, and are meant to be replaced
or extended once the owner gives a reference picture for the screen itself.
"""

from __future__ import annotations

import re

import pytest
from django.core import mail
from django.urls import Resolver404, resolve
from playwright.sync_api import Page, expect

CODE = "/api/v1/auth/code/"

CODE_PATTERN = re.compile(r"\b\d{6}\b")


def is_routed(address: str) -> bool:
    try:
        resolve(address)
    except Resolver404:
        return False
    return True


pytestmark = pytest.mark.skipif(
    not is_routed(CODE), reason="FR-03, customer accounts, is not built yet"
)


def mailed_code(sent_before: int) -> str:
    assert len(mail.outbox) == sent_before + 1
    found = CODE_PATTERN.search(mail.outbox[-1].body)
    assert found, mail.outbox[-1].body
    return found.group()


def wait_signed_in(page: Page, *, signed_in: bool) -> None:
    page.wait_for_function(
        """(expected) => fetch('/api/v1/session/')
            .then((response) => response.json())
            .then((session) => session.is_signed_in === expected)""",
        arg=signed_in,
    )


def assert_fits_the_phone(page: Page) -> None:
    assert page.viewport_size is not None
    assert page.evaluate("document.documentElement.scrollWidth") <= page.viewport_size["width"]


def test_a_customer_signs_in_with_an_emailed_code(page: Page) -> None:
    page.goto("/sign-in")
    sent_before = len(mail.outbox)

    page.get_by_label("Email or phone", exact=True).fill("amina@example.test")
    page.get_by_role("button", name="Send code", exact=True).tap()

    code_field = page.get_by_label("Code", exact=True)
    expect(code_field).to_be_visible()
    wait_signed_in(page, signed_in=False)
    assert_fits_the_phone(page)

    code_field.fill(mailed_code(sent_before))
    page.get_by_role("button", name="Sign in", exact=True).tap()

    wait_signed_in(page, signed_in=True)


def test_a_wrong_code_leaves_the_visitor_signed_out(page: Page) -> None:
    page.goto("/sign-in")
    sent_before = len(mail.outbox)

    page.get_by_label("Email or phone", exact=True).fill("amina@example.test")
    page.get_by_role("button", name="Send code", exact=True).tap()
    expect(page.get_by_label("Code", exact=True)).to_be_visible()
    code = mailed_code(sent_before)
    wrong_code = f"{(int(code) + 1) % 1_000_000:06d}"

    page.get_by_label("Code", exact=True).fill(wrong_code)
    page.get_by_role("button", name="Sign in", exact=True).tap()

    expect(page.get_by_role("alert")).to_be_visible()
    wait_signed_in(page, signed_in=False)
