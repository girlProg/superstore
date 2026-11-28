import re

import pytest
from django.test import Client
from django.urls import reverse

from apps.accounts.tests.factories import UserFactory

pytestmark = pytest.mark.django_db

PAGES = ["api-schema", "api-docs"]


@pytest.mark.parametrize("name", PAGES)
def test_a_visitor_is_refused(client: Client, name: str) -> None:
    assert client.get(reverse(name)).status_code == 403


@pytest.mark.parametrize("name", PAGES)
def test_a_user_who_is_not_staff_is_refused(client: Client, name: str) -> None:
    client.force_login(UserFactory.create())

    assert client.get(reverse(name)).status_code == 403


@pytest.mark.parametrize("name", PAGES)
def test_a_superuser_can_read_it(client: Client, name: str) -> None:
    client.force_login(UserFactory.create(is_superuser=True))

    assert client.get(reverse(name)).status_code == 200


def test_it_is_served_under_the_versioned_api_address() -> None:
    assert reverse("api-schema") == "/api/v1/schema/"
    assert reverse("api-docs") == "/api/v1/docs/"


def test_the_page_loads_nothing_from_another_site(client: Client) -> None:
    client.force_login(UserFactory.create(is_superuser=True))

    page = client.get(reverse("api-docs")).content.decode()

    loaded = re.findall(r'(?:src|href)="([^"]+)"', page)
    assert loaded
    assert all(address.startswith("/") and not address.startswith("//") for address in loaded)
