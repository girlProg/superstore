"""Acceptance tests for ticket FR-05, checkout and payment, in board/features.yaml.

The basket is kept on the phone (FR-04); the server holds no basket, so checkout takes the
items directly, the same shape test_fr04_basket.py sends to /api/v1/basket/.

Delivery slots
--------------
- GET /api/v1/delivery-slots/ answers 200 with
  {"slots": [{"date": "YYYY-MM-DD", "start": "HH:MM", "end": "HH:MM"}, ...]}
  One-hour slots, each starting on the hour, that start no earlier than the next full hour,
  fall inside the store's opening hours (apps.store.models.StoreSettings.opening_hours) for
  today or tomorrow, and are sorted earliest first. Empty when the store has not set its
  opening hours.

Checkout
--------
- POST /api/v1/checkout/ with
  {"items": [{"product", "quantity", "missing_item_choice"}, ...],
   "phone": <str, required>,
   "email": <str, required only when "fulfilment" is "confirm_first">,
   "address": {"street_address": str, "area": str, "landmark": str (blank allowed)},
   "delivery_slot": {"date": "YYYY-MM-DD", "start": "HH:MM"},
   "fulfilment": "pay_now" | "confirm_first",
   "payment_method": "paystack" | "bank_transfer"}
  answers 201 with
  {"id": <uuid, the private link: GET /api/v1/orders/<id>/>,
   "reference": <short code customers and staff can read out>,
   "status": "awaiting_payment" | "awaiting_confirmation",
   "subtotal": <decimal, from the shelf, never from the phone>,
   "confirmed_total": null,
   "payment": null  # fulfilment is "confirm_first": nothing to pay yet
     | {"method": "paystack", "authorization_url": str, "reference": str}
     | {"method": "bank_transfer", "bank": str, "account_name": str,
        "account_number": str, "reference": str}}
  "fulfilment" "pay_now" answers status "awaiting_payment" and a "payment" the customer pays
  now. "confirm_first" answers status "awaiting_confirmation" and a null "payment"; staff
  confirm what is available (below), and only then is anything charged.

  400 refuses: an empty "items" list; an item whose product, quantity or missing_item_choice
  is invalid, as test_fr04_basket.py describes; a missing "phone"; a missing or badly formed
  "email" when "fulfilment" is "confirm_first" (an "email" given for "pay_now" is still
  checked when given); a missing "street_address" or "area"; a "delivery_slot" that is not
  currently offered by GET /api/v1/delivery-slots/; "payment_method": "bank_transfer" when
  the store has not set its bank transfer details (below).

  The subtotal is always worked out from Product.price on the shelf at the moment of
  checkout. Once placed, an order's items keep the prices and names they were given at
  checkout; a later change to a product's price or name never changes a placed order.

Bank transfer details
----------------------
- Added to the store settings (test_fr10_store_settings.py's PATCH /api/v1/store/, staff
  only): {"bank_transfer": {"bank": str, "account_name": str, "account_number": str}}. All
  three blank until staff set them, in which case "payment_method": "bank_transfer" is
  refused at checkout, as above.

The private order page
-----------------------
- GET /api/v1/orders/<id>/ answers 200 with
  {"id", "reference", "status": "awaiting_confirmation" | "awaiting_payment" | "paid",
   "subtotal", "confirmed_total",
   "items": [{"product", "name", "size", "price", "quantity", "missing_item_choice",
              "available": bool | null}],
   "phone", "email", "address", "delivery_slot", "payment"}
  the same "payment" shape checkout answers (or null). 404 for an id no order has.

Staff: item-by-item confirmation (orders with "fulfilment": "confirm_first" only)
-----------------------------------------------------------------------------------
- PATCH /api/v1/staff/orders/<id>/, staff only (403 for anyone else), with
  {"items": [{"product": <id>, "available": bool}, ...]}
  marks the availability of the items named (others are untouched) and answers 200 with the
  order, in the shape GET /api/v1/orders/<id>/ answers.
- POST /api/v1/staff/orders/<id>/confirm/, staff only, once every item carries an
  "available", works out "confirmed_total" (the sum of price x quantity over the items
  marked available), moves the order to "awaiting_payment", sets up its "payment" the same
  way checkout does for "pay_now" (below), and emails the address on the order the confirmed
  total and the order's private link. 400 when an item still has no "available", or the
  order is not "awaiting_confirmation".

Staff: bank transfer received
------------------------------
- POST /api/v1/staff/orders/<id>/mark-transfer-received/, staff only, moves an order whose
  "payment"."method" is "bank_transfer" and whose status is "awaiting_payment" to "paid".
  400 otherwise (already paid, or paying by Paystack).

Paystack
--------
Called through its REST API, no SDK, against settings.PAYSTACK_BASE_URL (so tests run
against a server of their own instead of the real Paystack) with
"Authorization: Bearer <settings.PAYSTACK_SECRET_KEY>":

- To set up a Paystack payment (at checkout for "pay_now", or at staff confirmation for
  "confirm_first"): POST {PAYSTACK_BASE_URL}/transaction/initialize with
  {"email": <the order's email, or a store address when none was given>,
   "amount": <the amount in kobo, a whole number>, "reference": <the order's id, as text>}.
  The answer's data.authorization_url and data.reference become the order's "payment".
- Paystack's webhook: POST /api/v1/payments/paystack/webhook/, open to Paystack, with the
  body Paystack sends and a header "X-Paystack-Signature" holding the hex HMAC-SHA512 of
  the exact request body under settings.PAYSTACK_SECRET_KEY, the same way Paystack signs
  its webhooks. A missing or wrong signature answers 400 and changes no order, whatever the
  body says. Only once the signature checks out does the backend itself call
  GET {PAYSTACK_BASE_URL}/transaction/verify/<reference> and pay the order's reference only
  when that answers a successful transaction for the full amount; a webhook whose own body
  claims success is never enough by itself, and a verify call that comes back unsuccessful
  (or for a reference no order has) changes no order.

These tests are skipped until the build adds the checkout address.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import re
import threading
from decimal import Decimal
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import TYPE_CHECKING, Any, ClassVar

import pytest
from django.apps import apps
from django.core import mail
from django.test import Client as DjangoClient
from django.urls import Resolver404, resolve
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.catalog.models import Category, Product

if TYPE_CHECKING:
    from collections.abc import Iterator

    from pytest_django import Settings

CHECKOUT = "/api/v1/checkout/"
SLOTS = "/api/v1/delivery-slots/"
STORE = "/api/v1/store/"
WEBHOOK = "/api/v1/payments/paystack/webhook/"


def is_routed(address: str) -> bool:
    try:
        resolve(address)
    except Resolver404:
        return False
    return True


pytestmark = [
    pytest.mark.django_db,
    pytest.mark.skipif(not is_routed(CHECKOUT), reason="FR-05, checkout, is not built yet"),
]


# ---- shop setup shared by every test ----


@pytest.fixture
def visitor() -> APIClient:
    return APIClient()


@pytest.fixture
def staff() -> APIClient:
    client = APIClient()
    client.force_login(
        User.objects.create_superuser(
            "checkout.manager@example.test", "Generated Manager", "a-generated-passphrase-91"
        )
    )
    return client


@pytest.fixture
def snacks() -> Category:
    return Category.objects.create(name="Snacks")


def add(category: Category, name: str, **changed: object) -> Product:
    values = {"size": "Big", "price": Decimal("700.00"), "stock_level": 12} | changed
    return Product.objects.create(name=name, category=category, **values)


def item(product: Product, quantity: int = 1, choice: str = "swap") -> dict[str, object]:
    return {"product": str(product.pk), "quantity": quantity, "missing_item_choice": choice}


ADDRESS = {"street_address": "21 Ramsgreave Road", "area": "Wilpshire", "landmark": "Pest Medic"}


@pytest.fixture
def open_store(visitor: APIClient, staff: APIClient) -> dict[str, dict[str, str]]:
    """Open every day, 08:00-20:00, so a delivery slot is always available in the tests."""
    hours = {"opens": "08:00", "closes": "20:00"}
    week = {day: hours for day in _DAYS}
    response = staff.patch(STORE, {"opening_hours": week}, format="json")
    assert response.status_code == 200, response.content
    return week


_DAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")


BANK_DETAILS = {
    "bank": "Generated Bank",
    "account_name": "Cost Cutters Supermarket",
    "account_number": "0123456789",
}


@pytest.fixture
def bank_details(staff: APIClient) -> dict[str, str]:
    response = staff.patch(STORE, {"bank_transfer": BANK_DETAILS}, format="json")
    assert response.status_code == 200, response.content
    return BANK_DETAILS


def _ensure_bank_details() -> dict[str, str]:
    """Set the store's bank transfer details, the way the bank_details fixture does.

    "bank_transfer" is checkout()'s default payment method, and the ticket refuses it
    until the store has these set, so checkout() calls this itself unless a test asks
    it not to (ensure_bank_details=False), rather than every test needing the staff and
    bank_details fixtures just to place an unrelated order.
    """
    user, _ = User.objects.get_or_create(
        email="bank.details.setup@example.test",
        defaults={"full_name": "Generated Manager", "is_superuser": True},
    )
    client = APIClient()
    client.force_login(user)
    response = client.patch(STORE, {"bank_transfer": BANK_DETAILS}, format="json")
    assert response.status_code == 200, response.content
    return BANK_DETAILS


def a_slot(client: APIClient) -> dict[str, str]:
    response = client.get(SLOTS)
    assert response.status_code == 200, response.content
    slots = response.json()["slots"]
    assert slots, "no delivery slot is offered; is the store open?"
    return {"date": slots[0]["date"], "start": slots[0]["start"]}


def checkout(client: APIClient, items: list[dict[str, object]], **changed: object) -> Any:  # noqa: ANN401
    """Place an order. Needs the open_store fixture applied first, for a slot to offer."""
    ensure_bank_details = changed.pop("ensure_bank_details", True)
    body = {
        "items": items,
        "phone": "+2348012345678",
        "address": ADDRESS,
        "delivery_slot": a_slot(client),
        "fulfilment": "pay_now",
        "payment_method": "bank_transfer",
    } | changed
    if ensure_bank_details and body["payment_method"] == "bank_transfer":
        _ensure_bank_details()
    return client.post(CHECKOUT, body, format="json")


def place(client: APIClient, items: list[dict[str, object]], **changed: object) -> dict:
    response = checkout(client, items, **changed)
    assert response.status_code == 201, response.content
    return response.json()


def order(client: APIClient, order_id: str) -> dict:
    response = client.get(f"/api/v1/orders/{order_id}/")
    assert response.status_code == 200, response.content
    return response.json()


# ---- a mocked Paystack, a tiny HTTP server of our own ----


class _Paystack(BaseHTTPRequestHandler):
    received: ClassVar[list[tuple[str, dict[str, Any]]]] = []
    verify_answers: ClassVar[dict[str, dict[str, Any]]] = {}

    def do_POST(self) -> None:  # noqa: N802
        self._answer()

    def do_GET(self) -> None:  # noqa: N802
        self._answer()

    def _answer(self) -> None:
        length = int(self.headers.get("Content-Length", 0))
        sent = json.loads(self.rfile.read(length)) if length else {}
        type(self).received.append((self.path, sent))
        if self.path == "/transaction/initialize":
            body = {
                "status": True,
                "data": {
                    "authorization_url": "https://checkout.paystack.test/generated",
                    "access_code": "generated-access-code",
                    "reference": sent.get("reference"),
                },
            }
        elif self.path.startswith("/transaction/verify/"):
            reference = self.path.removeprefix("/transaction/verify/")
            body = type(self).verify_answers.get(
                reference, {"status": True, "data": {"status": "failed", "amount": 0}}
            )
        else:  # pragma: no cover - the tests ask for nothing else
            body = {"status": False, "message": "not found"}
        payload = json.dumps(body).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, *args: object) -> None:
        pass


@pytest.fixture
def paystack(settings: Settings) -> Iterator[type[_Paystack]]:
    _Paystack.received = []
    _Paystack.verify_answers = {}
    server = ThreadingHTTPServer(("127.0.0.1", 0), _Paystack)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    settings.PAYSTACK_BASE_URL = f"http://127.0.0.1:{server.server_port}"
    settings.PAYSTACK_SECRET_KEY = "generated-paystack-secret-for-tests"
    try:
        yield _Paystack
    finally:
        server.shutdown()
        thread.join()


def signed(secret: str, body: bytes) -> str:
    return hmac.new(secret.encode(), body, hashlib.sha512).hexdigest()


def send_webhook(reference: str, amount: int, *, secret: str, signature: str | None) -> Any:  # noqa: ANN401
    body = json.dumps(
        {"event": "charge.success", "data": {"reference": reference, "amount": amount}}
    ).encode()
    actual_signature = signed(secret, body) if signature == "<matching>" else signature
    headers = {} if actual_signature is None else {"HTTP_X_PAYSTACK_SIGNATURE": actual_signature}
    return DjangoClient().post(WEBHOOK, body, content_type="application/json", **headers)


def row_counts() -> dict[str, int]:
    return {model._meta.label: model._default_manager.count() for model in apps.get_models()}


# ---- delivery slots ----


def test_slots_are_one_hour_long_and_fall_inside_the_opening_hours(
    visitor: APIClient, open_store: dict[str, dict[str, str]]
) -> None:
    response = visitor.get(SLOTS)
    assert response.status_code == 200, response.content
    slots = response.json()["slots"]
    assert slots

    dates = {slot["date"] for slot in slots}
    assert len(dates) <= 2, "only today and tomorrow are offered"
    for slot in slots:
        start = slot["start"]
        end = slot["end"]
        assert re.fullmatch(r"\d{2}:00", start), start
        hour = (int(start[:2]) + 1) % 24
        assert end == f"{hour:02d}:00"
        day_hours = open_store[_weekday_of(slot["date"])]
        assert day_hours["opens"] <= start
        assert end <= day_hours["closes"]


def test_no_slots_are_offered_before_the_store_sets_its_hours(visitor: APIClient) -> None:
    response = visitor.get(SLOTS)
    assert response.status_code == 200, response.content
    assert response.json()["slots"] == []


def _weekday_of(date: str) -> str:
    from datetime import date as date_type

    return _DAYS[date_type.fromisoformat(date).weekday()]


# ---- pay now versus confirm first ----


def test_pay_now_is_awaiting_payment_with_nothing_left_to_confirm(
    visitor: APIClient, snacks: Category, open_store: dict[str, dict[str, str]]
) -> None:
    puffs = add(snacks, "Cheese puffs", price=Decimal("700.00"))

    placed = place(visitor, [item(puffs, 2)], fulfilment="pay_now")

    assert placed["status"] == "awaiting_payment"
    assert placed["confirmed_total"] is None
    assert Decimal(placed["subtotal"]) == Decimal("1400.00")
    assert placed["payment"] is not None


def test_confirm_first_waits_for_staff_before_anything_is_payable(
    visitor: APIClient, snacks: Category, open_store: dict[str, dict[str, str]]
) -> None:
    puffs = add(snacks, "Cheese puffs", price=Decimal("700.00"))

    placed = place(
        visitor,
        [item(puffs, 2)],
        fulfilment="confirm_first",
        email="shopper@example.test",
    )

    assert placed["status"] == "awaiting_confirmation"
    assert placed["confirmed_total"] is None
    assert placed["payment"] is None


def test_email_is_required_for_confirm_first_but_not_for_pay_now(
    visitor: APIClient, snacks: Category, open_store: dict[str, dict[str, str]]
) -> None:
    puffs = add(snacks, "Cheese puffs")

    missing_email = checkout(
        visitor, [item(puffs)], fulfilment="confirm_first", email=""
    )
    assert missing_email.status_code == 400, missing_email.content

    bad_email = checkout(
        visitor,
        [item(puffs)],
        fulfilment="confirm_first",
        email="not-an-email",
    )
    assert bad_email.status_code == 400, bad_email.content

    without_email = checkout(visitor, [item(puffs)], fulfilment="pay_now")
    assert without_email.status_code == 201, without_email.content


def test_phone_is_always_required(
    visitor: APIClient, snacks: Category, open_store: dict[str, dict[str, str]]
) -> None:
    puffs = add(snacks, "Cheese puffs")

    response = checkout(visitor, [item(puffs)], phone="")

    assert response.status_code == 400, response.content


# ---- server-side amounts ----


def test_the_subtotal_is_worked_out_from_the_shelf_not_the_phone(
    visitor: APIClient, snacks: Category, open_store: dict[str, dict[str, str]]
) -> None:
    puffs = add(snacks, "Cheese puffs", price=Decimal("150.50"))
    chin_chin = add(snacks, "Chin chin", price=Decimal("200.00"))

    placed = place(
        visitor,
        [
            {**item(puffs, 2), "price": "1.00"},
            {**item(chin_chin, 1), "price": "1.00"},
        ],
        subtotal="2.00",
    )

    assert Decimal(placed["subtotal"]) == Decimal("501.00")


def test_a_placed_order_keeps_its_prices_when_the_shelf_changes(
    visitor: APIClient, snacks: Category, open_store: dict[str, dict[str, str]]
) -> None:
    puffs = add(snacks, "Cheese puffs", price=Decimal("700.00"))
    placed = place(visitor, [item(puffs, 2)])

    puffs.price = Decimal("1.00")
    puffs.name = "Renamed"
    puffs.save()

    reread = order(visitor, placed["id"])
    assert Decimal(reread["subtotal"]) == Decimal("1400.00")
    assert reread["items"][0]["name"] == "Cheese puffs"
    assert Decimal(reread["items"][0]["price"]) == Decimal("700.00")


def test_an_order_is_refused_without_at_least_one_item(
    visitor: APIClient, open_store: dict[str, dict[str, str]]
) -> None:
    response = checkout(visitor, [])

    assert response.status_code == 400, response.content


# ---- the address and the delivery slot ----


def test_the_address_needs_a_street_and_an_area_but_the_landmark_may_be_blank(
    visitor: APIClient, snacks: Category, open_store: dict[str, dict[str, str]]
) -> None:
    puffs = add(snacks, "Cheese puffs")

    no_street = checkout(
        visitor, [item(puffs)], address={**ADDRESS, "street_address": ""}
    )
    assert no_street.status_code == 400, no_street.content

    no_area = checkout(visitor, [item(puffs)], address={**ADDRESS, "area": ""})
    assert no_area.status_code == 400, no_area.content

    no_landmark = checkout(
        visitor, [item(puffs)], address={**ADDRESS, "landmark": ""}
    )
    assert no_landmark.status_code == 201, no_landmark.content


def test_a_delivery_slot_not_currently_offered_is_refused(
    visitor: APIClient, snacks: Category, open_store: dict[str, dict[str, str]]
) -> None:
    puffs = add(snacks, "Cheese puffs")

    outside_hours = checkout(
        visitor, [item(puffs)], delivery_slot={"date": a_slot(visitor)["date"], "start": "23:00"}
    )
    assert outside_hours.status_code == 400, outside_hours.content

    too_far_ahead = checkout(
        visitor,
        [item(puffs)],
        delivery_slot={"date": "2099-01-01", "start": "10:00"},
    )
    assert too_far_ahead.status_code == 400, too_far_ahead.content


# ---- staff: item-by-item confirmation and the confirmed total ----


def test_staff_confirm_items_and_the_confirmed_total_sums_only_what_is_available(
    visitor: APIClient,
    staff: APIClient,
    snacks: Category,
    open_store: dict[str, dict[str, str]],
    bank_details: dict[str, str],
) -> None:
    puffs = add(snacks, "Cheese puffs", price=Decimal("150.50"))
    chin_chin = add(snacks, "Chin chin", price=Decimal("200.00"))
    placed = place(
        visitor,
        [item(puffs, 2), item(chin_chin, 1)],
        fulfilment="confirm_first",
        email="shopper@example.test",
        payment_method="bank_transfer",
    )
    order_id = placed["id"]

    marked = staff.patch(
        f"/api/v1/staff/orders/{order_id}/",
        {"items": [{"product": str(puffs.pk), "available": True}]},
        format="json",
    )
    assert marked.status_code == 200, marked.content
    midway = order(visitor, order_id)
    assert midway["status"] == "awaiting_confirmation"
    assert midway["confirmed_total"] is None

    still_missing = staff.post(f"/api/v1/staff/orders/{order_id}/confirm/")
    assert still_missing.status_code == 400, still_missing.content

    staff.patch(
        f"/api/v1/staff/orders/{order_id}/",
        {"items": [{"product": str(chin_chin.pk), "available": False}]},
        format="json",
    )
    confirmed = staff.post(f"/api/v1/staff/orders/{order_id}/confirm/")
    assert confirmed.status_code == 200, confirmed.content

    reread = order(visitor, order_id)
    assert reread["status"] == "awaiting_payment"
    assert Decimal(reread["confirmed_total"]) == Decimal("301.00")
    by_product = {line["product"]: line for line in reread["items"]}
    assert by_product[str(puffs.pk)]["available"] is True
    assert by_product[str(chin_chin.pk)]["available"] is False


def test_the_customer_is_emailed_the_confirmed_total_and_the_order_link(
    visitor: APIClient,
    staff: APIClient,
    snacks: Category,
    open_store: dict[str, dict[str, str]],
    bank_details: dict[str, str],
) -> None:
    puffs = add(snacks, "Cheese puffs", price=Decimal("700.00"))
    placed = place(
        visitor,
        [item(puffs, 1)],
        fulfilment="confirm_first",
        email="shopper@example.test",
        payment_method="bank_transfer",
    )
    order_id = placed["id"]
    staff.patch(
        f"/api/v1/staff/orders/{order_id}/",
        {"items": [{"product": str(puffs.pk), "available": True}]},
        format="json",
    )

    sent_before = len(mail.outbox)
    staff.post(f"/api/v1/staff/orders/{order_id}/confirm/")

    assert len(mail.outbox) == sent_before + 1
    message = mail.outbox[-1]
    assert message.to == ["shopper@example.test"]
    assert order_id in message.body
    assert "700" in message.body


def test_only_staff_may_confirm_or_mark_items(
    visitor: APIClient, snacks: Category, open_store: dict[str, dict[str, str]]
) -> None:
    puffs = add(snacks, "Cheese puffs")
    placed = place(
        visitor,
        [item(puffs)],
        fulfilment="confirm_first",
        email="shopper@example.test",
    )

    marked = visitor.patch(
        f"/api/v1/staff/orders/{placed['id']}/",
        {"items": [{"product": str(puffs.pk), "available": True}]},
        format="json",
    )
    assert marked.status_code in (401, 403), marked.content

    confirmed = visitor.post(f"/api/v1/staff/orders/{placed['id']}/confirm/")
    assert confirmed.status_code in (401, 403), confirmed.content


# ---- bank transfer ----


def test_bank_transfer_details_come_from_the_store_settings(
    visitor: APIClient, snacks: Category, open_store: dict[str, dict[str, str]], bank_details: dict[str, str]
) -> None:
    puffs = add(snacks, "Cheese puffs")

    placed = place(visitor, [item(puffs)], payment_method="bank_transfer")

    assert placed["payment"] == {"method": "bank_transfer", "reference": placed["reference"], **bank_details}


def test_bank_transfer_is_refused_until_the_store_sets_its_details(
    visitor: APIClient, snacks: Category, open_store: dict[str, dict[str, str]]
) -> None:
    puffs = add(snacks, "Cheese puffs")

    response = checkout(
        visitor, [item(puffs)], payment_method="bank_transfer", ensure_bank_details=False
    )

    assert response.status_code == 400, response.content


def test_staff_mark_a_bank_transfer_received(
    visitor: APIClient,
    staff: APIClient,
    snacks: Category,
    open_store: dict[str, dict[str, str]],
    bank_details: dict[str, str],
) -> None:
    puffs = add(snacks, "Cheese puffs")
    placed = place(visitor, [item(puffs)], payment_method="bank_transfer")
    order_id = placed["id"]

    as_visitor = visitor.post(f"/api/v1/staff/orders/{order_id}/mark-transfer-received/")
    assert as_visitor.status_code in (401, 403), as_visitor.content

    marked = staff.post(f"/api/v1/staff/orders/{order_id}/mark-transfer-received/")
    assert marked.status_code == 200, marked.content

    assert order(visitor, order_id)["status"] == "paid"

    repeated = staff.post(f"/api/v1/staff/orders/{order_id}/mark-transfer-received/")
    assert repeated.status_code == 400, repeated.content


# ---- Paystack: initialising a payment ----


def test_checkout_initialises_a_paystack_payment_for_the_subtotal_in_kobo(
    visitor: APIClient,
    snacks: Category,
    open_store: dict[str, dict[str, str]],
    paystack: type[_Paystack],
) -> None:
    puffs = add(snacks, "Cheese puffs", price=Decimal("150.50"))

    placed = place(
        visitor,
        [item(puffs, 2)],
        payment_method="paystack",
        email="shopper@example.test",
    )

    calls = [call for call in paystack.received if call[0] == "/transaction/initialize"]
    assert len(calls) == 1, paystack.received
    sent = calls[0][1]
    assert sent["reference"] == placed["id"]
    assert sent["amount"] == 30100  # 150.50 x 2, in kobo
    assert sent["email"] == "shopper@example.test"
    assert placed["payment"] == {
        "method": "paystack",
        "authorization_url": "https://checkout.paystack.test/generated",
        "reference": placed["id"],
    }


# ---- Paystack: the webhook ----


def test_a_webhook_with_a_good_signature_and_a_verified_payment_pays_the_order(
    visitor: APIClient,
    snacks: Category,
    open_store: dict[str, dict[str, str]],
    paystack: type[_Paystack],
) -> None:
    puffs = add(snacks, "Cheese puffs", price=Decimal("150.50"))
    placed = place(
        visitor,
        [item(puffs, 2)],
        payment_method="paystack",
        email="shopper@example.test",
    )
    paystack.verify_answers[placed["id"]] = {
        "status": True,
        "data": {"status": "success", "amount": 30100},
    }

    response = send_webhook(
        placed["id"], 30100, secret="generated-paystack-secret-for-tests", signature="<matching>"
    )

    assert response.status_code == 200, response.content
    assert order(visitor, placed["id"])["status"] == "paid"


def test_a_webhook_with_a_bad_signature_pays_nothing(
    visitor: APIClient,
    snacks: Category,
    open_store: dict[str, dict[str, str]],
    paystack: type[_Paystack],
) -> None:
    puffs = add(snacks, "Cheese puffs", price=Decimal("150.50"))
    placed = place(
        visitor,
        [item(puffs, 2)],
        payment_method="paystack",
        email="shopper@example.test",
    )
    paystack.verify_answers[placed["id"]] = {
        "status": True,
        "data": {"status": "success", "amount": 30100},
    }
    before = row_counts()

    response = send_webhook(placed["id"], 30100, secret="generated-paystack-secret-for-tests", signature="wrong")
    missing_signature = send_webhook(placed["id"], 30100, secret="generated-paystack-secret-for-tests", signature=None)

    assert response.status_code == 400, response.content
    assert missing_signature.status_code == 400, missing_signature.content
    assert order(visitor, placed["id"])["status"] == "awaiting_payment"
    assert row_counts() == before


def test_an_unverified_webhook_pays_nothing(
    visitor: APIClient,
    snacks: Category,
    open_store: dict[str, dict[str, str]],
    paystack: type[_Paystack],
) -> None:
    puffs = add(snacks, "Cheese puffs", price=Decimal("150.50"))
    placed = place(
        visitor,
        [item(puffs, 2)],
        payment_method="paystack",
        email="shopper@example.test",
    )
    # No verify_answers entry: the mock answers "failed" for any reference, as Paystack
    # would for a payment that never went through, however the webhook's own body reads.
    response = send_webhook(
        placed["id"], 30100, secret="generated-paystack-secret-for-tests", signature="<matching>"
    )

    assert order(visitor, placed["id"])["status"] == "awaiting_payment"
    assert response.status_code in (200, 400), response.content


# ---- the private order page ----


def test_an_unknown_order_id_answers_404(visitor: APIClient) -> None:
    response = visitor.get("/api/v1/orders/01937b1e-0000-7000-8000-000000000000/")

    assert response.status_code == 404, response.content


def test_the_order_page_carries_what_was_given_at_checkout(
    visitor: APIClient, snacks: Category, open_store: dict[str, dict[str, str]]
) -> None:
    puffs = add(snacks, "Cheese puffs", price=Decimal("700.00"))
    placed = place(
        visitor,
        [item(puffs, 1, "ask")],
        phone="+2348012345678",
        email="shopper@example.test",
        fulfilment="confirm_first",
    )

    reread = order(visitor, placed["id"])

    assert reread["reference"] == placed["reference"]
    assert reread["phone"] == "+2348012345678"
    assert reread["email"] == "shopper@example.test"
    assert reread["address"]["street_address"] == ADDRESS["street_address"]
    line = reread["items"][0]
    assert (line["name"], line["quantity"], line["missing_item_choice"]) == (
        "Cheese puffs",
        1,
        "ask",
    )
    assert line["available"] is None


def test_each_order_gets_its_own_short_reference(
    visitor: APIClient, snacks: Category, open_store: dict[str, dict[str, str]]
) -> None:
    puffs = add(snacks, "Cheese puffs")

    first = place(visitor, [item(puffs)])
    second = place(visitor, [item(puffs)])

    for placed in (first, second):
        assert re.fullmatch(r"[A-Z0-9]{4,8}", placed["reference"]), placed["reference"]
    assert first["reference"] != second["reference"]
    assert first["id"] != second["id"]
