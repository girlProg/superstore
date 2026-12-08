import re
from datetime import timedelta

import pytest
from django.contrib.auth.hashers import make_password
from django.core import mail
from django.utils import timezone

from apps.customers.models import ContactType, OneTimeCode
from apps.customers.services import (
    CODE_LENGTH,
    InvalidCode,
    RateLimited,
    request_code,
    verify_code,
)

pytestmark = pytest.mark.django_db

EMAIL = "shopper@example.com"


def _latest_code() -> str:
    """Read back the plain code a test just asked to be sent, from the outgoing mail."""
    match = re.search(rf"\d{{{CODE_LENGTH}}}", str(mail.outbox[-1].body))
    assert match is not None
    return match.group()


def test_requesting_a_code_emails_a_six_digit_code() -> None:
    request_code(ContactType.EMAIL, EMAIL)

    assert len(mail.outbox) == 1
    code = _latest_code()
    assert len(code) == CODE_LENGTH
    otp = OneTimeCode.objects.get(contact=EMAIL)
    assert otp.code_hash != code


def test_the_right_code_signs_in_and_creates_the_account() -> None:
    request_code(ContactType.EMAIL, EMAIL)
    code = _latest_code()

    customer = verify_code(ContactType.EMAIL, EMAIL, code)

    assert customer.email == EMAIL


def test_a_wrong_code_is_refused() -> None:
    request_code(ContactType.EMAIL, EMAIL)

    with pytest.raises(InvalidCode):
        verify_code(ContactType.EMAIL, EMAIL, "000000")


def test_a_code_dies_after_five_wrong_tries() -> None:
    request_code(ContactType.EMAIL, EMAIL)
    code = _latest_code()

    for _ in range(5):
        with pytest.raises(InvalidCode):
            verify_code(ContactType.EMAIL, EMAIL, "000000")

    with pytest.raises(InvalidCode):
        verify_code(ContactType.EMAIL, EMAIL, code)


def test_an_expired_code_is_refused() -> None:
    request_code(ContactType.EMAIL, EMAIL)
    code = _latest_code()
    OneTimeCode.objects.update(expires_at=timezone.now() - timedelta(seconds=1))

    with pytest.raises(InvalidCode):
        verify_code(ContactType.EMAIL, EMAIL, code)


def test_signing_in_voids_a_second_outstanding_code() -> None:
    request_code(ContactType.EMAIL, EMAIL)
    first_code = _latest_code()
    OneTimeCode.objects.filter(contact=EMAIL).update(
        created_at=timezone.now() - timedelta(minutes=5)
    )
    request_code(ContactType.EMAIL, EMAIL)
    second_code = _latest_code()

    verify_code(ContactType.EMAIL, EMAIL, second_code)

    with pytest.raises(InvalidCode):
        verify_code(ContactType.EMAIL, EMAIL, first_code)


def test_requesting_again_too_soon_is_rate_limited() -> None:
    request_code(ContactType.EMAIL, EMAIL)

    with pytest.raises(RateLimited):
        request_code(ContactType.EMAIL, EMAIL)


def test_too_many_codes_in_an_hour_are_rate_limited() -> None:
    now = timezone.now()
    for minutes_ago in (50, 40, 30, 20, 10):
        # created_at is auto_now_add, so it is backdated with update(), not create().
        otp = OneTimeCode.objects.create(
            contact_type=ContactType.EMAIL,
            contact=EMAIL,
            code_hash=make_password("123456"),
            expires_at=now,
        )
        backdated = now - timedelta(minutes=minutes_ago)
        OneTimeCode.objects.filter(pk=otp.pk).update(created_at=backdated)

    with pytest.raises(RateLimited):
        request_code(ContactType.EMAIL, EMAIL)


def test_a_sms_code_is_logged_instead_of_sent_without_a_live_termii_key(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level("INFO"):
        request_code(ContactType.PHONE, "+2348012345678")

    assert "would send" in caplog.text


def test_signing_in_by_phone_creates_the_account_with_no_email(
    caplog: pytest.LogCaptureFixture,
) -> None:
    phone = "+2348012345678"
    with caplog.at_level("INFO"):
        request_code(ContactType.PHONE, phone)
    match = re.search(r"code is (\d{6})", caplog.text)
    assert match is not None

    customer = verify_code(ContactType.PHONE, phone, match.group(1))

    assert customer.phone == phone
    assert customer.email is None
