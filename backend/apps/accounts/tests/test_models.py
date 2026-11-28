import uuid

import pytest
from django.core.exceptions import ValidationError

from apps.accounts.models import User
from apps.accounts.tests.factories import UserFactory

pytestmark = pytest.mark.django_db


def test_a_user_id_is_a_time_ordered_uuid() -> None:
    user = UserFactory.create()

    assert isinstance(user.id, uuid.UUID)
    assert user.id.version == 7


def test_ids_sort_in_the_order_the_records_were_made() -> None:
    first, second, third = (UserFactory.create() for _ in range(3))

    assert sorted([third.id, first.id, second.id]) == [first.id, second.id, third.id]


def test_an_email_is_stored_in_one_spelling() -> None:
    user = User.objects.create_user("  Amina.Bello@Example.TEST ", "Amina Bello")

    assert user.email == "amina.bello@example.test"


def test_sign_in_finds_the_user_however_the_email_is_typed() -> None:
    user = UserFactory.create(email="amina@example.test")

    assert User.objects.get_by_natural_key(" AMINA@example.test") == user


def test_two_users_cannot_share_an_email() -> None:
    UserFactory.create(email="amina@example.test")

    with pytest.raises(ValidationError, match="already exists"):
        User.objects.create_user("Amina@example.test", "Another Amina")


def test_a_full_name_is_required() -> None:
    with pytest.raises(ValidationError, match="full_name"):
        User.objects.create_user("amina@example.test", "")


def test_a_password_is_stored_hashed() -> None:
    user = User.objects.create_user("amina@example.test", "Amina Bello", "a-long-passphrase")

    assert user.password != "a-long-passphrase"
    assert user.check_password("a-long-passphrase")


def test_a_user_made_without_a_password_cannot_sign_in_with_one() -> None:
    user = User.objects.create_user("amina@example.test", "Amina Bello")

    assert not user.has_usable_password()


def test_a_new_user_is_active_and_is_not_a_superuser() -> None:
    user = User.objects.create_user("amina@example.test", "Amina Bello")

    assert user.is_active
    assert not user.is_superuser
    assert not user.is_staff


def test_create_superuser_makes_a_superuser() -> None:
    user = User.objects.create_superuser("amina@example.test", "Amina Bello", "a-long-passphrase")

    assert user.is_superuser
    assert user.is_staff


@pytest.mark.parametrize(
    ("is_active", "is_superuser", "expected"),
    [
        (True, True, True),
        (True, False, False),
        (False, True, False),
        (False, False, False),
    ],
)
def test_only_an_active_superuser_holds_permissions(
    *, is_active: bool, is_superuser: bool, expected: bool
) -> None:
    user = UserFactory.build(is_active=is_active, is_superuser=is_superuser)

    assert user.has_perm("accounts.change_user") is expected
    assert user.has_module_perms("accounts") is expected


def test_a_user_is_shown_by_email() -> None:
    assert str(UserFactory.build(email="amina@example.test")) == "amina@example.test"
