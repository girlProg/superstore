"""Acceptance tests for ticket FR-03, customer accounts, in board/features.yaml.

No passwords and no separate sign-up: a customer gives an email address or a phone number,
gets a one-time code, and the account exists from the first successful sign-in.

Requesting a code
------------------
- POST /api/v1/auth/code/ with exactly one of {"email": str} or {"phone": str} answers 200
  with {"detail": str}, whether or not that address has ever signed in before (so the form
  cannot reveal who has an account). 400 for neither key, both keys, or a badly formed email
  or phone. 429 with {"detail": str} once an address has asked for a code too often (these
  tests assume more than 3 requests for the same address inside 10 minutes; the build settles
  the exact limit, flagged to the owner).
- The code is six digits, lasts ten minutes and dies after five wrong tries at verifying it.
  Only a hash of it is stored (assumed model apps.accounts.models.SignInCode, with fields
  "email", "phone" (exactly one set), "hashed_code", "expires_at", "wrong_tries" and
  "consumed_at"; the build may choose other names, in which case the two tests that reach
  into the model need matching changes). A new request for the same address voids any
  pending code it already had.
- A phone code goes out through Termii's DND route, called by REST, no SDK, against
  settings.TERMII_BASE_URL with settings.TERMII_API_KEY (test settings only, no live key).
  An email code goes out through the mail the server already sends.

Signing in
----------
- POST /api/v1/auth/sign-in/ with {"email" | "phone": str, "code": "123456"} answers 200
  with {"is_staff": false}, the same shape as GET /api/v1/session/, and signs the visitor in
  (a session cookie, as staff's sign-in does), creating the account on the address's first
  correct code. 400 with {"detail": str} for a wrong code, an expired one, one with no
  pending code, or one already dead from wrong tries; the message does not say which. Signing
  in consumes the code (it cannot be used again) and voids every other pending code for that
  address.
- GET /api/v1/session/ gains "is_signed_in": bool, true for a signed-in customer as well as
  for staff.
- Signing in with a phone number or email that earlier orders (test_fr05_checkout.py) were
  placed under, before any account existed, joins those orders to the account; from then on
  they are among the account's past orders, below.

Saved addresses
----------------
- GET /api/v1/addresses/, signed in only, answers 200 with
  {"addresses": [{"id", "street_address", "area", "landmark"}]}, oldest first.
- POST /api/v1/addresses/, signed in only, with
  {"street_address": str, "area": str, "landmark": str (blank allowed)} answers 201 with one
  such address and adds it; a customer may hold more than one. 401 or 403 signed out.

Past orders
------------
- GET /api/v1/orders/, signed in only, answers 200 with
  {"orders": [{"id", "reference", "status", "subtotal", "confirmed_total", "placed_at"}]},
  the per-order fields test_fr05_checkout.py's private order page answers plus "placed_at"
  (assumed; the build may name it otherwise), for this account's own orders only. 401 or 403
  signed out. Reading past orders needs an order to read, which needs FR-05's checkout
  address, so those tests are skipped separately until that address exists too.

The phone's basket moving into the account
--------------------------------------------
- POST /api/v1/auth/sign-in/ may also carry
  {"basket": {"items": [{"product", "quantity", "missing_item_choice"}, ...]}}, the phone's
  held basket in test_fr04_basket.py's shape. On a correct code the build saves these items
  against the account (replacing anything saved for it before), priced from the shelf.
- GET /api/v1/basket/account/, signed in only, answers 200 with
  {"items": [...], "subtotal": ...}, test_fr04_basket.py's /api/v1/basket/ shape, for
  whatever was last saved this way; so a basket sent at sign-in on one device is read back
  signing in on another. (This address and the "basket" key on sign-in are this ticket's own
  assumption for what "moves into the account" means, flagged to the owner, since FR-04
  keeps no server-side basket otherwise.)

These tests are skipped until the build adds /api/v1/auth/code/.
"""

from __future__ import annotations

import json
import re
import threading
from datetime import timedelta
from decimal import Decimal
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import TYPE_CHECKING, Any, ClassVar

import pytest
from django.apps import apps
from django.contrib.auth.hashers import check_password
from django.core import mail
from django.urls import Resolver404, resolve
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.catalog.models import Category, Product

if TYPE_CHECKING:
    from collections.abc import Iterator

    from pytest_django import Settings

CODE = "/api/v1/auth/code/"
SIGN_IN = "/api/v1/auth/sign-in/"
SESSION = "/api/v1/session/"
ADDRESSES = "/api/v1/addresses/"
ORDERS = "/api/v1/orders/"
ACCOUNT_BASKET = "/api/v1/basket/account/"
CHECKOUT = "/api/v1/checkout/"
SLOTS = "/api/v1/delivery-slots/"
STORE = "/api/v1/store/"

CODE_PATTERN = re.compile(r"\b\d{6}\b")

_DAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")


def is_routed(address: str) -> bool:
    try:
        resolve(address)
    except Resolver404:
        return False
    return True


pytestmark = [
    pytest.mark.django_db,
    pytest.mark.skipif(not is_routed(CODE), reason="FR-03, customer accounts, is not built yet"),
]

needs_checkout = pytest.mark.skipif(
    not is_routed(CHECKOUT), reason="FR-05, checkout, is not built yet"
)


# ---- a mocked Termii, a tiny HTTP server of our own, the way test_fr05_checkout.py mocks
# ---- Paystack ----


class _Termii(BaseHTTPRequestHandler):
    received: ClassVar[list[tuple[str, bytes]]] = []

    def do_POST(self) -> None:  # noqa: N802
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
    try:
        yield _Termii
    finally:
        server.shutdown()
        thread.join()


# ---- shared helpers ----


@pytest.fixture
def visitor() -> APIClient:
    return APIClient()


def request_code(client: APIClient, **address: str) -> Any:  # noqa: ANN401
    return client.post(CODE, address, format="json")


def sign_in(client: APIClient, code: str, **fields: object) -> Any:  # noqa: ANN401
    return client.post(SIGN_IN, fields | {"code": code}, format="json")


def email_code(client: APIClient, email: str) -> str:
    sent_before = len(mail.outbox)
    response = request_code(client, email=email)
    assert response.status_code == 200, response.content
    assert len(mail.outbox) == sent_before + 1
    found = CODE_PATTERN.search(mail.outbox[-1].body)
    assert found, mail.outbox[-1].body
    return found.group()


def phone_code(client: APIClient, termii: type[_Termii], phone: str) -> str:
    response = request_code(client, phone=phone)
    assert response.status_code == 200, response.content
    assert termii.received, "Termii was never called"
    found = CODE_PATTERN.search(termii.received[-1][1].decode())
    assert found, termii.received[-1]
    return found.group()


def another_code(code: str) -> str:
    """Any six-digit code other than the one given."""
    return f"{(int(code) + 1) % 1_000_000:06d}"


def signed_in_customer(client: APIClient, email: str) -> None:
    code = email_code(client, email)
    response = sign_in(client, code, email=email)
    assert response.status_code == 200, response.content


def row_counts() -> dict[str, int]:
    return {model._meta.label: model._default_manager.count() for model in apps.get_models()}


def sign_in_code_model() -> type | None:
    try:
        return apps.get_model("accounts", "SignInCode")
    except LookupError:
        return None


# ---- requesting a code ----


def test_requesting_a_code_by_email_sends_a_six_digit_code_by_mail(visitor: APIClient) -> None:
    code = email_code(visitor, "amina@example.test")

    assert re.fullmatch(r"\d{6}", code)


def test_requesting_a_code_by_phone_sends_it_through_the_mocked_termii(
    visitor: APIClient, termii: type[_Termii]
) -> None:
    code = phone_code(visitor, termii, "+2348012345678")

    assert re.fullmatch(r"\d{6}", code)
    _path, body = termii.received[-1]
    assert b"2348012345678" in body


def test_an_unknown_address_answers_exactly_like_a_known_one(visitor: APIClient) -> None:
    known = "amina@example.test"
    signed_in_customer(visitor, known)

    unknown_response = request_code(APIClient(), email="never.seen@example.test")
    known_response = request_code(APIClient(), email=known)

    assert unknown_response.status_code == known_response.status_code == 200
    assert unknown_response.json() == known_response.json()


def test_requesting_a_code_refuses_neither_or_both_addresses(visitor: APIClient) -> None:
    neither = visitor.post(CODE, {}, format="json")
    both = visitor.post(
        CODE, {"email": "amina@example.test", "phone": "+2348012345678"}, format="json"
    )

    assert neither.status_code == 400, neither.content
    assert both.status_code == 400, both.content


@pytest.mark.parametrize("bad_phone", ["not a phone number", "123", ""])
def test_a_badly_formed_phone_number_is_refused(visitor: APIClient, bad_phone: str) -> None:
    response = request_code(visitor, phone=bad_phone)

    assert response.status_code == 400, response.content


@pytest.mark.parametrize("bad_email", ["not an email", "@example.test", ""])
def test_a_badly_formed_email_is_refused(visitor: APIClient, bad_email: str) -> None:
    response = request_code(visitor, email=bad_email)

    assert response.status_code == 400, response.content


def test_asking_for_a_code_too_often_is_rate_limited(visitor: APIClient) -> None:
    address = "amina@example.test"
    answers = [request_code(visitor, email=address).status_code for _ in range(4)]

    assert answers[:3] == [200, 200, 200]
    assert answers[3] == 429, answers


def test_rate_limiting_is_per_address(visitor: APIClient) -> None:
    for _ in range(3):
        request_code(visitor, email="amina@example.test")

    response = request_code(visitor, email="chidi@example.test")

    assert response.status_code == 200, response.content


# ---- only a hash is stored ----


def test_only_a_hash_of_the_code_is_stored(visitor: APIClient) -> None:
    model = sign_in_code_model()
    if model is None:
        pytest.skip("apps.accounts.models.SignInCode does not exist yet")
    code = email_code(visitor, "amina@example.test")

    row = model._default_manager.get(email="amina@example.test")

    assert code not in row.hashed_code
    assert check_password(code, row.hashed_code)


# ---- signing in ----


def test_the_right_code_signs_the_visitor_in_and_makes_the_account(visitor: APIClient) -> None:
    before = row_counts()
    code = email_code(visitor, "amina@example.test")

    response = sign_in(visitor, code, email="amina@example.test")

    assert response.status_code == 200, response.content
    assert response.json()["is_staff"] is False
    assert row_counts()[User._meta.label] == before[User._meta.label] + 1
    session = visitor.get(SESSION).json()
    assert session["is_signed_in"] is True
    assert session["is_staff"] is False


def test_signing_in_twice_with_the_same_address_reaches_the_same_account() -> None:
    address = "amina@example.test"
    first_session = APIClient()
    signed_in_customer(first_session, address)
    saved = first_session.post(
        ADDRESSES, {"street_address": "21 Ramsgreave Road", "area": "Wuse"}, format="json"
    )
    assert saved.status_code == 201, saved.content

    second_session = APIClient()
    signed_in_customer(second_session, address)
    addresses = second_session.get(ADDRESSES).json()["addresses"]

    assert any(a["street_address"] == "21 Ramsgreave Road" for a in addresses)


@pytest.mark.parametrize("wrong", ["000000", "999999"])
def test_a_wrong_code_is_refused(visitor: APIClient, wrong: str) -> None:
    code = email_code(visitor, "amina@example.test")
    wrong_code = another_code(code) if wrong == code else wrong

    response = sign_in(visitor, wrong_code, email="amina@example.test")

    assert response.status_code == 400, response.content


def test_a_code_cannot_be_used_twice(visitor: APIClient) -> None:
    code = email_code(visitor, "amina@example.test")
    sign_in(visitor, code, email="amina@example.test")

    reused = sign_in(APIClient(), code, email="amina@example.test")

    assert reused.status_code == 400, reused.content


def test_a_new_code_voids_the_one_requested_before_it(visitor: APIClient) -> None:
    first_code = email_code(visitor, "amina@example.test")
    email_code(visitor, "amina@example.test")

    response = sign_in(APIClient(), first_code, email="amina@example.test")

    assert response.status_code == 400, response.content


def test_a_code_dies_after_five_wrong_tries(visitor: APIClient) -> None:
    code = email_code(visitor, "amina@example.test")
    wrong_code = another_code(code)

    for _ in range(5):
        response = sign_in(APIClient(), wrong_code, email="amina@example.test")
        assert response.status_code == 400, response.content

    response = sign_in(APIClient(), code, email="amina@example.test")

    assert response.status_code == 400, response.content


def test_an_expired_code_is_refused(visitor: APIClient) -> None:
    model = sign_in_code_model()
    if model is None:
        pytest.skip("apps.accounts.models.SignInCode does not exist yet")
    code = email_code(visitor, "amina@example.test")
    row = model._default_manager.get(email="amina@example.test")
    row.expires_at = timezone.now() - timedelta(seconds=1)
    row.save()

    response = sign_in(APIClient(), code, email="amina@example.test")

    assert response.status_code == 400, response.content


def test_no_pending_code_is_refused_the_same_way_as_a_wrong_one(visitor: APIClient) -> None:
    response = sign_in(visitor, "123456", email="never.asked@example.test")

    assert response.status_code == 400, response.content


# ---- saved addresses ----


def test_a_signed_in_customer_can_save_more_than_one_address() -> None:
    client = APIClient()
    signed_in_customer(client, "amina@example.test")

    first = client.post(
        ADDRESSES,
        {"street_address": "21 Ramsgreave Road", "area": "Wuse", "landmark": "Pest Medic"},
        format="json",
    )
    second = client.post(
        ADDRESSES,
        {"street_address": "4 Example Close", "area": "Garki", "landmark": ""},
        format="json",
    )

    assert first.status_code == 201, first.content
    assert second.status_code == 201, second.content
    addresses = client.get(ADDRESSES).json()["addresses"]
    assert {a["street_address"] for a in addresses} == {"21 Ramsgreave Road", "4 Example Close"}


def test_addresses_are_refused_signed_out(visitor: APIClient) -> None:
    read = visitor.get(ADDRESSES)
    saved = visitor.post(
        ADDRESSES, {"street_address": "21 Ramsgreave Road", "area": "Wuse"}, format="json"
    )

    assert read.status_code in {401, 403}, read.content
    assert saved.status_code in {401, 403}, saved.content


# ---- past orders, needing FR-05's checkout too ----

ORDER_ADDRESS = {
    "street_address": "21 Ramsgreave Road",
    "area": "Wilpshire",
    "landmark": "Pest Medic",
}


BANK_DETAILS = {
    "bank": "Generated Bank",
    "account_name": "Cost Cutters Supermarket",
    "account_number": "0123456789",
}


def open_store() -> None:
    staff = APIClient()
    staff.force_login(
        User.objects.create_superuser(
            "accounts.manager@example.test", "Generated Manager", "a-generated-passphrase-91"
        )
    )
    hours = {"opens": "08:00", "closes": "20:00"}
    response = staff.patch(STORE, {"opening_hours": dict.fromkeys(_DAYS, hours)}, format="json")
    assert response.status_code == 200, response.content
    response = staff.patch(STORE, {"bank_transfer": BANK_DETAILS}, format="json")
    assert response.status_code == 200, response.content


def place_order(client: APIClient, *, phone: str, email: str | None = None) -> dict[str, Any]:
    open_store()
    snacks, _ = Category.objects.get_or_create(name="Snacks")
    puffs = Product.objects.create(
        name="Cheese puffs", category=snacks, size="Big", price=Decimal("700.00"), stock_level=12
    )
    slots = client.get(SLOTS).json()["slots"]
    assert slots, "no delivery slot is offered; is the store open?"
    body: dict[str, Any] = {
        "items": [{"product": str(puffs.pk), "quantity": 1, "missing_item_choice": "swap"}],
        "phone": phone,
        "address": ORDER_ADDRESS,
        "delivery_slot": {"date": slots[0]["date"], "start": slots[0]["start"]},
        "fulfilment": "pay_now",
        "payment_method": "bank_transfer",
    }
    if email is not None:
        body["email"] = email
    response = client.post(CHECKOUT, body, format="json")
    assert response.status_code == 201, response.content
    return response.json()


@needs_checkout
def test_a_customer_sees_only_their_own_past_orders() -> None:
    mine = APIClient()
    signed_in_customer(mine, "amina@example.test")
    placed = place_order(mine, phone="+2348011111111", email="amina@example.test")

    someone_else = APIClient()
    signed_in_customer(someone_else, "chidi@example.test")

    mine_orders = mine.get(ORDERS).json()["orders"]
    other_orders = someone_else.get(ORDERS).json()["orders"]

    assert any(order["id"] == placed["id"] for order in mine_orders)
    assert not any(order["id"] == placed["id"] for order in other_orders)


@needs_checkout
def test_past_orders_are_refused_signed_out(visitor: APIClient) -> None:
    response = visitor.get(ORDERS)

    assert response.status_code in {401, 403}, response.content


@needs_checkout
def test_an_order_placed_before_signing_in_joins_the_account_by_phone(
    termii: type[_Termii],
) -> None:
    phone = "+2348022222222"
    placed = place_order(APIClient(), phone=phone)

    client = APIClient()
    code = phone_code(client, termii, phone)
    response = sign_in(client, code, phone=phone)
    assert response.status_code == 200, response.content

    mine_orders = client.get(ORDERS).json()["orders"]
    assert any(order["id"] == placed["id"] for order in mine_orders)


@needs_checkout
def test_an_order_placed_before_signing_in_joins_the_account_by_email() -> None:
    email = "amina@example.test"
    placed = place_order(APIClient(), phone="+2348033333333", email=email)

    client = APIClient()
    signed_in_customer(client, email)

    mine_orders = client.get(ORDERS).json()["orders"]
    assert any(order["id"] == placed["id"] for order in mine_orders)


# ---- the phone's basket moving into the account ----


def test_the_basket_sent_at_sign_in_is_saved_and_priced_from_the_shelf(
    visitor: APIClient,
) -> None:
    puffs = Product.objects.create(
        name="Cheese puffs",
        category=Category.objects.create(name="Snacks"),
        size="Big",
        price=Decimal("700.00"),
        stock_level=12,
    )
    address = "amina@example.test"
    code = email_code(visitor, address)

    items = [{"product": str(puffs.pk), "quantity": 2, "missing_item_choice": "swap"}]
    response = sign_in(visitor, code, email=address, basket={"items": items})
    assert response.status_code == 200, response.content

    saved = visitor.get(ACCOUNT_BASKET)
    assert saved.status_code == 200, saved.content
    basket = saved.json()
    assert Decimal(basket["subtotal"]) == Decimal("1400.00")
    assert basket["items"][0]["product"] == str(puffs.pk)
    assert basket["items"][0]["quantity"] == 2


def test_the_account_basket_is_read_back_signing_in_on_another_device() -> None:
    puffs = Product.objects.create(
        name="Cheese puffs",
        category=Category.objects.create(name="Snacks"),
        size="Big",
        price=Decimal("700.00"),
        stock_level=12,
    )
    address = "amina@example.test"
    first_device = APIClient()
    code = email_code(first_device, address)
    items = [{"product": str(puffs.pk), "quantity": 1, "missing_item_choice": "refund"}]
    response = sign_in(first_device, code, email=address, basket={"items": items})
    assert response.status_code == 200, response.content

    second_device = APIClient()
    signed_in_customer(second_device, address)

    basket = second_device.get(ACCOUNT_BASKET).json()
    assert basket["items"][0]["product"] == str(puffs.pk)


def test_no_basket_saved_at_sign_in_leaves_the_account_basket_empty(visitor: APIClient) -> None:
    signed_in_customer(visitor, "amina@example.test")

    basket = visitor.get(ACCOUNT_BASKET)

    assert basket.status_code == 200, basket.content
    assert basket.json()["items"] == []


def test_the_account_basket_is_refused_signed_out(visitor: APIClient) -> None:
    response = visitor.get(ACCOUNT_BASKET)

    assert response.status_code in {401, 403}, response.content
