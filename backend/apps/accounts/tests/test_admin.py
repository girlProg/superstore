import pytest
from django.conf import settings
from django.test import Client
from django.urls import reverse

from apps.accounts.models import User
from apps.accounts.tests.factories import UserFactory

pytestmark = pytest.mark.django_db


@pytest.fixture
def superuser_client(client: Client) -> Client:
    client.force_login(UserFactory.create(is_superuser=True))
    return client


def test_the_admin_is_at_the_address_in_the_setting() -> None:
    assert reverse("admin:index") == f"/{settings.ADMIN_PATH}"


def test_the_admin_is_not_at_djangos_default_address(superuser_client: Client) -> None:
    assert superuser_client.get("/admin/").status_code == 404


def test_a_visitor_is_sent_to_sign_in(client: Client) -> None:
    response = client.get(reverse("admin:index"))

    assert response.status_code == 302
    assert response["Location"].startswith(reverse("admin:login"))


@pytest.mark.parametrize(
    ("is_active", "is_superuser"),
    [(True, False), (False, True)],
)
def test_anyone_but_an_active_superuser_is_sent_to_sign_in(
    client: Client, *, is_active: bool, is_superuser: bool
) -> None:
    client.force_login(UserFactory.create(is_active=is_active, is_superuser=is_superuser))

    response = client.get(reverse("admin:index"))

    assert response.status_code == 302
    assert response["Location"].startswith(reverse("admin:login"))


def test_a_superuser_can_open_the_admin(superuser_client: Client) -> None:
    assert superuser_client.get(reverse("admin:index")).status_code == 200


def test_a_superuser_can_list_and_open_users(superuser_client: Client) -> None:
    user = UserFactory.create()

    assert superuser_client.get(reverse("admin:accounts_user_changelist")).status_code == 200
    assert (
        superuser_client.get(reverse("admin:accounts_user_change", args=[user.id])).status_code
        == 200
    )


def test_a_superuser_can_add_a_user(superuser_client: Client) -> None:
    response = superuser_client.post(
        reverse("admin:accounts_user_add"),
        {
            "email": "New.Person@example.test",
            "full_name": "New Person",
            "usable_password": "true",
            "password1": "a-generated-passphrase-91",
            "password2": "a-generated-passphrase-91",
        },
    )

    assert response.status_code == 302
    created = User.objects.get(email="new.person@example.test")
    assert created.full_name == "New Person"
    assert created.check_password("a-generated-passphrase-91")
    assert not created.is_superuser
