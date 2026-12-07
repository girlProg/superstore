"""FR-09: staff sign in with the admin's sign-in; others are sent to it."""

import pytest
from django.urls import reverse
from rest_framework.test import APIClient

from apps.accounts.tests.factories import SuperuserFactory, UserFactory

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize(
    ("factory", "is_staff"),
    [(None, False), (UserFactory, False), (SuperuserFactory, True)],
    ids=["visitor", "customer", "staff"],
)
def test_only_staff_are_told_they_are_staff(
    factory: type[UserFactory] | None, *, is_staff: bool
) -> None:
    client = APIClient()
    if factory:
        client.force_login(factory.create())

    assert client.get("/api/v1/session/").json()["is_staff"] is is_staff


def test_signing_in_leads_back_to_the_dashboard() -> None:
    response = APIClient().get("/api/v1/sign-in/")

    assert response.status_code == 302
    assert response["Location"] == f"{reverse('admin:login')}?next=/dashboard"
