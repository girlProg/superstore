import re
from datetime import timedelta
from typing import Any

import pytest
from django.core import mail
from django.utils import timezone
from rest_framework.test import APIClient

from apps.catalog.tests.factories import ProductFactory
from apps.customers.models import Customer, OneTimeCode
from apps.customers.tests.factories import AddressFactory

pytestmark = pytest.mark.django_db

CODE = "/api/v1/customers/code/"
SIGN_IN = "/api/v1/customers/sign-in/"
SIGN_OUT = "/api/v1/customers/sign-out/"
SESSION = "/api/v1/customers/session/"
ADDRESSES = "/api/v1/customers/addresses/"
BASKET = "/api/v1/customers/basket/"
EMAIL = "shopper@example.com"


def _code_for(email: str) -> str:
    message = next(sent for sent in reversed(mail.outbox) if email in sent.to)
    match = re.search(r"\d{6}", str(message.body))
    assert match is not None
    return match.group()


def _signed_in_client(email: str = EMAIL) -> APIClient:
    client = APIClient(enforce_csrf_checks=True)
    client.post(CODE, {"contact": email}, format="json")
    code = _code_for(email)
    client.post(SIGN_IN, {"contact": email, "code": code}, format="json")
    return client


def test_requesting_a_code_gives_the_same_answer_for_an_unknown_address() -> None:
    known_email = "known@example.com"
    _signed_in_client(known_email)
    # Past the resend cooldown, so this is a fresh request, not one the rate limit refuses.
    OneTimeCode.objects.filter(contact=known_email).update(
        created_at=timezone.now() - timedelta(minutes=5)
    )

    known_response = APIClient().post(CODE, {"contact": known_email}, format="json")
    unknown_response = APIClient().post(CODE, {"contact": "unknown@example.com"}, format="json")

    assert known_response.status_code == unknown_response.status_code == 200
    assert known_response.json() == unknown_response.json()


def test_a_wrong_code_does_not_sign_in() -> None:
    client = APIClient()
    client.post(CODE, {"contact": EMAIL}, format="json")

    response = client.post(SIGN_IN, {"contact": EMAIL, "code": "000000"}, format="json")

    assert response.status_code == 400


def test_the_right_code_signs_in_and_creates_the_customer() -> None:
    client = APIClient()
    client.post(CODE, {"contact": EMAIL}, format="json")
    code = _code_for(EMAIL)

    response = client.post(SIGN_IN, {"contact": EMAIL, "code": code}, format="json")

    assert response.status_code == 200
    assert response.json() == {"signed_in": True, "contact": EMAIL}
    assert Customer.objects.filter(email=EMAIL).exists()


def test_the_session_reports_signed_out_before_signing_in() -> None:
    response = APIClient().get(SESSION)

    assert response.json() == {"signed_in": False, "contact": None}


def test_the_session_reports_signed_in_after_signing_in() -> None:
    client = _signed_in_client()

    response = client.get(SESSION)

    assert response.json() == {"signed_in": True, "contact": EMAIL}


def test_signing_out_needs_the_csrf_token() -> None:
    client = _signed_in_client()

    refused = client.post(SIGN_OUT)

    assert refused.status_code == 403


def test_signing_out_ends_the_session() -> None:
    client = _signed_in_client()
    token = client.get(SESSION).cookies.get("csrftoken")
    headers = {"X-CSRFToken": token.value} if token else {}

    response = client.post(SIGN_OUT, headers=headers)
    after = client.get(SESSION)

    assert response.status_code == 204
    assert after.json()["signed_in"] is False


def test_addresses_need_a_signed_in_customer() -> None:
    response = APIClient().get(ADDRESSES)

    assert response.status_code == 403


def test_a_signed_in_customer_sees_only_their_own_addresses() -> None:
    client = _signed_in_client()
    mine = Customer.objects.get(email=EMAIL)
    AddressFactory.create(customer=mine, street_address="1 Mine Street")
    AddressFactory.create(street_address="2 Someone Else Street")

    response = client.get(ADDRESSES)

    assert response.status_code == 200
    streets = [address["street_address"] for address in response.json()]
    assert streets == ["1 Mine Street"]


def test_a_signed_in_customer_can_save_an_address_with_the_csrf_token() -> None:
    client = _signed_in_client()
    token = client.get(SESSION).cookies.get("csrftoken")
    payload: dict[str, Any] = {
        "street_address": "10 Shop Street",
        "area": "Wuse",
        "landmark": "Opposite the market",
    }

    refused = client.post(ADDRESSES, payload, format="json")
    saved = client.post(
        ADDRESSES, payload, format="json", headers={"X-CSRFToken": token.value if token else ""}
    )

    assert refused.status_code == 403
    assert saved.status_code == 201
    assert saved.json()["area"] == "Wuse"


def test_a_customer_cannot_change_someone_elses_address() -> None:
    client = _signed_in_client()
    token = client.get(SESSION).cookies.get("csrftoken")
    someone_elses = AddressFactory.create(street_address="2 Someone Else Street")

    response = client.patch(
        f"{ADDRESSES}{someone_elses.pk}/",
        {"area": "Garki"},
        format="json",
        headers={"X-CSRFToken": token.value if token else ""},
    )

    assert response.status_code == 404


def test_a_signed_in_customer_can_update_and_delete_their_own_address() -> None:
    client = _signed_in_client()
    mine = Customer.objects.get(email=EMAIL)
    address = AddressFactory.create(customer=mine, street_address="1 Mine Street")
    token = client.get(SESSION).cookies.get("csrftoken")
    headers = {"X-CSRFToken": token.value if token else ""}

    updated = client.patch(
        f"{ADDRESSES}{address.pk}/", {"area": "Garki"}, format="json", headers=headers
    )
    deleted = client.delete(f"{ADDRESSES}{address.pk}/", headers=headers)

    assert updated.status_code == 200
    assert updated.json()["area"] == "Garki"
    assert deleted.status_code == 204


def test_the_customer_basket_round_trips() -> None:
    client = _signed_in_client()
    token = client.get(SESSION).cookies.get("csrftoken")
    puffs = ProductFactory.create()
    payload = {"items": [{"product": str(puffs.pk), "quantity": 2, "missing_item_choice": "swap"}]}

    saved = client.put(
        BASKET, payload, format="json", headers={"X-CSRFToken": token.value if token else ""}
    )
    read_back = client.get(BASKET)

    assert saved.status_code == 200
    assert read_back.json()["items"] == [
        {"product": str(puffs.pk), "quantity": 2, "missing_item_choice": "swap"}
    ]
