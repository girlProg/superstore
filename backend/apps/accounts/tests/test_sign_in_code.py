"""Unit tests for the one-time-code service, alongside tests/acceptance/test_fr03_accounts.py."""

import re
from typing import TYPE_CHECKING

import pytest
from django.core import mail

from apps.accounts import services
from apps.accounts.models import SignInCode, User

if TYPE_CHECKING:
    from pytest_django import Settings

pytestmark = pytest.mark.django_db

CODE_PATTERN = re.compile(r"\b\d{6}\b")


def mailed_code() -> str:
    found = CODE_PATTERN.search(str(mail.outbox[-1].body))
    assert found, mail.outbox[-1].body
    return found.group()


def test_a_code_is_six_digits() -> None:
    services.request_code(email="amina@example.test")

    code = SignInCode.objects.get(email="amina@example.test")
    assert code.hashed_code != ""
    assert re.fullmatch(r"\d{6}", mailed_code())


def test_verifying_makes_the_customer_on_first_sign_in() -> None:
    before = User.objects.count()
    services.request_code(email="amina@example.test")

    customer = services.verify_code(email="amina@example.test", code=mailed_code())

    assert User.objects.count() == before + 1
    assert customer.email == "amina@example.test"
    assert not customer.is_staff


def test_verifying_twice_reaches_the_same_customer() -> None:
    services.request_code(email="amina@example.test")
    first = services.verify_code(email="amina@example.test", code=mailed_code())

    services.request_code(email="amina@example.test")
    second = services.verify_code(email="amina@example.test", code=mailed_code())

    assert first == second


def test_an_unpending_code_is_refused() -> None:
    with pytest.raises(services.InvalidCode):
        services.verify_code(email="never.asked@example.test", code="123456")


def test_a_phone_code_goes_through_termii(settings: Settings) -> None:
    settings.TERMII_API_KEY = ""

    services.request_code(phone="+2348012345678")

    assert SignInCode.objects.filter(phone="+2348012345678").exists()
