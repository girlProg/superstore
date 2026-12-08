import pytest
from django.db import IntegrityError, transaction

from apps.accounts.models import AccountBasket, Address, User

pytestmark = pytest.mark.django_db


def test_a_customer_may_have_only_a_phone() -> None:
    customer = User.objects.get_or_create_customer(phone="+2348012345678")

    assert customer.email is None
    assert customer.phone == "+2348012345678"


def test_two_customers_may_each_leave_email_unset() -> None:
    User.objects.get_or_create_customer(phone="+2348012345678")
    User.objects.get_or_create_customer(phone="+2348099999999")


def test_a_user_needs_an_email_or_a_phone() -> None:
    with pytest.raises(IntegrityError), transaction.atomic():
        User.objects.create(full_name="Nobody")


def test_addresses_are_oldest_first() -> None:
    customer = User.objects.get_or_create_customer(email="amina@example.test")
    first = Address.objects.create(
        customer=customer, street_address="21 Ramsgreave Road", area="Wuse"
    )
    second = Address.objects.create(
        customer=customer, street_address="4 Example Close", area="Garki"
    )

    assert list(customer.addresses.all()) == [first, second]


def test_an_address_is_shown_by_its_street_and_area() -> None:
    customer = User.objects.get_or_create_customer(email="amina@example.test")
    address = Address.objects.create(
        customer=customer, street_address="21 Ramsgreave Road", area="Wuse"
    )

    assert str(address) == "21 Ramsgreave Road, Wuse"


def test_a_basket_is_shown_by_its_customer() -> None:
    customer = User.objects.get_or_create_customer(email="amina@example.test")
    basket = AccountBasket.objects.create(customer=customer, items=[])

    assert str(basket) == f"basket for {customer}"
