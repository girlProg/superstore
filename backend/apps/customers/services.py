"""The one-time code's whole lifecycle: request, send, verify, and the account it makes.

Every rule is the owner's decision of 2026-12-08 (`board/features.yaml`, FR-03): a
six-digit code, lasting ten minutes, dead after five wrong tries, rate limited per
contact, stored only as a hash, and consumed (or replaced) codes are voided together.
"""

import secrets
from datetime import datetime, timedelta

from django.contrib.auth.hashers import check_password, make_password
from django.db.models import F
from django.utils import timezone
from rest_framework.exceptions import APIException

from apps.customers.emails import send_code_email
from apps.customers.models import ContactType, Customer, OneTimeCode
from apps.customers.termii import send_code_sms

CODE_LENGTH = 6
CODE_TTL = timedelta(minutes=10)
MAX_ATTEMPTS = 5
RESEND_COOLDOWN = timedelta(seconds=60)
MAX_CODES_PER_WINDOW = 5
RATE_LIMIT_WINDOW = timedelta(hours=1)

# Shown whether or not the contact has an account, so the form cannot reveal who does.
SENT_DETAIL = "If that email address or phone number can receive a code, we've sent one."


class RateLimited(APIException):
    status_code = 429
    default_detail = "Too many codes have been requested. Wait a bit and try again."
    default_code = "rate_limited"


class InvalidCode(APIException):
    status_code = 400
    default_detail = "That code is incorrect or has expired."
    default_code = "invalid_code"


def request_code(contact_type: ContactType, contact: str) -> None:
    now = timezone.now()
    recent = OneTimeCode.objects.filter(
        contact_type=contact_type, contact=contact, created_at__gte=now - RATE_LIMIT_WINDOW
    )
    if recent.filter(created_at__gte=now - RESEND_COOLDOWN).exists():
        raise RateLimited
    if recent.count() >= MAX_CODES_PER_WINDOW:
        raise RateLimited

    _void_outstanding_codes(contact_type, contact, at=now)
    code = f"{secrets.randbelow(10**CODE_LENGTH):0{CODE_LENGTH}d}"
    OneTimeCode.objects.create(
        contact_type=contact_type,
        contact=contact,
        code_hash=make_password(code),
        expires_at=now + CODE_TTL,
    )
    _send(contact_type, contact, code)


def verify_code(contact_type: ContactType, contact: str, code: str) -> Customer:
    now = timezone.now()
    otp = (
        OneTimeCode.objects.filter(
            contact_type=contact_type,
            contact=contact,
            consumed_at__isnull=True,
            expires_at__gt=now,
            attempts__lt=MAX_ATTEMPTS,
        )
        .order_by("-created_at")
        .first()
    )
    if otp is None or not check_password(code, otp.code_hash):
        if otp is not None:
            OneTimeCode.objects.filter(pk=otp.pk).update(attempts=F("attempts") + 1)
        raise InvalidCode

    otp.consumed_at = now
    otp.save(update_fields=["consumed_at"])
    _void_outstanding_codes(contact_type, contact, at=now)
    return _get_or_create_customer(contact_type, contact)


def _send(contact_type: ContactType, contact: str, code: str) -> None:
    if contact_type == ContactType.EMAIL:
        send_code_email(contact, code)
    else:
        send_code_sms(contact, code)


def _void_outstanding_codes(contact_type: ContactType, contact: str, *, at: datetime) -> None:
    OneTimeCode.objects.filter(
        contact_type=contact_type, contact=contact, consumed_at__isnull=True
    ).update(consumed_at=at)


def _get_or_create_customer(contact_type: ContactType, contact: str) -> Customer:
    if contact_type == ContactType.EMAIL:
        customer, _created = Customer.objects.get_or_create(email=contact)
    else:
        customer, _created = Customer.objects.get_or_create(phone=contact)
    return customer
