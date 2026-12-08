"""Unit tests for addresses, the account basket and sign-out, alongside
tests/acceptance/test_fr03_accounts.py.
"""

import pytest
from rest_framework.test import APIClient

from apps.accounts.models import AccountBasket, User
from apps.catalog.tests.factories import ProductFactory

pytestmark = pytest.mark.django_db

SESSION = "/api/v1/session/"


@pytest.fixture
def customer() -> User:
    return User.objects.get_or_create_customer(email="amina@example.test")


@pytest.fixture
def client(customer: User) -> APIClient:
    api = APIClient()
    api.force_login(customer)
    return api


def test_signing_out_ends_the_session(client: APIClient) -> None:
    response = client.post("/api/v1/auth/sign-out/")

    assert response.status_code == 204, response.content
    assert client.get(SESSION).json()["is_signed_in"] is False


def test_an_empty_account_basket_has_no_items(client: APIClient) -> None:
    response = client.get("/api/v1/basket/account/")

    assert response.status_code == 200, response.content
    assert response.json() == {"items": [], "subtotal": "0.00"}


def test_the_account_basket_prices_from_the_shelf(client: APIClient, customer: User) -> None:
    puffs = ProductFactory.create(price="700.00")
    AccountBasket.objects.create(
        customer=customer,
        items=[{"product": str(puffs.pk), "quantity": 2, "missing_item_choice": "swap"}],
    )

    response = client.get("/api/v1/basket/account/")

    assert response.status_code == 200, response.content
    body = response.json()
    assert body["subtotal"] == "1400.00"
    assert body["items"][0]["product"] == str(puffs.pk)
