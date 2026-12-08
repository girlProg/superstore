import pytest
from django.db import IntegrityError, transaction

from apps.customers.models import Customer

pytestmark = pytest.mark.django_db


def test_a_customer_needs_an_email_or_a_phone() -> None:
    with pytest.raises(IntegrityError), transaction.atomic():
        Customer.objects.create()


def test_a_customer_with_only_a_phone_is_allowed() -> None:
    customer = Customer.objects.create(phone="+2348012345678")

    assert customer.phone == "+2348012345678"


def test_two_customers_without_an_email_do_not_collide() -> None:
    Customer.objects.create(phone="+2348012345678")
    Customer.objects.create(phone="+2348099999999")

    assert Customer.objects.count() == 2
